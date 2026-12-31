"""S2: the sizes of DESIGN §8 again, with what S2 measured in place of the guesses.

Throwaway. Spends nothing and asks no node: chunk counts and batch depths only,
with swarmfs.stamps. The prices for each depth are in spikes/s0/RESULTS.md.

It also works out the exact size of form (b), every opening made ahead of time.
An opening line is the leaf's line without its name, plus the path, so its
length follows from the leaf line and the leaf's depth. The rule is checked
against every opening of the claims given, then summed over all leaves.

    PYTHONPATH=../swarmfs python3 spikes/s2/sizes.py PUB LISTING [--claim FILE]...
"""

import argparse
import json
import math
import re

from swarmfs import stamps

CHUNK = stamps.CHUNK_SIZE
RISK = stamps.DEFAULT_RISK
NAME = re.compile(rb'^\{"k":"leaf","name":("(?:[^"\\]|\\.)*"),"address":"([0-9a-f]{64})"')
STEP = 71          # [0,"<64 hex digits>"] and the comma before the next

# measured in S1 and S2 (bytes)
MATHLIB_GZ, MATHLIB_PLAIN = 142_295_658, 374_578_817
RH_GZ, RH_PLAIN = 7_298_774, 19_257_085
PROOF_MATHLIB, PROOF_RH = 573_546, 445_314        # the proof line with its line feed
CLAIM_MATHLIB, CLAIM_RH = 575_911, 446_898        # one opening: a sampled theorem, and the published claim
NODES = 1_478_903                                  # nodes of Mathlib's tree
FIRST_SET = 1 + 108                                # D16
# still guesses, until S4
ADDRESS_ROW, NAME_ROW = 100, 50


def file_chunks(nbytes: int) -> int:
    """Chunks Bee stamps for one file at redundancy 0: leaves and the nodes above them."""
    return stamps.stamped_chunks(max(1, math.ceil(nbytes / CHUNK)), redundancy=0)


def depth_for(chunks: int) -> int:
    depth = stamps.MIN_DEPTH
    while stamps.overflow_risk(chunks, depth) > RISK:
        depth += 1
    return depth


def own_chunks(head_bytes: int, proof_bytes: int) -> tuple[int, int]:
    """A padded claim: (all its chunks, those no other claim of the publication shares).

    The head is padded to whole chunks and the proof follows. Leaves are grouped 128 to a
    node. A node is shared only if every leaf under it is, and the nodes above likewise.
    """
    head = math.ceil(head_bytes / CHUNK)
    level = [True] * head + [False] * math.ceil(proof_bytes / CHUNK)     # True: this claim's own
    total = own = 0
    while True:
        total += len(level)
        own += sum(level)
        if len(level) == 1:
            return total, own
        level = [any(level[i:i + 128]) for i in range(0, len(level), 128)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pub")
    ap.add_argument("listing")
    ap.add_argument("--claim", action="append", default=[])
    args = ap.parse_args()

    depth = {}
    with open(args.listing) as f:
        for line in f:
            rec = json.loads(line)
            depth[rec["address"]] = rec["depth"]
    predicted, table = {}, 0
    with open(args.pub, "rb") as f:
        for line in f:
            m = NAME.match(line)
            if not m:
                continue
            address = m.group(2).decode()
            n = len(line) - len(m.group(1)) + 4 + STEP * depth[address]
            predicted[address] = n
            table += n
    checked = wrong = 0
    for claim in args.claim:
        with open(claim, "rb") as f:
            for line in f:
                if line.startswith(b'{"k":"opening"'):
                    checked += 1
                    wrong += len(line) != predicted[json.loads(line)["address"]]
    print(f"Opening lines whose length is the leaf line without its name plus {STEP} bytes a step: "
          f"{checked - wrong:,} of {checked:,} checked")
    print(f"All {len(predicted):,} openings of the publication, summed by that rule: {table:,} bytes, "
          f"{table / len(predicted):,.1f} a declaration\n")

    tree = NODES * 32
    pubs = file_chunks(MATHLIB_GZ) + file_chunks(RH_GZ)
    tables = file_chunks(len(predicted) * ADDRESS_ROW) + file_chunks(len(predicted) * NAME_ROW)
    print("| Padded claim of | Proof, bytes | Proof, chunks | Head | All chunks | Its own |")
    print("|---|---|---|---|---|---|")
    padded = {}
    for label, proof in (("the Riemann hypothesis publication", PROOF_RH), ("Mathlib's publication", PROOF_MATHLIB)):
        for head in (CHUNK, 2 * CHUNK):
            total, own = own_chunks(head, proof)
            padded[(proof, head)] = (total, own)
            print(f"| {label} | {proof:,} | {math.ceil(proof / CHUNK)} | {head:,} | {total} | {own} |")
    rh_total, rh_own = padded[(PROOF_RH, CHUNK)]
    ml_total, ml_own = padded[(PROOF_MATHLIB, CHUNK)]

    rows = [
        ("A claim for one declaration, from Mathlib's publication", CLAIM_MATHLIB, file_chunks(CLAIM_MATHLIB)),
        ("The published claim, from the joined publication", CLAIM_RH, file_chunks(CLAIM_RH)),
        (f"(a) first set: the published claim and {FIRST_SET - 1} padded claims from Mathlib's publication",
         None, rh_total + ml_total + (FIRST_SET - 2) * ml_own),
        ("Both publications as published", MATHLIB_GZ + RH_GZ, pubs),
        ("The same with the two tables of DESIGN §5 (row sizes still guessed)",
         MATHLIB_GZ + RH_GZ + len(predicted) * (ADDRESS_ROW + NAME_ROW), pubs + tables),
        ("Mathlib's publication uncompressed", MATHLIB_PLAIN, file_chunks(MATHLIB_PLAIN)),
        ("(c) the digests of Mathlib's tree, 32 bytes a node", tree, file_chunks(tree)),
        ("Publications, tables, (c) and Mathlib's publication uncompressed",
         MATHLIB_GZ + RH_GZ + len(predicted) * (ADDRESS_ROW + NAME_ROW) + tree + MATHLIB_PLAIN,
         pubs + tables + file_chunks(tree) + file_chunks(MATHLIB_PLAIN)),
        ("(b) every opening of Mathlib's publication", table, file_chunks(table)),
        ("(a) for every declaration, from Mathlib's publication", None, ml_total + (len(predicted) - 1) * ml_own),
    ]
    print(f"\nswarmfs {__import__('swarmfs').__version__}, redundancy 0, overflow risk {RISK:.0%}\n")
    print("| Stored | Bytes | Chunks | Batch depth | Risk at that depth |")
    print("|---|---|---|---|---|")
    for label, nbytes, chunks in rows:
        d = depth_for(chunks)
        print(f"| {label} | {f'{nbytes:,}' if nbytes else '—'} | {chunks:,} | {d} | {stamps.overflow_risk(chunks, d):.1e} |")


if __name__ == "__main__":
    main()
