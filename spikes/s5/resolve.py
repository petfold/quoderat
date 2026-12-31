"""S5: the resolver of DESIGN §6 as one script. Throwaway: no package, no polish.

The store is a directory on this machine, in $QUODERAT_HOME/spikes/s5. Files in
it are named by the Swarm reference they would have (swarmfs.content_address),
and read whole or by range, as from a Bee node. VLean's files stay local (D4):
what the same reads cost on Swarm is in S3's and S4's results, measured there
with stand-in bytes of the same lengths.

    .venv/bin/python spikes/s5/resolve.py seed                      # the writer side: the store, the tables, the heads
    .venv/bin/python spikes/s5/resolve.py check address=H
    .venv/bin/python spikes/s5/resolve.py check NAME                # the address comes from the index: a hint
    .venv/bin/python spikes/s5/resolve.py check NAME --module Challenge --project DIR
    .venv/bin/python spikes/s5/resolve.py check address=H --record  # also store a claim it had to make
    .venv/bin/python spikes/s5/resolve.py check address=H --route open [--pub ROOT]
    .venv/bin/python spikes/s5/resolve.py check address=H --claims-from URL   # stored claims are fetched from a Bee node or a gateway

It verifies nothing itself. `accepted` is printed only when the vlean binary
exits 0 with an unconditional acceptance as VLEAN.md §6 defines it.
Exit codes: 0 accepted, 1 rejected by the verifier, 2 no result.
"""

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

from recordstore import DirBytesStore, FilePointer, RecordStore

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "s6"), str(HERE.parent / "s4")]
from claims import compose_opening, dumps, single  # noqa: E402  (spikes/s6)
from treefile import Tree  # noqa: E402  (spikes/s6)

REPO = HERE.parents[1]
UPSTREAM = REPO.parent / "vlean"
VLEAN = os.environ.get("QUODERAT_VLEAN") or str(UPSTREAM / "target/release/vlean")
HOME = pathlib.Path(os.environ.get("QUODERAT_HOME") or pathlib.Path.home() / ".local/share/quoderat") / "spikes/s5"
STORE, CACHE, WORK = HOME / "store", HOME / "cache", HOME / "work"
CHUNK = 4096
EMPTY = "4eb417df5e6350e323b8fc7a1cdbe1f76c4be3d866b5e0a153ca947f2382ad07"      # the empty tree's root (VLEAN.md)
STANDARD = {      # docs/axioms.md: the same under Lean 4.36.0 and 4.37.1
    "060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc": "Classical.choice",
    "194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8": "Quot.sound",
    "76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4": "propext",
}


class NoResult(Exception):
    """Everything that is neither an acceptance nor the verifier's rejection."""


# ---------------------------------------------------------------- the store

class Store:
    """Blobs by reference, whole or by range, with what was asked for counted."""

    def __init__(self):
        self.requests, self.bytes = 0, 0

    def read(self, ref: str, offset: int = 0, length: int | None = None, cap: int = 1 << 30) -> bytes:
        path = STORE / ref
        if not path.exists():
            raise NoResult(f"fetch failed: {ref} is not in the store")
        with open(path, "rb") as f:
            f.seek(offset)
            data = f.read(cap + 1 if length is None else length)
        if len(data) > cap:
            raise NoResult(f"fetch refused: {ref} is larger than the {cap:,} bytes its record allows")
        self.requests += 1
        self.bytes += len(data)
        return data

    def from_swarm(self, url: str, ref: str, cap: int) -> bytes:
        """A whole object from a Bee node or a gateway, by its reference, with the size capped."""
        try:
            with urllib.request.urlopen(f"{url.rstrip('/')}/bytes/{ref}", timeout=120) as r:
                data = r.read(cap + 1)
        except (urllib.error.URLError, OSError) as e:
            raise NoResult(f"fetch failed: {ref} from {url}: {e}") from None
        if len(data) > cap:
            raise NoResult(f"fetch refused: {ref} is larger than the {cap:,} bytes its record allows")
        self.requests += 1
        self.bytes += len(data)
        return data

    def checked(self, rec: dict, what: str, swarm: str | None = None) -> bytes:
        """A whole object, against its record: length and SHA-256. Kept in the cache by SHA-256."""
        cached = CACHE / rec["sha256"]
        if cached.exists():
            data = cached.read_bytes()
            if hashlib.sha256(data).hexdigest() == rec["sha256"]:      # a cache file is checked like any other
                self.source = "the local cache"
                return data
        self.source = swarm or "the local store"
        data = self.from_swarm(swarm, rec["ref"], rec["bytes"]) if swarm else self.read(rec["ref"], cap=rec["bytes"])
        if len(data) != rec["bytes"]:
            raise NoResult(f"{what}: {len(data):,} bytes fetched, the record says {rec['bytes']:,}")
        if hashlib.sha256(data).hexdigest() != rec["sha256"]:
            raise NoResult(f"{what}: the SHA-256 of the fetched bytes does not match the record")
        CACHE.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(data)
        return data


