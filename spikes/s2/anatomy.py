"""S2 steps 2, 3 and part of 5: one pass over a publication, line by line.

Throwaway. Reads the documented line format (VLEAN.md §4) and nothing deeper:
it parses each line as JSON, counts, and follows the postorder of the tree to
learn how deep each leaf sits. It computes no VLean digest.

    python3 spikes/s2/anatomy.py PUB [--listing FILE]

Prints the figures as Markdown. With --listing it also writes one JSON line per
leaf (number, byte offset and length of its line, display name, address, info
digest, set number, depth, and its place in the tree as a string of L and R
from the root down) and FILE.sets.json with each set's axiom addresses.
"""

import argparse
import array
import base64
import collections
import hashlib
import json
import statistics
import sys
import time


def pct(sorted_values, p):
    return sorted_values[min(len(sorted_values) - 1, int(p * len(sorted_values)))]


def summary(values):
    s = sorted(values)
    return (f"min {s[0]:,}, median {pct(s, 0.5):,}, mean {statistics.fmean(s):,.1f}, "
            f"90% {pct(s, 0.9):,}, 99% {pct(s, 0.99):,}, max {s[-1]:,}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pub")
    ap.add_argument("--listing")
    args = ap.parse_args()

    start = time.perf_counter()
    sha = hashlib.sha256()
    count, size = collections.Counter(), collections.Counter()
    header = proof = None
    sets, bases = {}, []
    leaves = []                      # (offset, length, name, address, info, set id, item id)
    parent = array.array("l")        # item id -> id of the node above it, -1 for a root
    side = bytearray()               # item id -> ord("L") or ord("R"): which child of its parent it is
    stack = []                       # ids of the subtrees not yet joined
    empties = 0
    decl_shapes = collections.Counter()

    def push() -> int:
        parent.append(-1)
        side.append(0)
        stack.append(len(parent) - 1)
        return len(parent) - 1

    offset = lines = 0
    with open(args.pub, "rb") as f:
        for line in f:
            sha.update(line)
            lines += 1
            rec = json.loads(line)
            k = rec["k"]
            count[k] += 1
            size[k] += len(line)
            if k == "leaf":
                item = push()
                leaves.append((offset, len(line), rec["name"], rec["address"], rec["info"], rec["set"], item))
                decl_shapes[tuple(part[0] for part in rec["decl"])] += 1
            elif k == "node":
                right, left = stack.pop(), stack.pop()
                node = push()
                parent[left] = parent[right] = node
                side[left], side[right] = ord("L"), ord("R")
            elif k == "set":
                sets[rec["id"]] = rec["axioms"]
            elif k == "empty":
                push()
                empties += 1
            elif k == "base":
                bases.append((rec["root"], push()))
            elif k == "header":
                header = rec
            elif k == "proof":
                proof = (len(line), rec["codec"], len(rec["data"]), len(base64.b64decode(rec["data"], validate=True)))
            offset += len(line)

    assert len(stack) == 1, f"{len(stack)} subtrees left unjoined"
    depth = array.array("l", [0]) * len(parent)
    for item in range(len(parent) - 2, -1, -1):    # a node is always written after what it joins
        depth[item] = depth[parent[item]] + 1
    took = time.perf_counter() - start

    def place(item: int) -> str:
        steps = bytearray()
        while parent[item] != -1:
            steps.append(side[item])
            item = parent[item]
        return steps[::-1].decode()

    names, addresses = collections.defaultdict(set), collections.defaultdict(set)
    leaves_per_name, leaves_per_address = collections.Counter(), collections.Counter()
    per_set = collections.Counter()
    for _, _, name, address, info, set_id, _ in leaves:
        names[name].add(address)
        addresses[address].add((info, set_id))
        leaves_per_name[name] += 1
        leaves_per_address[address] += 1
        per_set[set_id] += 1
    depths = [depth[item] for *_, item in leaves]
    name_bytes = [len(name.encode()) for *_, name, _, _, _, _ in leaves]

    out = print
    out(f"File: {offset:,} bytes, {lines:,} lines, SHA-256 `{sha.hexdigest()}`; read in {took:.1f} s")
    out(f"Header: kind `{header['kind']}`, version {header['version']}, hash version {header['hash_version']}, "
        f"before `{header['before']}`, after `{header['after']}`")
    out("\n| Record | Lines | Bytes | Share of the file |\n|---|---|---|---|")
    for k, n in count.most_common():
        out(f"| `{k}` | {n:,} | {size[k]:,} | {size[k] / offset:.2%} |")
    out(f"\nProof line: {proof[0]:,} bytes, codec `{proof[1]}`, {proof[2]:,} base64 characters, {proof[3]:,} bytes decoded")
    for root, item in bases:
        out(f"Base: root `{root}`, {depth[item]} below the root of this tree")
    out(f"Empty subtrees: {empties}")
    out(f"\nLeaf line length, bytes: {summary([length for _, length, *_ in leaves])}")
    out(f"Display name length, bytes: {summary(name_bytes)}; all names together {sum(name_bytes):,}")
    out(f"Depth of a leaf below the root, which is the number of steps in its path: {summary(depths)}")
    out("\n| Depth | Leaves |\n|---|---|")
    for d, n in sorted(collections.Counter(depths).items()):
        out(f"| {d} | {n:,} |")
    out(f"\nLeaves: {len(leaves):,}; distinct display names: {len(names):,}; distinct addresses: {len(addresses):,}")
    out(f"Display names on more than one leaf: {sum(1 for n in leaves_per_name.values() if n > 1):,}; "
        f"with more than one address: {sum(1 for a in names.values() if len(a) > 1):,}")
    out(f"Addresses on more than one leaf: {sum(1 for n in leaves_per_address.values() if n > 1):,}; "
        f"with more than one pair of info digest and axiom set, so more than one core: "
        f"{sum(1 for c in addresses.values() if len(c) > 1):,}")
    out("\n| Set | Axioms | Leaves |\n|---|---|---|")
    for set_id in sorted(sets):
        out(f"| {set_id} | {len(sets[set_id])} | {per_set[set_id]:,} |")
    out(f"\nDistinct axiom addresses over all sets: {len({a for axioms in sets.values() for a in axioms})}")
    out("\n| First numbers of the two `decl` preimages | Leaves |\n|---|---|")
    for shape, n in decl_shapes.most_common():
        out(f"| {list(shape)} | {n:,} |")

    if args.listing:
        with open(args.listing, "w") as f:
            for n, (off, length, name, address, info, set_id, item) in enumerate(leaves):
                f.write(json.dumps({"n": n, "off": off, "len": length, "name": name, "address": address,
                                    "info": info, "set": set_id, "depth": depth[item], "path": place(item)},
                                   ensure_ascii=False, separators=(",", ":")) + "\n")
        with open(args.listing + ".sets.json", "w") as f:
            json.dump({str(k): v for k, v in sorted(sets.items())}, f, indent=1)
        print(f"listing: {args.listing}, {len(leaves):,} lines", file=sys.stderr)


if __name__ == "__main__":
    main()
