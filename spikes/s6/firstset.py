"""S6, after the gate talk: the first set of claims (D16), built on local disk.

Throwaway. Takes the declarations that Mathlib's docs/100.yaml names for
Freek Wiedijk's hundred theorems, finds each among the leaves of Mathlib's
publication, composes a padded claim for it as claims.py does, and gives each
to stock `vlean verify` with the three standard axioms allowed. Then counts
the chunks the set would take on Swarm, offline.

Nothing is uploaded and no digest is computed here. The claims are written
under $QUODERAT_HOME/spikes/s6/firstset, outside the repository (D4).

    .venv/bin/python spikes/s6/firstset.py YAML PUB LISTING TREE [--with YAML]... [--also CLAIM]...

YAML     docs/100.yaml, or docs/1000.yaml, of the Mathlib revision the publication was built from
PUB      the unpacked publication
LISTING  S2's listing of its leaves, with LISTING.sets.json beside it
TREE     S6's tree file
--with   a second list whose declarations join the first's
--also   a claim stored beside the set, counted in the chunks (the published one)
"""

import argparse
import collections
import json
import pathlib
import re
import sys
import time

import claims
import treefile

KINDS = {48: "axiom", 49: "definition", 50: "theorem", 54: "inductive member", 56: "quotient"}


def read_yaml(path: str) -> dict:
    """{entry: [declaration, ...]}, in the file's order, from the file read as text. No YAML loader:
    the fields wanted are `decl: NAME` and a `decls:` list of `- NAME` lines."""
    entries, cur, in_decls = {}, None, False
    for raw in open(path, encoding="utf-8"):
        line = raw.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^(Q?\d+):\s*$", line)          # 100.yaml numbers its entries, 1000.yaml uses Wikidata ids
        if m:
            cur = entries.setdefault(m.group(1), [])
            in_decls = False
        elif cur is None:
            continue
        elif m := re.match(r"^\s+decl\s*:\s*(\S+)\s*$", line):
            cur.append(m.group(1))
            in_decls = False
        elif re.match(r"^\s+decls\s*:\s*$", line):
            in_decls = True
        elif (m := re.match(r"^\s+-\s+(\S+)\s*$", line)) and in_decls:
            cur.append(m.group(1))
        elif re.match(r"^\s+\w+\s*:", line):
            in_decls = False
    return entries


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("yaml")
    ap.add_argument("pub")
    ap.add_argument("listing")
    ap.add_argument("tree")
    ap.add_argument("--also", action="append", default=[])
    ap.add_argument("--with", dest="more", action="append", default=[], help="a second list, joined to the first")
    args = ap.parse_args()

    entries = read_yaml(args.yaml)
    for extra in args.more:
        for key, decls in read_yaml(extra).items():
            entries[f"{pathlib.Path(extra).name}:{key}"] = decls
    wanted = collections.OrderedDict()
    for num, decls in entries.items():
        for d in decls:
            wanted.setdefault(d, []).append(num)

    rows = collections.defaultdict(list)
    with open(args.listing, encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec["name"] in wanted:
                rows[rec["name"]].append(rec)
    sets = json.load(open(args.listing + ".sets.json"))

    out_dir = claims.WORK / "firstset"
    out_dir.mkdir(parents=True, exist_ok=True)
    header, proof = claims.publication_ends(args.pub)
    tree = treefile.Tree(treefile.file_reader(args.tree))

    made = []                     # (name, kind, path of the claim, verdict)
    missing = [(n, nums) for n, nums in wanted.items() if n not in rows]
    several = [(n, len(rs)) for n, rs in rows.items() if len(rs) > 1]
    start = time.perf_counter()
    with open(args.pub, "rb") as pub:
        for i, name in enumerate(n for n in wanted if n in rows):
            for j, row in enumerate(rows[name]):
                leaf = claims.leaf_at(pub, row)
                assert leaf["address"] == row["address"] and leaf["name"] == name
                opening = claims.compose_opening(leaf, tree.path(row["path"]))
                data = claims.single(header, sets[str(row["set"])], opening, proof, pad_to=claims.CHUNK)
                assert data.index(proof) % claims.CHUNK == 0
                out = out_dir / f"{i:03d}-{j}.vclaim"
                out.write_bytes(data)
                made.append((name, KINDS.get(leaf["decl"][0][0], str(leaf["decl"][0][0])), out,
                             claims.verify(out, row["address"])))
    took = time.perf_counter() - start

    named = [n for n, d in entries.items() if d]
    print(f"entries in the file: {len(entries)}; entries that name a declaration: {len(named)}; "
          f"declarations named: {len(wanted)}")
    print(f"declarations that are leaves of the publication: {len(rows)}; not in it: {len(missing)}; "
          f"with more than one leaf: {len(several)}")
    print(f"claims composed, padded and given to `vlean verify`: {len(made)}, in {took:.1f} s\n")

    print("| Kind | Claims | Accepted, unconditional | Not accepted |")
    print("|---|---|---|---|")
    by_kind = collections.defaultdict(list)
    for name, kind, _, v in made:
        by_kind[kind].append((name, v))
    for kind, items in sorted(by_kind.items()):
        ok = sum(1 for _, v in items if v["unconditional"])
        print(f"| {kind} | {len(items)} | {ok} | {len(items) - ok} |")
    good = [(n, k, p, v) for n, k, p, v in made if v["unconditional"]]
    print(f"| all | {len(made)} | {len(good)} | {len(made) - len(good)} |\n")

    for name, kind, _, v in made:
        if not v["unconditional"]:
            print(f"not accepted: `{name}` ({kind}): {claims.verdict(v)}")
    roots = {(v["before"], v["after"]) for _, _, _, v in good}
    print(f"before and after roots of the accepted claims: {sorted(roots)}")
    used = sorted({a for _, _, _, v in good for a in v["axioms"]})
    print(f"axioms the accepted claims use, all among the three allowed: {used}")

    accepted_names = {n for n, _, _, _ in good}
    whole = [num for num in named if all(d in accepted_names for d in entries[num])]
    part = [num for num in named if any(d in accepted_names for d in entries[num])]
    print(f"\nentries with at least one accepted claim: {len(part)}; with one for every declaration named: {len(whole)}")
    print("declarations named in the file and not in the publication:")
    for name, nums in missing:
        print(f"    {nums[0]:>8}  {name}")

    try:
        import swarmfs
    except ImportError:
        print("\nswarmfs is not installed here: chunks not counted")
        return
    union, per = set(), []
    for _, _, path, _ in good:
        _, chunks = swarmfs.split(path.read_bytes())
        per.append(len(chunks))
        union |= set(chunks)
    print(f"\nthe {len(good)} accepted claims: {sum(p.stat().st_size for _, _, p, _ in good):,} bytes, "
          f"{min(per)} to {max(per)} chunks each, {len(union)} distinct chunks together")
    for extra in args.also:
        _, chunks = swarmfs.split(pathlib.Path(extra).read_bytes())
        new = set(chunks) - union
        union |= set(chunks)
        print(f"with {pathlib.Path(extra).name}: {len(chunks)} chunks, {len(new)} of them new; {len(union)} together")
    depth = max(17, swarmfs.stamps.depth_for_addresses(union))
    print(f"smallest batch that holds these {len(union)} chunks, from their addresses: depth {depth} (17 is the least Bee sells)")


if __name__ == "__main__":
    sys.exit(main())
