"""S0 step 3: the storage forms of DESIGN §8, in chunks, batch depth and xBZZ.

Throwaway. Spends nothing: it reads the price from a Bee node's /chainstate
and does arithmetic with swarmfs.stamps.

    PYTHONPATH=../swarmfs python3 spikes/s0/price.py [--price PLUR_PER_CHUNK_PER_BLOCK]

Sizes marked "read" come from upstream's files (VLEAN.md §7). Sizes marked
"guess" are DESIGN §8's guesses, which S2 replaces.
"""

import argparse
import json
import math
import os
import urllib.request

from swarmfs import stamps

CHUNK = stamps.CHUNK_SIZE
RISK = stamps.DEFAULT_RISK

# read (VLEAN.md §7)
CLAIM = 446_898  # riemannHypothesis.vclaim
PROOF = 445_313  # its proof line, the same in every claim of the publication
MATHLIB_GZ = 142_295_658
RH_GZ = 7_298_774
DECLS = 739_452  # leaves of the Mathlib publication
FIRST_SET = 1 + 108  # D16: the Riemann hypothesis and Mathlib's hundred-theorems list

# guess (DESIGN §8), until S2
MATHLIB_PLAIN = 400_000_000
ADDRESS_ROW = 100
NAME_ROW = 50
OPENING_ROW = 2_000
TREE = 50_000_000


def file_chunks(nbytes: int) -> int:
    """Chunks Bee stamps for one file at redundancy 0: leaves and the nodes above them."""
    return stamps.stamped_chunks(max(1, math.ceil(nbytes / CHUNK)), redundancy=0)


def depth_for(chunks: int) -> int:
    depth = stamps.MIN_DEPTH
    while stamps.overflow_risk(chunks, depth) > RISK:
        depth += 1
    return depth


def capacity(depth: int) -> int:
    """Most chunks a batch of this depth takes at the default overflow risk."""
    lo, hi = 1, 2**depth
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if stamps.overflow_risk(mid, depth) <= RISK:
            lo = mid
        else:
            hi = mid - 1
    return lo


def node_price() -> tuple[int, int, str]:
    url = os.environ.get("QUODERAT_BEE_URL") or os.environ.get("BEE_API_URL") or "http://localhost:1633"
    with urllib.request.urlopen(url + "/chainstate", timeout=10) as r:
        state = json.load(r)
    return int(state["currentPrice"]), int(state["block"]), url


def bzz(depth: int, days: int, price: int) -> float:
    return stamps.batch_cost_bzz(stamps.ttl_to_amount(days * 86_400, price), depth)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--price", type=int, help="PLUR per chunk per block; default: ask the node")
    args = ap.parse_args()
    if args.price:
        price, where = args.price, "given on the command line"
    else:
        price, block, url = node_price()
        where = f"{url}/chainstate at block {block}"

    aligned = file_chunks(CHUNK + PROOF)  # one padded claim: a 4 KB head, then the proof
    per_extra = 2  # a further claim of the same publication: its head and its root
    pubs = file_chunks(MATHLIB_GZ) + file_chunks(RH_GZ)
    tables = file_chunks(DECLS * ADDRESS_ROW) + file_chunks(DECLS * NAME_ROW)
    wide = file_chunks(TREE) + file_chunks(MATHLIB_PLAIN)

    rows = [
        ("The published claim as it is (read)", CLAIM, file_chunks(CLAIM)),
        ("One padded claim: 4 KB head, then the proof", CHUNK + PROOF, aligned),
        (f"(a) first set, {FIRST_SET} padded claims of one publication",
         FIRST_SET * (CHUNK + PROOF), aligned + (FIRST_SET - 1) * per_extra),
        (f"(a) first set, if Mathlib's {FIRST_SET - 1} come from Mathlib's own publication",
         FIRST_SET * (CHUNK + PROOF), 2 * aligned + (FIRST_SET - 2) * per_extra),
        ("Both publications as published (read)", MATHLIB_GZ + RH_GZ, pubs),
        ("The same with the two tables of DESIGN §5 (guess)",
         MATHLIB_GZ + RH_GZ + DECLS * (ADDRESS_ROW + NAME_ROW), pubs + tables),
        ("The same with (c) and Mathlib's publication uncompressed (guess)",
         MATHLIB_GZ + RH_GZ + DECLS * (ADDRESS_ROW + NAME_ROW) + TREE + MATHLIB_PLAIN, pubs + tables + wide),
        ("(b) an opening table, 2,000 bytes a row (guess)", DECLS * OPENING_ROW, file_chunks(DECLS * OPENING_ROW)),
        ("(a) for every declaration", DECLS * (CHUNK + PROOF), aligned + (DECLS - 1) * per_extra),
        ("The first draft's index: two records a declaration, one blob each, and trie nodes (estimate)",
         None, 1_630_000),
    ]

    per_day = price * 86_400 // stamps.BLOCK_SECS
    print(f"price: {price:,} PLUR per chunk per block, from {where}")
    print(f"       = {per_day:.3e} PLUR per chunk per day; 1 xBZZ = {stamps.PLUR_PER_BZZ:.0e} PLUR")
    print(f"swarmfs {__import__('swarmfs').__version__}, redundancy 0, overflow risk {RISK:.0%}\n")

    print("| Depth | Chunks it takes at 1% risk | Slots paid for | xBZZ a month | xBZZ a year |")
    print("|---|---|---|---|---|")
    for depth in range(stamps.MIN_DEPTH, 23):
        print(f"| {depth} | {capacity(depth):,} | {2**depth:,} | {bzz(depth, 30, price):.2f} | {bzz(depth, 365, price):.1f} |")

    print("\n| Stored | Bytes | Chunks | Depth | Risk at that depth | xBZZ a month | xBZZ a year |")
    print("|---|---|---|---|---|---|---|")
    for label, nbytes, chunks in rows:
        depth = depth_for(chunks)
        size = f"{nbytes:,}" if nbytes else "—"
        print(f"| {label} | {size} | {chunks:,} | {depth} | {stamps.overflow_risk(chunks, depth):.1e} "
              f"| {bzz(depth, 30, price):.2f} | {bzz(depth, 365, price):.1f} |")


if __name__ == "__main__":
    main()
