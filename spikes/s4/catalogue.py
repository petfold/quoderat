"""S4: the catalogue of DESIGN §5 in recordstore: blobs, stamps and fetches.

Throwaway. `count` and `draft` are offline. `push` and `read` use Swarm, with
stand-in values only: every address, reference and digest in the records is
seeded random hex of the right length and shape, and nothing of VLean's.

    .venv/bin/python spikes/s4/catalogue.py count                 # the catalogue at 109, 1,000 and 10,000 claims
    .venv/bin/python spikes/s4/catalogue.py draft LISTING         # the first draft's form: a record per declaration and per name
    .venv/bin/python spikes/s4/catalogue.py push                  # the first set's catalogue to Swarm, under a throwaway feed
    .venv/bin/python spikes/s4/catalogue.py read OWNER [--url U]  # the same, read cold by owner and topic

The feed's key is made on first use and kept outside the repository, in
$QUODERAT_HOME/spikes/s4/signer.hex. It is never printed.
"""

import argparse
import json
import math
import os
import pathlib
import random
import secrets
import statistics
import time

from recordstore import MemoryBytesStore, RecordStore, verify_proof
from swarmfs import stamps
from swarmfs.splitter import redundancy_for

CHUNK = 4096
SEED = 20261231
TOPIC = "quoderat/spike-s4/catalogue"
BEE = os.environ.get("QUODERAT_BEE_URL") or os.environ.get("BEE_API_URL") or "http://localhost:1633"
GATEWAY = "https://api.gateway.ethswarm.org"
HOME = pathlib.Path(os.environ.get("QUODERAT_HOME") or pathlib.Path.home() / ".local/share/quoderat") / "spikes/s4"
LIMB = 0x78000001      # every 4-byte group of an address seen in S2 is below this


class Hexes:
    """Seeded stand-in values."""

    def __init__(self, label: str):
        self.rng = random.Random(f"quoderat s4 stand-in {label}")

    def digest(self) -> str:
        return "".join(f"{self.rng.randrange(LIMB):08x}" for _ in range(8))

    def ref(self) -> str:
        return self.rng.randbytes(32).hex()


def records(claims: int) -> dict:
    """The catalogue's records for two publications and `claims` claims, in the shape of DESIGN §5."""
    h = Hexes("catalogue")
    keys = h.ref()
    empty, lower, upper = h.digest(), h.digest(), h.digest()
    axioms = [h.digest() for _ in range(3)]
    origin = {"lean": "4.36.0", "toolchain": "leanprover/lean4:v4.36.0",
              "packages": [{"name": "mathlib", "rev": h.ref()[:40]}, {"name": "batteries", "rev": h.ref()[:40]}],
              "export_sha256": h.ref()}

    def stored(nbytes: int) -> dict:
        return {"ref": h.ref(), "bytes": nbytes, "sha256": h.ref()}

    def table(nbytes: int, rows: int, reach: int) -> dict:
        return {**stored(nbytes), "rows": rows, "row": [8, 5, 2, 4], "span": LIMB - 1500, "reach": reach}

    def pub(before, after, base, nbytes, plain, decls, proof, reach, tree) -> dict:
        return {"before": before, "base": base,
                "sources": [{**stored(nbytes), "encoding": "gzip", "redundancy": 0, "chunks": stamps.stamped_chunks(math.ceil(nbytes / CHUNK), redundancy=0),
                             "url": "https://example.org/a/path/of/ordinary/length/Publication.vlean.gz"},
                            {**stored(plain), "encoding": "identity", "redundancy": 0, "chunks": stamps.stamped_chunks(math.ceil(plain / CHUNK), redundancy=0)}],
                "keys": keys, "wire": 1, "decls": decls, "origin": origin,
                "proof": stored(proof), "ends": stored(900),
                "tables": {"addresses": table(decls * 19, decls, reach), "names": table(decls * 19, decls, reach + 100),
                           "tree": {**stored(tree), "cut": 16}},
                "added": "2026-12-31"}

    out = {
        "meta/schema": {"schema": 1},
        f"vlean/keys/{keys}": {"commits": [h.ref()[:40]], "lean": ["4.36.0"], "probe": {**stored(446_898), "address": h.digest()},
                               "advisories": []},
        f"vlean/h6/pub/{lower}": pub(empty, lower, None, 142_295_658, 374_578_817, 739_452, 573_546, 843, 49_821_400),
        f"vlean/h6/pub/{upper}": pub(lower, upper, lower, 7_298_774, 19_257_085, 38_906, 445_314, 140, 2_700_000),
    }
    for _ in range(claims):
        out[f"vlean/h6/claim/{h.digest()}"] = [{**stored(577_642), "before": empty, "after": lower, "keys": keys, "wire": 1,
                                                 "info": h.digest(), "axioms": axioms, "added": "2026-12-31"}]
    return out


