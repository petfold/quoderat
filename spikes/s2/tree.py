"""S2 step 7: the digest of every node, from stock `vlean inspect --json`.

Throwaway. Reads the JSON that `vlean inspect PUB --json` prints at full depth,
without loading it whole, and writes one line per node: its place in the tree
(L and R from the root down, empty for the root), its digest, how many
declarations are under it, and its display name if it is a leaf.

Then, for every opening of the claims given, it builds the path that the tree
file implies for that leaf and compares it with the path `vlean open` wrote.
It computes no digest: it only looks them up.

    python3 spikes/s2/tree.py INSPECT.json LISTING.jsonl --out TREE.tsv [--claim FILE]...
"""

import argparse
import json
import re
import time

NODE = re.compile(
    rb'\{"path":"([LR.]*)","root":"([0-9a-f]{64})","declarations":(\d+),"height":(\d+),'
    rb'"first_name":("(?:[^"\\]|\\.)*"|null),"last_name":("(?:[^"\\]|\\.)*"|null)\}')


def nodes(path, chunk=1 << 24):
    """Yield (place, digest, declarations, height, first_name) for each node object in the file."""
    tail = b""
    with open(path, "rb") as f:
        while True:
            block = f.read(chunk)
            if not block:
                break
            buf = tail + block
            end = 0
            for m in NODE.finditer(buf):
                end = m.end()
                place = m.group(1).decode()
                yield ("" if place == "." else place, m.group(2).decode(), int(m.group(3)), int(m.group(4)),
                       json.loads(m.group(5)))
            tail = buf[end:]
    assert len(tail) < 64 and tail.strip(b",]}\n ") == b"", tail[:200]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("inspect")
    ap.add_argument("listing")
    ap.add_argument("--out", required=True)
    ap.add_argument("--claim", action="append", default=[])
    args = ap.parse_args()

    start = time.perf_counter()
    digest, leaf_place = {}, {}
    count = leaves = 0
    heights = {}
    with open(args.out, "w") as out:
        for place, root, declarations, height, first in nodes(args.inspect):
            count += 1
            digest[place] = root
            if declarations == 1 and height == 0:
                leaves += 1
                leaf_place[first] = place
            if place == "":
                heights["root"] = height
            name = json.dumps(first, ensure_ascii=False) if declarations == 1 and height == 0 else ""
            out.write(f"{place}\t{root}\t{declarations}\t{name}\n")
    print(f"Nodes: {count:,}, of them leaves: {leaves:,}; height of the root: {heights.get('root')}; "
          f"root digest `{digest['']}`; read in {time.perf_counter() - start:.1f} s")
    print(f"Digests alone, at 32 bytes each: {count * 32:,} bytes")

    listing = {}
    agree = 0
    with open(args.listing) as f:
        for line in f:
            rec = json.loads(line)
            listing[rec["address"]] = rec
            agree += leaf_place.get(rec["name"]) == rec["path"]
    print(f"Leaves whose place by `vlean inspect` (found by display name) is the place anatomy.py worked out "
          f"from the order of the publication's lines: {agree:,} of {len(listing):,}")

    for claim in args.claim:
        same = different = 0
        first_difference = None
        with open(claim) as f:
            for line in f:
                rec = json.loads(line)
                if rec["k"] != "opening":
                    continue
                place = listing[rec["address"]]["path"]
                implied = []
                for depth in range(len(place), 0, -1):            # from the leaf up
                    here = place[depth - 1]
                    sibling = place[: depth - 1] + ("R" if here == "L" else "L")
                    implied.append([0 if here == "L" else 1, digest[sibling]])
                if implied == rec["path"]:
                    same += 1
                else:
                    different += 1
                    first_difference = first_difference or (rec["address"], implied[:2], rec["path"][:2])
        print(f"{claim}: openings whose path is the one the tree file implies: {same:,}; others: {different:,}")
        if first_difference:
            print("  first difference:", first_difference)


if __name__ == "__main__":
    main()