def put(data: bytes) -> dict:
    """Writer side: a blob into the store, with its record."""
    import swarmfs
    ref = swarmfs.content_address(data).hex()
    STORE.mkdir(parents=True, exist_ok=True)
    (STORE / ref).write_bytes(data)
    return {"ref": ref, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def link(path: pathlib.Path) -> dict:
    """Writer side: a large file into the store by link, with its record. References are kept between runs."""
    import swarmfs
    HOME.mkdir(parents=True, exist_ok=True)
    memo_file = HOME / "refs.json"
    memo = json.loads(memo_file.read_text()) if memo_file.exists() else {}
    key = f"{path}:{path.stat().st_size}:{int(path.stat().st_mtime)}"
    if key not in memo:
        data = path.read_bytes()
        memo[key] = {"ref": swarmfs.content_address(data).hex(), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        memo_file.write_text(json.dumps(memo, indent=1))
    rec = memo[key]
    STORE.mkdir(parents=True, exist_ok=True)
    target = STORE / rec["ref"]
    if not target.exists():
        target.symlink_to(path)
    return rec


def catalogue(head: str) -> RecordStore:
    return RecordStore(DirBytesStore(str(HOME / "catalogue")), pointer=FilePointer(str(HOME / f"HEAD.{head}")))


# ---------------------------------------------------------------- the tables

ROW = 19          # key 8, offset 5, length 2, place 4 (S4)
CLAIM_ROW = 76    # key 8, reference 32, SHA-256 32, length 4


def place_of(b: bytes) -> str:
    return format(int.from_bytes(b[1:4], "big"), f"0{b[0]}b").replace("0", "L").replace("1", "R") if b[0] else ""


def lookup(store: Store, table: dict, key: bytes) -> list:
    """One range read around the key's estimated row. The rows whose 8-byte key matches: (offset, length, place)."""
    rows = table["rows"]
    est = min(rows - 1, int.from_bytes(key[:8], "big") * rows // (table["span"] << 32))
    lo, hi = max(0, est - table["reach"]), min(rows, est + table["reach"] + 1)
    data = store.read(table["ref"], lo * ROW, (hi - lo) * ROW)
    out = []
    for i in range(0, len(data), ROW):
        if data[i:i + 8] == key[:8]:
            r = data[i:i + ROW]
            out.append((int.from_bytes(r[8:13], "big"), int.from_bytes(r[13:15], "big"), place_of(r[15:19])))
    return out


def claims_row(store: Store, table: dict | None, address: str) -> dict | None:
    if not table:
        return None
    data = store.checked(table, "the claims table")
    key = bytes.fromhex(address)[:8]
    for i in range(0, len(data), CLAIM_ROW):
        if data[i:i + 8] == key:
            r = data[i:i + CLAIM_ROW]
            return {"ref": r[8:40].hex(), "sha256": r[40:72].hex(), "bytes": int.from_bytes(r[72:76], "big")}
    return None


def leaf_line(store: Store, pub: dict, row: tuple) -> dict:
    offset, length, _ = row
    leaf = json.loads(store.read(pub["plain"]["ref"], offset, length))
    if leaf.get("k") != "leaf":
        raise NoResult("the index's data did not yield a valid claim: a table row does not point at a leaf")
    return leaf


# ---------------------------------------------------------------- vlean

def local_verifier() -> tuple:
    """The name of the verifier in use: the commit of the checkout it was built from, and the SHA-256 of its keys file."""
    keys = hashlib.sha256((UPSTREAM / "crates/vlean-join/src/verifying_keys.bin").read_bytes()).hexdigest()
    commit = subprocess.run(["git", "-C", str(UPSTREAM), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    return commit, os.environ.get("QUODERAT_KEYS") or keys


def run(argv: list, timeout: float, cwd=None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run([VLEAN] + argv, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    except FileNotFoundError:
        raise NoResult(f"the vlean binary is missing: {VLEAN}") from None
    except subprocess.TimeoutExpired:
        raise NoResult(f"vlean {argv[0]} did not finish in {timeout:g} s") from None


def reason(p: subprocess.CompletedProcess) -> str:
    lines = [ln.strip() for ln in p.stderr.splitlines() if ln.strip()]
    return lines[-1] if lines else "(no reason given)"


def verify(claim: pathlib.Path, address: str, allow: dict, timeout: float) -> dict:
    """`vlean verify` for one address. Says whether the acceptance is unconditional, as VLEAN.md §6 defines it."""
    p = run(["verify", str(claim), "--address", address, "--json"] + [x for a in allow for x in ("--allow-axiom", a)], timeout)
    try:
        v = json.loads(p.stdout)
    except ValueError:
        v = {}
    mine = {e["address"]: e for e in v.get("proven", [])}.get(address)
    return {
        "exit": p.returncode, "result": v.get("result"), "reason": reason(p), "before": v.get("before"), "after": v.get("after"),
        "axioms": mine["axioms"] if mine else None,
        "unconditional": bool(p.returncode == 0 and v.get("result") == "accepted" and v.get("conditional") is False
                              and v.get("initial", {}).get("basis") == "empty" and v.get("assumed_axioms_missing_self") == []
                              and mine is not None and mine["premise"] is False and set(mine["axioms"]) <= set(allow)),
    }


def pins(project: pathlib.Path) -> str:
    lean = (project / "lean-toolchain").read_text().strip().split(":")[-1].lstrip("v")
    rev = re.search(r'rev\s*=\s*"([^"]+)"', (project / "lakefile.toml").read_text())
    return f"Lean {lean} and mathlib {rev.group(1) if rev else '?'}"


# ---------------------------------------------------------------- resolution

def claim_header(data: bytes) -> dict:
    return json.loads(data[:data.index(b"\n")])


def find_cached(store: Store, cat: RecordStore, address: str, keys: str, notes: list, swarm: str | None = None):
    """A stored claim for the address, fetched and checked. (bytes, record, publication root) or None."""
    for key, pub in cat.items("vlean/h6/pub/"):
        row = claims_row(store, pub["tables"].get("claims"), address)
        if row is None:
            continue
        if pub["keys"] != keys:
            notes.append(f"verifier keys do not match: a claim is recorded under keys {pub['keys'][:8]}…, this verifier has {keys[:8]}…")
            continue
        data = store.checked(row, "the claim", swarm)
        store.claim_source = store.source
        head = claim_header(data)
        if head.get("kind") != "claim" or head.get("before") != EMPTY:
            notes.append(f"the stored claim does not start from the empty tree: its before root is {head.get('before')}")
            continue
        return data, row, key.rsplit("/", 1)[1]
    return None


def find_leaf(store: Store, cat: RecordStore, address: str):
    """The publication whose addresses table has the address: (root, record, row, leaf) or None."""
    for key, pub in cat.items("vlean/h6/pub/"):
        for row in lookup(store, pub["tables"]["addresses"], bytes.fromhex(address)):
            leaf = leaf_line(store, pub, row)
            if leaf["address"] == address:
                return key.rsplit("/", 1)[1], pub, row, leaf
    return None


def by_name(store: Store, cat: RecordStore, name: str) -> list:
    """Every leaf the index has under a display name: (root, record, row, leaf)."""
    key = hashlib.sha256(name.encode()).digest()
    out = []
    for k, pub in cat.items("vlean/h6/pub/"):
        for row in lookup(store, pub["tables"]["names"], key):
            leaf = leaf_line(store, pub, row)
            if leaf.get("name") == name:
                out.append((k.rsplit("/", 1)[1], pub, row, leaf))
    return out


def compose(store: Store, pub: dict, row: tuple, leaf: dict) -> bytes:
    """A claim written from the leaf's line and the tree file (DESIGN §8, form (c)), padded as form (a)."""
    if "tree" not in pub["tables"]:
        raise NoResult("no tree file for this publication")
    tree = pub["tables"]["tree"]
    path = Tree(lambda off, n: store.read(tree["ref"], off, n)).path(row[2])
    ends = json.loads(store.checked(pub["ends"], "the publication's header and sets"))
    proof = store.checked(pub["proof"], "the publication's proof line")
    return single(dumps(ends["header"]), ends["sets"][str(leaf["set"])], compose_opening(leaf, path), proof, pad_to=CHUNK)


def open_route(store: Store, cat: RecordStore, root: str, address: str, timeout: float) -> bytes:
    """Pull the publication and every base under it, and run `vlean open`."""
    files, at = [], root
    while at:
        pub = cat.get(f"vlean/h6/pub/{at}")
        files.append(STORE / pub["plain"]["ref"])        # a pull: on Swarm, the whole file
        store.requests += 1
        store.bytes += pub["plain"]["bytes"]
        at = pub.get("base")
    WORK.mkdir(parents=True, exist_ok=True)
    out = WORK / f"opened-{address[:16]}.vclaim"
    out.unlink(missing_ok=True)
    argv = ["open", str(files[0]), f"address={address}", "-o", str(out), "--json"] + [x for b in files[1:] for x in ("--base", str(b))]
    p = run(argv, timeout)
    if p.returncode != 0 or not out.exists():
        raise NoResult(f"vlean open did not produce a claim: {reason(p)}")
    return out.read_bytes()


def record_claim(cat: RecordStore, root: str, address: str, data: bytes) -> dict:
    """Writer side: store a claim and add its row to the publication's claims table."""
    rec = put(data)
    pub = cat.get(f"vlean/h6/pub/{root}")
    old = (STORE / pub["tables"]["claims"]["ref"]).read_bytes() if pub["tables"].get("claims") else b""
    rows = {old[i:i + 8]: old[i:i + CLAIM_ROW] for i in range(0, len(old), CLAIM_ROW)}
    key = bytes.fromhex(address)[:8]
    rows[key] = key + bytes.fromhex(rec["ref"]) + bytes.fromhex(rec["sha256"]) + rec["bytes"].to_bytes(4, "big")
    pub["tables"]["claims"] = {**put(b"".join(rows[k] for k in sorted(rows))), "rows": len(rows)}
    cat.put(f"vlean/h6/pub/{root}", pub)
    cat.commit(message=f"claim for {address[:12]}")
    return rec


def check(args) -> int:
    started = time.perf_counter()
    store = Store()
    commit, keys = local_verifier()
    cat = catalogue(args.head)
    lines, notes, timing = [], [], {}
    name, statement, how, from_index = None, None, None, False

    def clock(label, since):
        timing[label] = timing.get(label, 0) + time.perf_counter() - since

    try:
        # 1. Fix the address.
        if args.project:
            t = time.perf_counter()
            if args.replay_hash:
                hashed = json.loads(pathlib.Path(args.replay_hash).read_text())
            else:
                p = run(["hash", args.selector, "--module", args.module, "--project", args.project, "--json"], args.build_timeout)
                if p.returncode != 0:
                    raise NoResult(f"vlean hash failed in your project: {reason(p)}")
                hashed = json.loads(p.stdout)
            clock("vlean hash", t)
            address, name = hashed["address"], args.selector
            statement = f"{args.module}.lean in this project, compared by vlean comparator"
        elif args.selector.startswith("address="):
            address = args.selector.split("=", 1)[1]
            statement = "none: address given by you"
        else:
            t = time.perf_counter()
            found = by_name(store, cat, args.selector)
            clock("names table", t)
            addresses = sorted({leaf["address"] for _, _, _, leaf in found})
            if not addresses:
                raise NoResult(f"the index has no declaration named {args.selector}. That is a miss, not a verdict")
            if len(addresses) > 1:
                listed = "\n".join(f"             {a}   in the publication with root {r}" for r, _, _, lf in found for a in [lf["address"]])
                raise NoResult(f"the index has {len(addresses)} declarations named {args.selector}; choose one by address:\n{listed}")
            address, name = addresses[0], args.selector
            statement = f"none: the index gave this address for the name {name}; not checked against a statement"
            from_index = True

        # 2. Find a claim.
        t = time.perf_counter()
        cached = None if args.route else find_cached(store, cat, address, keys, notes, args.claims_from)
        clock("claims table and claim", t)
        if cached:
            data, rec, root = cached
            how = "stored claim"
            if args.claims_from:      # say where these bytes came from in this run
                how += ", from the local cache" if store.claim_source == "the local cache" else f", fetched from {args.claims_from}"
        else:
            t = time.perf_counter()
            hit = find_leaf(store, cat, address)
            clock("addresses table and leaf line", t)
            if hit is None:
                msg = [f"no claim for {address}" + (f", the address your build gives {name}" if args.project else "")]
                for r, pub, _, leaf in (by_name(store, cat, name) if name else []):
                    msg.append(f"the name is published at {leaf['address']}, built from Lean {pub['origin']['lean']} and mathlib {pub['origin']['mathlib']}")
                    if args.project:
                        msg.append(f"your project pins {pins(pathlib.Path(args.project))}")
                    msg.append("an address covers every definition under the statement; rebuild at the published revisions to compare")
                    break
                raise NoResult("\n             ".join(notes + msg + (["a miss is not a verdict on the statement"] if len(msg) == 1 else [])))
            root, pub, row, leaf = hit
            if pub["keys"] != keys:
                raise NoResult(f"verifier keys do not match: the publication is recorded under keys {pub['keys'][:8]}…, this verifier has {keys[:8]}…")
            name = name or leaf.get("name")
            t = time.perf_counter()
            if args.route == "open":
                data = open_route(store, cat, args.pub or root, address, args.timeout)
                how = "opened from the publication" + (" through its base" if args.pub and args.pub != root else "")
                root = args.pub or root
            else:
                data = compose(store, pub, row, leaf)
                how = "composed from the leaf's line and the tree file"
            clock("making the claim", t)
            rec = {"ref": None, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

        # 3. Verify.
        WORK.mkdir(parents=True, exist_ok=True)
        claim = WORK / f"claim-{address[:16]}.vclaim"
        claim.write_bytes(data)
        if args.project:
            t = time.perf_counter()
            p = run(["comparator", "--claim", str(claim), "--json"], args.build_timeout, cwd=args.project)
            clock("vlean comparator", t)
            try:
                verdict = json.loads(p.stdout).get("result")
            except ValueError:
                verdict = None
            if p.returncode != 0 or verdict != "accepted":
                print(f"rejected     {address}   {name}\n             by vlean comparator: {reason(p)}\n"
                      f"             this is the verifier's answer about this claim file, not about the statement")
                return 1
        t = time.perf_counter()
        v = verify(claim, address, STANDARD, args.timeout)
        clock("vlean verify", t)
        if not v["unconditional"]:
            if "requires --export" in v["reason"]:
                raise NoResult("this kind of declaration needs your export")
            if how.startswith("composed"):
                raise NoResult(f"the index's data did not yield a valid claim: {v['reason']}")
            if v["exit"] == 1 and v["result"] == "rejected":
                print(f"rejected     {address}   {name or ''}\n             by vlean verify: {v['reason']}\n"
                      f"             this is the verifier's answer about this claim file, not about the statement")
                return 1
            raise NoResult(f"vlean verify gave neither an acceptance nor a rejection (exit {v['exit']}): {v['reason']}")
        if rec["ref"] is None and args.record:
            rec = record_claim(cat, root, address, data)
            how += ", now stored"

        # 4. Report.
        lines += [
            f"accepted     {address}   {'' if from_index else name or ''}".rstrip(),      # a name from the index alone is not shown as accepted
            f"statement    {statement}",
            f"axioms       {', '.join(f'{STANDARD[a]} {a}' for a in v['axioms']) or 'none'}   (allowed: the standard three)",
            f"root         {v['after']}, from the empty tree {v['before']}",
            f"verifier     vlean {commit}, keys {keys}",
            f"claim        {'bzz://' + rec['ref'] if rec['ref'] else 'not stored'}   {rec['bytes']:,} bytes   sha256 {rec['sha256']}   ({how})",
        ]
        print("\n".join(lines))
        return 0
    except NoResult as e:
        said = str(e)
        print("no result    " + "\n             ".join([n for n in notes if n[:28] != said[:28]] + [said]))
        return 2
    finally:
        total = time.perf_counter() - started
        parts = ", ".join(f"{k} {v:.2f}" for k, v in timing.items())
        print(f"[spike] {total:.2f} s in all ({parts}); {store.requests} requests, {store.bytes:,} bytes from the store", file=sys.stderr)


# ---------------------------------------------------------------- the writer side

def seed(_args) -> None:
    from tables import Table, build, load, spread          # spikes/s4

    for d in (CACHE, WORK):
        shutil.rmtree(d, ignore_errors=True)
    commit, keys = local_verifier()
    full = subprocess.run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    project = UPSTREAM / "examples/riemann-hypothesis"
    lean = (project / "lean-toolchain").read_text().strip().split(":")[-1].lstrip("v")
    origin = {"lean": lean, "mathlib": re.search(r'rev\s*=\s*"([^"]+)"', (project / "lakefile.toml").read_text()).group(1)}
    data_s2, data_s4, data_s6 = REPO / "spikes/s2/data", REPO / "spikes/s4/data", REPO / "spikes/s6/data"

    def sorted_table(blob: bytes) -> dict:
        t = Table(blob, ROW, 8)
        return {**put(blob), "rows": t.n, "span": t.span, "reach": spread(t)}

    def publication(path: pathlib.Path, listing: pathlib.Path, tables_from=None, tree=None) -> tuple:
        with open(path, "rb") as f:
            header = json.loads(f.readline())
            second = json.loads(f.readline())
            f.seek(-(4 << 20), 2)
            tail = f.read()
        proof = tail[tail.rindex(b"\n", 0, len(tail) - 1) + 1:]
        assert proof.startswith(b'{"k":"proof"')
        if tables_from:
            addresses, names = (tables_from / "prefix.table").read_bytes(), (tables_from / "names.table").read_bytes()
        else:
            built = build(load(str(listing)))
            addresses, names = built["prefix"][0], built["names"][0]
        ends = {"header": dict(header, kind="claim"), "sets": json.loads(pathlib.Path(str(listing) + ".sets.json").read_text())}
        pub = {"before": header["before"], "base": second["root"] if second.get("k") == "base" else None, "keys": keys, "wire": header["version"],
               "origin": origin, "plain": link(path), "proof": put(proof), "ends": put(json.dumps(ends).encode()),
               "tables": {"addresses": sorted_table(addresses), "names": sorted_table(names)}, "added": "2026-12-31"}
        if tree:
            pub["tables"]["tree"] = {**link(tree), "cut": 16}
        return header["after"], pub

    lower_root, lower = publication(UPSTREAM / "examples/mathlib/Mathlib.vlean", data_s2 / "mathlib-listing.jsonl", data_s4, data_s6 / "mathlib-k16.tree")
    upper_root, upper = publication(project / "riemannHypothesis.vlean", data_s2 / "rh-listing.jsonl")
    rows = [json.loads(ln) for ln in open(data_s2 / "rh-listing.jsonl")]
    target = next(r for r in rows if r["name"] == "riemannHypothesis")
    published = put((project / "riemannHypothesis.vclaim").read_bytes())

    def claims_table(entries: dict) -> dict:
        blob = b"".join(bytes.fromhex(a)[:8] + bytes.fromhex(r["ref"]) + bytes.fromhex(r["sha256"]) + r["bytes"].to_bytes(4, "big")
                        for a, r in sorted(entries.items()))
        return {**put(blob), "rows": len(entries)}

    def head(name: str, upper_record: dict) -> None:
        (HOME / f"HEAD.{name}").unlink(missing_ok=True)
        cat = catalogue(name)
        cat.put("meta/schema", {"schema": 1})
        cat.put(f"vlean/keys/{keys}", {"commits": [full], "probe": {**published, "address": target["address"]}})
        cat.put(f"vlean/h6/pub/{lower_root}", lower)
        cat.put(f"vlean/h6/pub/{upper_root}", upper_record)
        print(f"head {name}: root {cat.commit(message=name)}")

    def with_claims(entries: dict, **changes) -> dict:
        return {**upper, **changes, "tables": {**upper["tables"], "claims": claims_table(entries), **changes.get("tables", {})}}

    head("good", with_claims({target["address"]: published}))

    # Controls. Another declaration of the same layer, with a name as long as the target's.
    whole = (project / "riemannHypothesis.vlean").read_bytes()
    other = next(r for r in rows if len(r["name"].encode()) == len("riemannHypothesis") and r["name"] != "riemannHypothesis"
                 and json.loads(whole[r["off"]:r["off"] + r["len"]])["decl"][0][0] == 50)          # 50: a theorem (S2)
    WORK.mkdir(parents=True, exist_ok=True)
    other_claim = WORK / "other.vclaim"
    subprocess.run([VLEAN, "open", str(project / "riemannHypothesis.vlean"), f"address={other['address']}", "-o", str(other_claim), "--json"],
                   check=True, capture_output=True, timeout=300)
    other_rec = put(other_claim.read_bytes())
    # A copy of the publication in which that declaration carries the target's name, and a names table that leads to it.
    doctored = bytearray(whole)
    line = bytes(doctored[other["off"]:other["off"] + other["len"]])
    swapped = line.replace(json.dumps(other["name"]).encode(), b'"riemannHypothesis"', 1)
    assert len(swapped) == len(line) and swapped != line
    doctored[other["off"]:other["off"] + other["len"]] = swapped
    names = bytearray((STORE / upper["tables"]["names"]["ref"]).read_bytes())
    key = hashlib.sha256(b"riemannHypothesis").digest()[:8]
    place = bytes([other["depth"]]) + int(other["path"].replace("L", "0").replace("R", "1") or "0", 2).to_bytes(3, "big")
    for i in range(0, len(names), ROW):
        if names[i:i + 8] == key:
            names[i:i + ROW] = key + other["off"].to_bytes(5, "big") + other["len"].to_bytes(2, "big") + place
    poisoned = with_claims({target["address"]: other_rec, other["address"]: other_rec}, plain=put(bytes(doctored)))
    poisoned["tables"]["names"] = {**upper["tables"]["names"], **put(bytes(names))}
    head("poisoned", poisoned)
    head("badsha", with_claims({target["address"]: {**published, "sha256": published["sha256"][:-2] + ("00" if published["sha256"][-2:] != "00" else "01")}}))
    conditional = pathlib.Path.home() / ".local/share/quoderat/spikes/s1/controls/28.vclaim"      # S1's row 28: before root replaced
    head("conditional", with_claims({target["address"]: put(conditional.read_bytes())}))
    head("otherkeys", with_claims({target["address"]: published}, keys="f" * 64))
    head("wrongaddr", with_claims({other["address"]: published}))      # the index gives the published claim for another address
    (HOME / "seed.json").write_text(json.dumps({"target": target["address"], "other": {"name": other["name"], "address": other["address"]},
                                                "lower": lower_root, "upper": upper_root, "conditional": str(conditional)}, indent=1))
    print(f"store: {sum(1 for _ in STORE.iterdir())} objects; the other declaration is {other['name']} at {other['address']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed")
    c = sub.add_parser("check")
    c.add_argument("selector")
    c.add_argument("--module", default="Challenge")
    c.add_argument("--project")
    c.add_argument("--replay-hash", help="a saved `vlean hash --json` output to use in place of a run (a spike's shortcut)")
    c.add_argument("--head", default="good")
    c.add_argument("--route", choices=["compose", "open"])
    c.add_argument("--pub", help="with --route open: open under this publication's root")
    c.add_argument("--record", action="store_true")
    c.add_argument("--claims-from", help="fetch stored claims from this Bee node or gateway; the index stays on local disk")
    c.add_argument("--timeout", type=float, default=120)
    c.add_argument("--build-timeout", type=float, default=1800)
    args = ap.parse_args()
    if args.cmd == "seed":
        seed(args)
    else:
        sys.exit(check(args))


if __name__ == "__main__":
    main()
