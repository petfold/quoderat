"""S4: the two tables of DESIGN §5, built from S2's listing, and what a lookup reads.

Throwaway, and offline: it builds the tables on disk and counts the ranges a
reader would ask for. Nothing is uploaded. S3 measured what one range read
costs on Swarm; a lookup's cost is that times the reads counted here.

Row layouts tried for `addresses`, all fixed width and sorted by key:

    wide     address 32, info 32, leaf number 4, set 1, offset 5, length 2, place 4   = 80 bytes
    pointer  address 32, offset 5, length 2, place 4                                  = 43 bytes
    prefix   first 8 bytes of the address, offset 5, length 2, place 4                = 19 bytes

Offset and length are those of the leaf's line in the unpacked publication.
Place is the leaf's path from the root: its depth in one byte and the turns as
bits in three. With `prefix` the reader confirms the full address from the leaf
line, which it fetches anyway.

`names` is the same 19-byte row with the first 8 bytes of SHA-256(display name)
as the key. That hash is ours, a lookup key, and no part of VLean's hashing.

A lookup is one read. Keys are spread evenly below some bound, so a key's row
is near `key / bound * rows`. The writer measures two numbers when it builds a
table and states them with it: `span`, one more than the first four bytes of
the largest key, and `reach`, the furthest any row lies from its estimate. The
reader reads the rows from `estimate - reach` to `estimate + reach`. If the key
is not among them it is not in the table.

    .venv/bin/python spikes/s4/tables.py MATHLIB_LISTING [--second RH_LISTING] [--out DIR]
"""

import argparse
import hashlib
import json
import math
import os
import random
import time

from swarmfs import stamps

CHUNK = 4096
SEED = 20261231


def file_chunks(nbytes: int) -> int:
    return stamps.stamped_chunks(max(1, math.ceil(nbytes / CHUNK)), redundancy=0)


def place_bytes(path: str) -> bytes:
    return bytes([len(path)]) + int(path.replace("L", "0").replace("R", "1") or "0", 2).to_bytes(3, "big")


def load(listing: str) -> list:
    rows = []
    with open(listing) as f:
        for line in f:
            r = json.loads(line)
            rows.append((bytes.fromhex(r["address"]), bytes.fromhex(r["info"]), r["n"], r["set"], r["off"], r["len"],
                         place_bytes(r["path"]), r["name"]))
    return rows


def build(rows: list) -> dict:
    """The tables as bytes, by layout name."""
    by_address = sorted(rows)
    tail = lambda r: r[4].to_bytes(5, "big") + r[5].to_bytes(2, "big") + r[6]          # noqa: E731
    wide = b"".join(r[0] + r[1] + r[2].to_bytes(4, "big") + bytes([r[3]]) + tail(r) for r in by_address)
    pointer = b"".join(r[0] + tail(r) for r in by_address)
    prefix = b"".join(r[0][:8] + tail(r) for r in by_address)
    named = sorted((hashlib.sha256(r[7].encode()).digest()[:8], tail(r)) for r in rows)
    names = b"".join(k + t for k, t in named)
    return {"wide": (wide, 80, 32), "pointer": (pointer, 43, 32), "prefix": (prefix, 19, 8), "names": (names, 19, 8)}


