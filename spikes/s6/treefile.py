"""S6: a digest tree in one file, laid out so that a path costs a few range reads.

Throwaway. It computes no digest. Every digest comes from `vlean inspect --json`,
through the table that spikes/s2/tree.py wrote (place, digest, declarations, name;
nodes in the order inspect prints them, a node before its subtrees).

Layout, for a cut depth K (12 here):

    header     64 bytes: b"quoderat tree 0\\n", the root digest, K, zeros
    top        the digest of every node 1 to K steps below the root, 32 bytes each,
               in heap order: the node with heap index h (root 1, children 2h and
               2h+1, left first) is slot h-2. Zeros where the tree has no node.
    directory  2^K entries of 12 bytes, one per possible node K steps down, by its
               place read as a number: byte offset (8) and length (4) of its block.
               Zeros where that node is a leaf or absent.
    blocks     for each node K steps down that has children: every node below it,
               children before parents, 33 bytes each: 0 for a leaf or 1 for a
               join, then the digest.

A reader who knows a leaf's place (a string of L and R from the root) gets its
path with: up to K reads of 32 bytes in the top, one read of 12 bytes in the
directory, and one read of a block. `Tree.path` does that and counts the reads.

    python3 spikes/s6/treefile.py build TREE.tsv OUT [--cut 12]
    python3 spikes/s6/treefile.py stat OUT
"""

import argparse
import struct
import time

MAGIC = b"quoderat tree 0\n"
HEADER = 64
DIGEST = 32
ENTRY = 12
RECORD = 33


def heap(place: str) -> int:
    """Heap index of the node at `place`: 1 for the root, then 2h for L and 2h+1 for R."""
    h = 1
    for step in place:
        h = 2 * h + (step == "R")
    return h


def build(tsv: str, out: str, cut: int) -> None:
    start = time.perf_counter()
    top = bytearray(DIGEST * (2 ** (cut + 1) - 2))
    directory = bytearray(ENTRY * 2 ** cut)
    blocks_at = HEADER + len(top) + len(directory)
    root = None
    sizes = []
    with open(out, "wb") as f:
        f.seek(blocks_at)
        offset = blocks_at
        prefix, block, stack = None, bytearray(), []      # the block being written; nodes waiting for their subtrees

        def close() -> None:
            nonlocal offset, block
            if prefix is None:
                return
            while stack:
                block.extend(stack.pop()[1])
            struct.pack_into("<QI", directory, ENTRY * int(prefix.replace("L", "0").replace("R", "1"), 2), offset, len(block))
            f.write(block)
            offset += len(block)
            sizes.append(len(block))
            block = bytearray()

        with open(tsv) as t:
            for line in t:
                place, digest, _declarations, name = line.rstrip("\n").split("\t")
                raw = bytes.fromhex(digest)
                depth = len(place)
                if depth == 0:
                    root = raw
                elif depth <= cut:
                    slot = DIGEST * (heap(place) - 2)
                    top[slot:slot + DIGEST] = raw
                else:
                    if place[:cut] != prefix:
                        close()
                        prefix = place[:cut]
                    # a node comes before its subtrees; write it once they are done
                    while stack and stack[-1][0] >= depth:
                        block.extend(stack.pop()[1])
                    stack.append((depth, (b"\x00" if name else b"\x01") + raw))
            close()
        f.seek(0)
        f.write(MAGIC + root + bytes([cut]) + bytes(HEADER - len(MAGIC) - DIGEST - 1))
        f.write(top)
        f.write(directory)
    sizes.sort()
    total = blocks_at + sum(sizes)
    print(f"cut {cut}: header {HEADER}, top {len(top):,}, directory {len(directory):,}, "
          f"{len(sizes):,} blocks of {sum(sizes):,} bytes; file {total:,} bytes; built in {time.perf_counter() - start:.1f} s")
    print(f"block bytes: min {sizes[0]:,}, median {sizes[len(sizes) // 2]:,}, mean {sum(sizes) / len(sizes):,.0f}, "
          f"90% {sizes[int(len(sizes) * 0.9)]:,}, max {sizes[-1]:,}")


class Tree:
    """Reads paths from a tree file through `read(offset, length)`, and counts what it asked for."""

    def __init__(self, read):
        self.read = read
        self.reads = []                                   # (offset, length) of every range asked for
        head = self._get(0, HEADER)
        assert head[:len(MAGIC)] == MAGIC, "not a tree file"
        self.root = head[len(MAGIC):len(MAGIC) + DIGEST].hex()
        self.cut = head[len(MAGIC) + DIGEST]
        self.top_at = HEADER
        self.directory_at = HEADER + DIGEST * (2 ** (self.cut + 1) - 2)

    def _get(self, offset: int, length: int) -> bytes:
        self.reads.append((offset, length))
        data = self.read(offset, length)
        assert len(data) == length, (offset, length, len(data))
        return data

    def path(self, place: str) -> list:
        """The path of the leaf at `place`, leaf end first: [direction, sibling digest] for each step."""
        steps = {}
        for j in range(1, min(len(place), self.cut) + 1):
            sibling = heap(place[:j]) ^ 1
            steps[j] = self._get(self.top_at + DIGEST * (sibling - 2), DIGEST)
        if len(place) > self.cut:
            entry = int(place[:self.cut].replace("L", "0").replace("R", "1"), 2)
            offset, length = struct.unpack("<QI", self._get(self.directory_at + ENTRY * entry, ENTRY))
            assert length, "no block for this place"
            block = self._get(offset, length)
            stack = []
            for i in range(0, length, RECORD):
                digest = block[i + 1:i + RECORD]
                if block[i]:
                    right, left = stack.pop(), stack.pop()
                    stack.append((digest, left, right))
                else:
                    stack.append((digest, None, None))
            assert len(stack) == 2, "block is not the two subtrees of one node"
            left, right = stack
            for j in range(self.cut + 1, len(place) + 1):
                here, other = (left, right) if place[j - 1] == "L" else (right, left)
                steps[j] = other[0]
                _, left, right = here
            assert left is None and right is None, "the place does not end at a leaf"
        return [[0 if place[j - 1] == "L" else 1, steps[j].hex()] for j in range(len(place), 0, -1)]


def file_reader(path: str):
    f = open(path, "rb")

    def read(offset: int, length: int) -> bytes:
        f.seek(offset)
        return f.read(length)

    return read


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("tsv")
    b.add_argument("out")
    b.add_argument("--cut", type=int, default=12)
    s = sub.add_parser("stat")
    s.add_argument("file")
    args = ap.parse_args()
    if args.cmd == "build":
        build(args.tsv, args.out, args.cut)
    else:
        tree = Tree(file_reader(args.file))
        print(f"root {tree.root}, cut {tree.cut}, top at {tree.top_at:,}, directory at {tree.directory_at:,}")


if __name__ == "__main__":
    main()
