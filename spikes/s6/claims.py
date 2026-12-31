"""S6: claims assembled outside `vlean open`, and what the stock verifier says to them.

Throwaway. It writes the documented line format and nothing deeper: no digest is
computed here. Three ways to make a claim for one leaf:

  copied    take one opening out of a claim that `vlean open` made for many
  padded    the same, with spaces inside the opening so the proof starts on a chunk boundary
  composed  write the opening from parts: the leaf's line from the publication,
            the set's axioms, and the path from a tree file (spikes/s6/treefile.py)

Each claim goes to stock `vlean verify` with its address and the three standard
axioms allowed. "unconditional" below is VLEAN.md §6: exit 0, accepted, not
conditional, from the empty tree, the address proven and not a premise, its
axioms within those allowed.

    python3 spikes/s6/claims.py copied   BIG.vclaim [--count 10] [--open PUB]
    python3 spikes/s6/claims.py composed PUB LISTING TREE [--count 10] [--name N]... [--open]
    python3 spikes/s6/claims.py bulk     PUB LISTING TREE BIG.vclaim
    python3 spikes/s6/claims.py every    PUB LISTING TREE
    python3 spikes/s6/claims.py pads     CLAIM.vclaim
    .venv/bin/python spikes/s6/claims.py shared PROOF_SOURCE.vclaim PADDED.vclaim...

Claims are written under $QUODERAT_HOME/spikes/s6 (default ~/.local/share/quoderat),
outside the repository (D4).
"""

import argparse
import json
import os
import pathlib
import random
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import treefile  # noqa: E402

CHUNK = 4096
SEED = 20261231
STANDARD = [
    "060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc",   # Classical.choice
    "194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8",   # Quot.sound
    "76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4",   # propext
]
VLEAN = os.environ.get("QUODERAT_VLEAN") or str(pathlib.Path(__file__).resolve().parents[3] / "vlean/target/release/vlean")
WORK = pathlib.Path(os.environ.get("QUODERAT_HOME") or pathlib.Path.home() / ".local/share/quoderat") / "spikes/s6"


def dumps(obj) -> bytes:
    """One line as `vlean` writes it: compact, keys in the order given, UTF-8."""
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode() + b"\n"


def verify(claim: pathlib.Path, address: str, allow=STANDARD, timeout=60) -> dict:
    argv = [VLEAN, "verify", str(claim), "--address", address, "--json"]
    argv += [x for a in allow for x in ("--allow-axiom", a)] if allow else ["--no-axioms"]
    start = time.perf_counter()
    p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    out = {"exit": p.returncode, "seconds": time.perf_counter() - start, "stderr": " ".join(p.stderr.split())}
    try:
        v = json.loads(p.stdout)
    except ValueError:
        v = {}
    out["result"] = v.get("result")
    proven = {e["address"]: e for e in v.get("proven", [])}
    mine = proven.get(address)
    out["unconditional"] = bool(
        p.returncode == 0 and v.get("result") == "accepted" and v.get("conditional") is False
        and v.get("initial", {}).get("basis") == "empty" and v.get("assumed_axioms_missing_self") == []
        and mine is not None and mine["premise"] is False and set(mine["axioms"]) <= set(allow))
    out["before"], out["after"] = v.get("before"), v.get("after")
    out["axioms"] = mine["axioms"] if mine else None
    return out


def verdict(v: dict) -> str:
    if v["unconditional"]:
        return "accepted, unconditional"
    return f"exit {v['exit']}, {v['result']}: {v['stderr'][:90]}"


def vlean_open(pub: str, address: str, out: pathlib.Path) -> float:
    start = time.perf_counter()
    subprocess.run([VLEAN, "open", pub, f"address={address}", "-o", str(out), "--json"],
                   check=True, capture_output=True, timeout=600)
    return time.perf_counter() - start


def read_claim(path) -> tuple[bytes, dict, list, bytes]:
    """header line, {set id: axioms}, opening records in order, proof line."""
    header, sets, openings, proof = None, {}, [], None
    with open(path, "rb") as f:
        for line in f:
            if line.startswith(b'{"k":"proof"'):
                proof = line
                continue
            rec = json.loads(line)
            if rec["k"] == "header":
                header = line
            elif rec["k"] == "set":
                sets[rec["id"]] = rec["axioms"]
            elif rec["k"] == "opening":
                openings.append(rec)
    return header, sets, openings, proof