class Table:
    """A sorted fixed-width table read by ranges, with the ranges counted."""

    def __init__(self, data: bytes, width: int, keylen: int, span: int | None = None):
        self.data, self.width, self.keylen = data, width, keylen
        self.n = len(data) // width
        self.reads = []
        # What the writer measures: one more than the first four bytes of the largest key.
        self.span = span or int.from_bytes(data[(self.n - 1) * width:(self.n - 1) * width + 4], "big") + 1

    def rows(self, lo: int, hi: int) -> list:
        lo, hi = max(0, lo), min(self.n, hi)
        self.reads.append((lo * self.width, (hi - lo) * self.width))
        return [(i, self.data[i * self.width:i * self.width + self.keylen]) for i in range(lo, hi)]

    def estimate(self, key: bytes) -> int:
        return min(self.n - 1, int.from_bytes(key[:8], "big") * self.n // (self.span << 32))

    def by_estimate(self, key: bytes, half: int):
        """One read around where a uniformly spread key should be. (found row or None, settled or not)"""
        key = key[:self.keylen]
        r = self.estimate(key)
        got = self.rows(r - half, r + half + 1)
        for i, k in got:
            if k == key:
                return i, True
        settled = (got[0][1] < key or got[0][0] == 0) and (got[-1][1] > key or got[-1][0] == self.n - 1)
        return None, settled

    def by_halving(self, key: bytes, block: int):
        """Binary search by reads of one block of rows each."""
        key = key[:self.keylen]
        lo, hi = 0, self.n
        while hi - lo > block:
            mid = (lo + hi) // 2
            (_, k), = self.rows(mid, mid + 1)
            if k <= key:
                lo = mid
            else:
                hi = mid
        for i, k in self.rows(lo, hi):
            if k == key:
                return i
        return None


def spread(table: Table, quantiles=()) -> int | tuple:
    """The furthest any row lies from where its key says it should be: the table's `reach`."""
    gaps = sorted(abs(i - table.estimate(table.data[i * table.width:i * table.width + table.keylen])) for i in range(table.n))
    if quantiles:
        return gaps[-1], [gaps[min(len(gaps) - 1, int(q * len(gaps)))] for q in quantiles]
    return gaps[-1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("listing")
    ap.add_argument("--second")
    ap.add_argument("--out")
    args = ap.parse_args()

    start = time.perf_counter()
    rows = load(args.listing)
    t_load = time.perf_counter() - start
    start = time.perf_counter()
    built = build(rows)
    t_build = time.perf_counter() - start
    print(f"{len(rows):,} leaves; listing read in {t_load:.1f} s; four tables built in {t_build:.1f} s\n")
    print("| Table | Row, bytes | Bytes | Chunks |")
    print("|---|---|---|---|")
    for name, (data, width, _) in built.items():
        print(f"| `{name}` | {width} | {len(data):,} | {file_chunks(len(data)):,} |")
        if args.out:
            os.makedirs(args.out, exist_ok=True)
            with open(os.path.join(args.out, f"{name}.table"), "wb") as f:
                f.write(data)
    name_bytes = sum(len(r[7].encode()) for r in rows)
    plain_names = name_bytes + len(rows) * 12                     # the name, a length byte, and the 11-byte tail
    print(f"| names as text, sorted, with the same tail | {plain_names / len(rows):.0f} on average | {plain_names:,} | {file_chunks(plain_names):,} |")

    rng = random.Random(SEED)
    present = [r[0] for r in rng.sample(rows, 1000)]
    absent = [bytes(b for _ in range(8) for b in rng.randrange(0x78000001).to_bytes(4, "big")) for _ in range(1000)]
    assert not {r[0] for r in rows} & set(absent)
    print("\n| Lookup in | How | Rows in one read | Bytes a read | Chunks a read | Reads a lookup | Present found | Absent settled |")
    print("|---|---|---|---|---|---|---|---|")
    chunks_of = lambda nbytes: -(-nbytes // CHUNK) + 1                               # noqa: E731  the most a range of that size touches
    for name in ("pointer", "prefix"):
        data, width, keylen = built[name]
        t = Table(data, width, keylen)
        reach, (q50, q90, q99) = spread(t, (0.5, 0.9, 0.99))
        print(f"<!-- `{name}`: span {t.span:#x}; rows off their estimate by: median {q50}, 90% {q90}, 99% {q99}, most {reach} -->")
        for half in sorted({64, 256, reach}):
            t.reads.clear()
            found = sum(t.by_estimate(k, half)[0] is not None for k in present)
            settled = sum(t.by_estimate(k, half)[1] for k in absent)
            label = f"one read around the estimate, ±{half:,} rows" + (" (the table's reach)" if half == reach else "")
            nbytes = (2 * half + 1) * width
            print(f"| `{name}` | {label} | {2 * half + 1:,} | {nbytes:,} | {chunks_of(nbytes)} | 1 | {found:,} of 1,000 | {settled:,} of 1,000 |")
        t.reads.clear()
        found = sum(t.by_halving(k, 64) is not None for k in present)
        print(f"| `{name}` | halving, down to a block of 64 rows | 1, then 64 | {width}, then {64 * width:,} | 1 each "
              f"| {len(t.reads) / 1000:.1f} | {found:,} of 1,000 | — |")

    data, width, keylen = built["names"]
    t = Table(data, width, keylen)
    reach, (q50, q90, q99) = spread(t, (0.5, 0.9, 0.99))
    print(f"<!-- `names`: span {t.span:#x}; rows off their estimate by: median {q50}, 90% {q90}, 99% {q99}, most {reach} -->")
    names = [hashlib.sha256(r[7].encode()).digest() for r in rng.sample(rows, 1000)]
    no_names = [hashlib.sha256(f"no such declaration {i}".encode()).digest() for i in range(1000)]
    found = sum(t.by_estimate(k, reach)[0] is not None for k in names)
    settled = sum(t.by_estimate(k, reach)[1] for k in no_names)
    nbytes = (2 * reach + 1) * width
    print(f"| `names` | one read around the estimate, ±{reach:,} rows (the table's reach) | {2 * reach + 1:,} "
          f"| {nbytes:,} | {chunks_of(nbytes)} | 1 | {found:,} of 1,000 | {settled:,} of 1,000 |")
    keys = [data[i * width:i * width + 8] for i in range(t.n)]
    print(f"\nkeys of 8 bytes that two rows share: `prefix` {len(rows) - len({r[0][:8] for r in rows})}, "
          f"`names` {len(keys) - len(set(keys))}")

    # Names as text under a sparse top, for comparison: one top entry for every block of about 4,096 bytes.
    block_rows = max(1, CHUNK * len(rows) // plain_names)
    tops = -(-len(rows) // block_rows)
    top_bytes = sum(len(r[7].encode()) + 6 for r in sorted(rows, key=lambda r: r[7])[::block_rows])
    print(f"names as text: {tops:,} blocks of {block_rows} rows; a top with the first name of each block is {top_bytes:,} bytes, "
          f"{file_chunks(top_bytes):,} chunks; a lookup is the top, once, and one block")

    if args.second:
        second = load(args.second)
        b2 = build(second)
        print(f"\nsecond publication: {len(second):,} leaves of its own; `prefix` {len(b2['prefix'][0]):,} bytes, "
              f"{file_chunks(len(b2['prefix'][0])):,} chunks; `names` {len(b2['names'][0]):,} bytes, {file_chunks(len(b2['names'][0])):,} chunks")
        t1 = Table(*built["names"])
        t2 = Table(*b2["names"])
        both = sorted({r[7] for r in rows} & {r[7] for r in second})
        w1, w2 = spread(t1), spread(t2)
        print(f"second publication's tables: `names` reach ±{w2:,} rows, {(2 * w2 + 1) * 19:,} bytes a read")
        hits = [(t1.by_estimate(hashlib.sha256(n.encode()).digest(), w1)[0] is not None,
                 t2.by_estimate(hashlib.sha256(n.encode()).digest(), w2)[0] is not None) for n in both]
        print(f"names that both layers have: {len(both):,}; found in both `names` tables, one read each: "
              f"{sum(a and b for a, b in hits):,}")
        a1 = Table(*built["prefix"])
        a2 = Table(*b2["prefix"])
        s1, s2 = spread(a1), spread(a2)
        neither = [bytes(b for _ in range(8) for b in rng.randrange(0x78000001).to_bytes(4, "big")) for _ in range(1000)]
        print(f"addresses that both layers have: {len({r[0] for r in rows} & {r[0] for r in second}):,}")
        print(f"1,000 addresses in neither layer: settled as absent by one read of each `prefix` table: "
              f"{sum(a1.by_estimate(k, s1)[1] and a2.by_estimate(k, s2)[1] for k in neither):,}")
        mine = rng.sample(second, 1000)
        print(f"1,000 addresses of the second layer: found there {sum(a2.by_estimate(r[0], s2)[0] is not None for r in mine):,}, "
              f"and settled as absent from the first {sum(a1.by_estimate(r[0], s1)[1] for r in mine):,}; "
              f"the second table's read is ±{s2:,} rows, {(2 * s2 + 1) * 19:,} bytes")


if __name__ == "__main__":
    main()