class Counted:
    """A bytes store that counts what goes through it."""

    def __init__(self, inner=None):
        self.inner = inner or MemoryBytesStore()
        self.gets = 0
        self.put_sizes = []

    def put(self, data: bytes) -> str:
        self.put_sizes.append(len(data))
        return self.inner.put(data)

    def get(self, ref: str) -> bytes:
        self.gets += 1
        return self.inner.get(ref)

    def put_many(self, datas):
        return [self.put(d) for d in datas]

    def get_many(self, refs):
        return {r: self.get(r) for r in refs}


def stamped(sizes, own_levels: bool = True) -> int:
    """Stamps for blobs of these sizes: at the level recordstore names for each, or all at level 0."""
    return sum(stamps.stamped_chunks(max(1, math.ceil(n / CHUNK)), redundancy=redundancy_for(n) if own_levels else 0) for n in sizes)


def cmd_count(_args) -> None:
    print("| Claims | Records | Blobs | Bytes | Stamps as recordstore uploads | Stamps at level 0 | Commit, s | Blobs fetched for one claim, cold | For an absent key | One more claim: new blobs | Its stamps |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    proofs = []
    for claims in (109, 1_000, 10_000):
        recs = records(claims)
        store_blobs = Counted()
        store = RecordStore(store_blobs)
        start = time.perf_counter()
        for k, v in recs.items():
            store.put(k, v)
        root = store.commit()
        took = time.perf_counter() - start
        sizes = list(store_blobs.put_sizes)
        distinct = len(store_blobs.inner)

        rng = random.Random(SEED)
        claim_keys = [k for k in recs if "/claim/" in k]
        fetched = []
        for key in rng.sample(claim_keys, 100):
            reader = Counted(store_blobs.inner)
            RecordStore.at(root, reader).get(key)
            fetched.append(reader.gets)
        missing = []
        h = Hexes("absent")
        for _ in range(100):
            reader = Counted(store_blobs.inner)
            try:
                RecordStore.at(root, reader).get(f"vlean/h6/claim/{h.digest()}")
            except KeyError:
                pass
            missing.append(reader.gets)

        before = len(store_blobs.put_sizes)
        extra = Hexes("one more").digest()
        store.put(f"vlean/h6/claim/{extra}", recs[claim_keys[0]])
        store.commit()
        added = store_blobs.put_sizes[before:]
        print(f"| {claims:,} | {len(recs):,} | {distinct:,} | {sum(sizes):,} | {stamped(sizes):,} | {stamped(sizes, False):,} | {took:.2f} "
              f"| {statistics.mean(fetched):.1f} (most {max(fetched)}) | {statistics.mean(missing):.1f} | {len(added)} | {stamped(added)} |")

        present_key, absent_key = claim_keys[0], f"vlean/h6/claim/{Hexes('absent proof').digest()}"
        for label, key in (("present", present_key), ("absent", absent_key)):
            start = time.perf_counter()
            proof = store.prove(key, addressing="sha256")       # offline the blobs are named by SHA-256; sizes are the same
            t_prove = time.perf_counter() - start
            start = time.perf_counter()
            verify_proof(proof, store.root)
            t_verify = time.perf_counter() - start
            proofs.append((claims, label, len(proof["nodes"]), len(json.dumps(proof)), t_prove, t_verify))
    print("\n| Claims | Key | Trie nodes in the proof | Proof as JSON, bytes | `prove`, ms | `verify_proof`, ms |")
    print("|---|---|---|---|---|---|")
    for claims, label, nodes, size, t_prove, t_verify in proofs:
        print(f"| {claims:,} | {label} | {nodes} | {size:,} | {t_prove * 1000:.1f} | {t_verify * 1000:.1f} |")
    sizes = [len(json.dumps(v, separators=(",", ":"))) for k, v in records(109).items()]
    print(f"\nrecord sizes at 109 claims: smallest {min(sizes):,}, largest {max(sizes):,} bytes")


def cmd_draft(args) -> None:
    """A record per declaration and a record per name, from the real listing. Offline."""
    rows = []
    with open(args.listing) as f:
        for line in f:
            rows.append(json.loads(line))
    total = len(rows)
    rng = random.Random(SEED)
    print("| Declarations | Records | Blobs | Blobs a record | Bytes | Stamps as recordstore uploads | Stamps at level 0 | Build and commit, s | ms a record |")
    print("|---|---|---|---|---|---|---|---|---|")
    last = None
    for n in (10_000, 100_000):
        sample = rng.sample(rows, n)
        counted = Counted()
        store = RecordStore(counted)
        pub = Hexes("draft").digest()
        start = time.perf_counter()
        for r in sample:
            store.put(f"vlean/h6/decl/{r['address']}", {"pub": pub, "leaf": r["n"], "info": r["info"], "set": r["set"], "off": r["off"], "len": r["len"]})
            store.put(f"vlean/name/{r['name']}", [r["address"]])
        store.commit()
        took = time.perf_counter() - start
        sizes = counted.put_sizes
        last = (n, len(counted.inner), sum(sizes), stamped(sizes), stamped(sizes, False))
        print(f"| {n:,} | {2 * n:,} | {len(counted.inner):,} | {len(counted.inner) / (2 * n):.2f} | {sum(sizes):,} | {stamped(sizes):,} "
              f"| {stamped(sizes, False):,} | {took:.1f} | {took / (2 * n) * 1000:.2f} |")
    n, blobs, nbytes, own, zero = last
    k = total / n

    def depth_for(chunks: int) -> int:
        """As swarmfs's overflow_risk, with the sum taken in logarithms: its own overflows at these sizes."""
        lam = chunks / 65536
        depth = stamps.MIN_DEPTH
        while True:
            terms = [-lam + k * math.log(lam) - math.lgamma(k + 1) for k in range((1 << (depth - 16)) + 1)]
            top = max(terms)
            cdf = min(1.0, math.exp(top) * sum(math.exp(t - top) for t in terms))
            if 1 - cdf ** 65536 <= stamps.DEFAULT_RISK:
                return depth
            depth += 1

    print(f"| {total:,}, scaled from the row above | {2 * total:,} | {blobs * k:,.0f} | | {nbytes * k:,.0f} | {own * k:,.0f} | {zero * k:,.0f} | | |")
    print(f"\nbatch depth for that many stamps: {depth_for(int(own * k))} as recordstore uploads, {depth_for(int(zero * k))} at level 0")


def signer() -> str:
    HOME.mkdir(parents=True, exist_ok=True)
    path = HOME / "signer.hex"
    if not path.exists():
        path.touch(mode=0o600)
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip()


def issued(client, batch_id: str) -> int:
    return sum(b["collisions"] for b in client.stamp_buckets(batch_id)["buckets"])


def cmd_push(_args) -> None:
    import swarmfs
    from recordstore import swarm_store

    client = swarmfs.SyncSwarmClient(BEE)
    recs = records(109)
    store = swarm_store(TOPIC, api_url=BEE, signer=signer())
    batch = store.blobs.batch
    before = issued(client, batch)
    start = time.perf_counter()
    for k, v in recs.items():
        store.put(k, v)
    root = store.commit(message="S4 stand-in catalogue")
    took = time.perf_counter() - start
    time.sleep(2)
    after = issued(client, batch)
    owner = store._pointer.owner
    print(f"records {len(recs)}; root {root}; commit with feed update {took:.1f} s; stamps issued {after - before}")
    print(f"feed owner {owner}, topic {TOPIC!r}")
    (HOME / "push.json").write_text(json.dumps({"root": root, "owner": owner, "topic": TOPIC, "stamps": after - before, "seconds": took,
                                                "keys": [k for k in recs if "/claim/" in k][:200]}, indent=1))


def cmd_read(args) -> None:
    from recordstore import swarm_store

    pushed = json.loads((HOME / "push.json").read_text())
    owner = args.owner or pushed["owner"]
    rng = random.Random(args.seed)
    keys = rng.sample(pushed["keys"], args.count)
    print(f"through {args.url}, feed of {owner}, topic {TOPIC!r}")
    start = time.perf_counter()
    store = swarm_store(TOPIC, api_url=args.url, owner=owner)
    t_feed = time.perf_counter() - start
    print(f"feed resolved to root {store.root} in {t_feed:.2f} s (expected {pushed['root']}: {'same' if store.root == pushed['root'] else 'DIFFERENT'})")
    times = []
    for key in keys:
        fresh = RecordStore.at(store.root, type(store.blobs)(args.url))      # a new store: nothing cached
        start = time.perf_counter()
        fresh.get(key)
        times.append(time.perf_counter() - start)
    times.sort()
    print(f"{len(times)} claims, each read by a store with nothing cached: median {statistics.median(times):.2f} s, "
          f"90% {times[int(0.9 * len(times))]:.2f} s, slowest {times[-1]:.2f} s")
    start = time.perf_counter()
    try:
        RecordStore.at(store.root, type(store.blobs)(args.url)).get(f"vlean/h6/claim/{Hexes('absent').digest()}")
        print("an absent key was found?")
    except KeyError:
        print(f"an absent key: KeyError after {time.perf_counter() - start:.2f} s")
    start = time.perf_counter()
    whole = RecordStore.at(store.root, type(store.blobs)(args.url))
    n = sum(1 for _ in whole.items())
    print(f"every record, {n} of them, read by one store: {time.perf_counter() - start:.2f} s")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("count")
    d = sub.add_parser("draft")
    d.add_argument("listing")
    sub.add_parser("push")
    r = sub.add_parser("read")
    r.add_argument("owner", nargs="?")
    r.add_argument("--url", default=GATEWAY)
    r.add_argument("--count", type=int, default=20)
    r.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()
    {"count": cmd_count, "draft": cmd_draft, "push": cmd_push, "read": cmd_read}[args.cmd](args)


if __name__ == "__main__":
    main()