def single(header: bytes, axioms: list, opening: dict, proof: bytes, pad_to: int | None = None) -> bytes:
    """A claim with one opening. With pad_to, spaces go before the opening's last brace."""
    opening = dict(opening, set=0)
    head = header + dumps({"k": "set", "id": 0, "axioms": axioms})
    line = dumps(opening)
    if pad_to:
        size = len(head) + len(line)
        target = pad_to * ((size + pad_to - 1) // pad_to)
        line = line[:-2] + b" " * (target - size) + b"}\n"
    return head + line + proof


def kind(opening: dict) -> str:
    return {48: "axiom", 49: "definition", 50: "theorem", 51: "kind 51", 54: "inductive member", 56: "quotient"}.get(
        opening["decl"][0][0], str(opening["decl"][0][0]))


def cmd_copied(args) -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    header, sets, openings, proof = read_claim(args.big)
    plain = [o for o in openings if o["decl"][0][0] != 54]
    plain.sort(key=lambda o: (len(o["path"]), o["address"]))
    rng = random.Random(SEED)
    chosen = [plain[0], plain[-1]] + rng.sample(plain[1:-1], args.count - 2)     # the shallowest, the deepest, and others
    member = next(o for o in openings if o["decl"][0][0] == 54)
    print("| # | Kind | Axioms | Steps | Copied, bytes | Copied | Same bytes as `vlean open` alone | Padded, bytes | Padded |")
    print("|---|---|---|---|---|---|---|---|---|")
    for i, o in enumerate(chosen + [member]):
        axioms = sets[o["set"]]
        copied = single(header, axioms, o, proof)
        padded = single(header, axioms, o, proof, pad_to=CHUNK)
        f1, f2 = WORK / f"copied-{i}.vclaim", WORK / f"padded-{i}.vclaim"
        f1.write_bytes(copied)
        f2.write_bytes(padded)
        v1, v2 = verify(f1, o["address"]), verify(f2, o["address"])
        same = "—"
        if args.open:
            ref = WORK / f"opened-{i}.vclaim"
            vlean_open(args.open, o["address"], ref)
            same = "yes" if ref.read_bytes() == copied else "NO"
        print(f"| {i} | {kind(o)} | {len(axioms)} | {len(o['path'])} | {len(copied):,} | {verdict(v1)} | {same} "
              f"| {len(padded):,}, proof at {padded.index(proof):,} | {verdict(v2)} |")


def leaf_at(pub, row: dict) -> dict:
    pub.seek(row["off"])
    return json.loads(pub.read(row["len"]))


def compose_opening(leaf: dict, path: list, set_id: int = 0) -> dict:
    """The opening for a leaf: its line without the name, with the path."""
    return {"k": "opening", "address": leaf["address"], "info": leaf["info"], "decl": leaf["decl"], "set": set_id, "path": path}


def publication_ends(pub_path: str) -> tuple[bytes, bytes]:
    """The claim header that goes with a publication, and its proof line."""
    with open(pub_path, "rb") as f:
        head = json.loads(f.readline())
        f.seek(0, 2)
        size = f.tell()
        back = min(size, 4 << 20)
        f.seek(size - back)
        tail = f.read()
    proof = tail[tail.rindex(b"\n", 0, len(tail) - 1) + 1:]
    assert proof.startswith(b'{"k":"proof"')
    head["kind"] = "claim"
    return dumps(head), proof


def load_listing(path: str, want=None) -> dict:
    rows = {}
    with open(path) as f:
        for line in f:
            rec = json.loads(line)
            if want is None or rec["address"] in want or rec["name"] in want:
                rows[rec["address"]] = rec
    return rows


def cmd_composed(args) -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    rows = load_listing(args.listing)
    sets = json.load(open(args.listing + ".sets.json"))
    axioms_of = {int(k): (v["axioms"] if isinstance(v, dict) else v) for k, v in (sets.items() if isinstance(sets, dict) else enumerate(sets))}
    by_name = {r["name"]: r for r in rows.values()}
    ordered = sorted(rows.values(), key=lambda r: r["n"])
    rng = random.Random(SEED + 6)
    chosen = [by_name[n] for n in args.name]
    chosen += [min(ordered, key=lambda r: r["depth"]), max(ordered, key=lambda r: r["len"])]
    chosen += [r for r in ordered if not r["name"].isascii()][:1]
    seen = {r["address"] for r in chosen}
    while len(chosen) < args.count:
        r = rng.choice(ordered)
        if r["address"] not in seen:
            seen.add(r["address"])
            chosen.append(r)
    header, proof = publication_ends(args.pub)
    tree = treefile.Tree(treefile.file_reader(args.tree))
    print("| # | Name | Kind | Axioms | Steps | Reads of the tree file | Bytes read there | Claim, bytes | Verifier | Same bytes as `vlean open` |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    with open(args.pub, "rb") as pub:
        for i, row in enumerate(chosen):
            before = len(tree.reads)
            leaf = leaf_at(pub, row)
            assert leaf["address"] == row["address"]
            opening = compose_opening(leaf, tree.path(row["path"]))
            claim = header + dumps({"k": "set", "id": 0, "axioms": axioms_of[row["set"]]}) + dumps(opening) + proof
            out = WORK / f"composed-{i}.vclaim"
            out.write_bytes(claim)
            reads = tree.reads[before:]
            v = verify(out, row["address"])
            same = "—"
            if args.open:
                ref = WORK / f"composed-{i}-opened.vclaim"
                vlean_open(args.pub, row["address"], ref)
                same = "yes" if ref.read_bytes() == claim else "NO"
            name = row["name"] if len(row["name"]) <= 44 else row["name"][:41] + "…"
            print(f"| {i} | `{name}` | {kind(opening)} | {len(axioms_of[row['set']])} | {row['depth']} | {len(reads)} "
                  f"| {sum(n for _, n in reads):,} | {len(claim):,} | {verdict(v)} | {same} |")


def cmd_bulk(args) -> None:
    """Compose the opening of every leaf in a big claim and compare with the line `vlean open` wrote."""
    header, sets, openings, proof = read_claim(args.big)
    rows = load_listing(args.listing, want={o["address"] for o in openings})
    tree = treefile.Tree(treefile.file_reader(args.tree))
    my_header, my_proof = publication_ends(args.pub)
    start = time.perf_counter()
    same = 0
    sizes = {}
    chunks, top_chunks, read_bytes = [], [], {}
    with open(args.pub, "rb") as pub:
        for o in openings:
            row = rows[o["address"]]
            before = len(tree.reads)
            mine = compose_opening(leaf_at(pub, row), tree.path(row["path"]), set_id=o["set"])
            line = dumps(mine)
            same += line == dumps(o)
            sizes.setdefault(row["depth"], []).append(len(line))
            mine_reads = tree.reads[before:]
            touched = {c for off, n in mine_reads for c in range(off // CHUNK, (off + n - 1) // CHUNK + 1)}
            chunks.append(len(touched))
            top_chunks.append(len({c for c in touched if c * CHUNK < tree.directory_at}))
            read_bytes.setdefault(row["depth"], []).append(sum(n for _, n in mine_reads))
    took = time.perf_counter() - start
    print(f"openings composed from the leaf line and the tree file that equal the line `vlean open` wrote, byte for byte: "
          f"{same:,} of {len(openings):,}")
    print(f"header the same: {my_header == header}; proof line the same: {my_proof == proof}")
    reads = tree.reads[1:]
    print(f"composing took {took:.2f} s, {1000 * took / len(openings):.2f} ms an opening; "
          f"reads of the tree file: {len(reads) / len(openings):.1f} an opening, {sum(n for _, n in reads) / len(openings):,.0f} bytes")
    print(f"4,096-byte chunks of the tree file that one path touches: mean {sum(chunks) / len(chunks):.1f}, "
          f"max {max(chunks)}; of them in the top part: mean {sum(top_chunks) / len(top_chunks):.1f}")
    print("\n| Steps | Openings | Opening, mean bytes | Read from the tree file, mean bytes |\n|---|---|---|---|")
    for depth in sorted(sizes):
        print(f"| {depth} | {len(sizes[depth]):,} | {sum(sizes[depth]) / len(sizes[depth]):,.0f} "
              f"| {sum(read_bytes[depth]) / len(read_bytes[depth]):,.0f} |")


def cmd_every(args) -> None:
    """Compose the opening of every leaf of the publication, in order, and add up the bytes. Writes nothing."""
    tree = treefile.Tree(treefile.file_reader(args.tree))
    start = time.perf_counter()
    count = total = longest = 0
    with open(args.pub, "rb") as pub, open(args.listing) as listing:
        for line in listing:
            row = json.loads(line)
            path = tree.path(row["path"])
            assert len(path) == row["depth"]
            n = len(dumps(compose_opening(leaf_at(pub, row), path)))
            count += 1
            total += n
            longest = max(longest, n)
            tree.reads.clear()
    took = time.perf_counter() - start
    print(f"openings composed: {count:,}; bytes together: {total:,}; longest {longest:,}; "
          f"{took:.0f} s, {1000 * took / count:.2f} ms each, one thread")


def cmd_shared(args) -> None:
    """Which chunks do padded claims of one publication share? Offline, with swarmfs.split."""
    import swarmfs
    _, _, _, proof = read_claim(args.proof_source)
    _, proof_chunks = swarmfs.split(proof)
    claims = [(pathlib.Path(p).name, swarmfs.split(pathlib.Path(p).read_bytes())) for p in args.padded]
    everywhere = set.intersection(*(set(chunks) for _, (_, chunks) in claims))
    print(f"the proof line stored alone: {len(proof)} bytes, {len(proof_chunks)} chunks")
    print(f"chunks that all {len(claims)} claims share: {len(everywhere)}; of them also chunks of the proof stored alone: "
          f"{len(everywhere & set(proof_chunks))}")
    print("\n| Claim | Bytes | Chunks | Its own | Reference |\n|---|---|---|---|---|")
    union = set()
    for name, (ref, chunks) in claims:
        own = set(chunks) - everywhere
        union |= set(chunks)
        size = pathlib.Path(args.padded[0]).parent.joinpath(name).stat().st_size
        print(f"| {name} | {size:,} | {len(chunks)} | {len(own)} | `{ref.hex()[:16]}…` |")
    print(f"\nall {len(claims)} claims together: {len(union)} distinct chunks; stored one by one without sharing they would be "
          f"{sum(len(c) for _, (_, c) in claims)}")


def cmd_pads(args) -> None:
    """Where may the padding go? One claim, the same number of spaces in different places."""
    WORK.mkdir(parents=True, exist_ok=True)
    header, sets, openings, proof = read_claim(args.claim)
    assert len(openings) == 1
    o = openings[0]
    set_line = dumps({"k": "set", "id": 0, "axioms": sets[o["set"]]})
    line = dumps(dict(o, set=0))
    pad = b" " * (CHUNK - len(header) - len(set_line) - len(line))
    tabs = b"\t" * len(pad)
    variants = [
        ("spaces before the opening's last brace", header + set_line + line[:-2] + pad + b"}\n" + proof),
        ("spaces after the opening's first brace", header + set_line + b"{" + pad + line[1:] + proof),
        ("spaces after a comma inside the path", header + set_line + line.replace(b'],[', b'],' + pad + b'[', 1) + proof),
        ("tabs before the opening's last brace", header + set_line + line[:-2] + tabs + b"}\n" + proof),
        ("spaces before the header's last brace", header[:-2] + pad + b"}\n" + set_line + line + proof),
        ("spaces before the set's last brace", header + set_line[:-2] + pad + b"}\n" + line + proof),
        ("spaces after the opening's last brace, before the line feed", header + set_line + line[:-1] + pad + b"\n" + proof),
        ("spaces before the opening's first brace", header + set_line + pad + line + proof),
        ("a line of spaces before the proof", header + set_line + line + pad[:-1] + b"\n" + proof),
        ("spaces to 8,192 before the opening's last brace", header + set_line + line[:-2] + pad + b" " * CHUNK + b"}\n" + proof),
    ]
    print("| Padding | Proof starts at | Verifier |")
    print("|---|---|---|")
    for i, (label, data) in enumerate(variants):
        out = WORK / f"pad-{i}.vclaim"
        out.write_bytes(data)
        print(f"| {label} | {data.index(proof):,} | {verdict(verify(out, o['address']))} |")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("copied")
    c.add_argument("big")
    c.add_argument("--count", type=int, default=10)
    c.add_argument("--open", help="publication to run `vlean open` on for each leaf, to compare bytes")
    m = sub.add_parser("composed")
    m.add_argument("pub")
    m.add_argument("listing")
    m.add_argument("tree")
    m.add_argument("--count", type=int, default=10)
    m.add_argument("--name", action="append", default=[])
    m.add_argument("--open", action="store_true", help="run `vlean open` for each leaf and compare bytes")
    b = sub.add_parser("bulk")
    b.add_argument("pub")
    b.add_argument("listing")
    b.add_argument("tree")
    b.add_argument("big")
    p = sub.add_parser("pads")
    p.add_argument("claim")
    e = sub.add_parser("every")
    e.add_argument("pub")
    e.add_argument("listing")
    e.add_argument("tree")
    h = sub.add_parser("shared")
    h.add_argument("proof_source")
    h.add_argument("padded", nargs="+")
    args = ap.parse_args()
    {"copied": cmd_copied, "composed": cmd_composed, "bulk": cmd_bulk, "pads": cmd_pads, "every": cmd_every, "shared": cmd_shared}[args.cmd](args)


if __name__ == "__main__":
    main()
