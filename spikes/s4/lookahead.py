"""S4, a correction: Bee reads ahead. Cold reads timed again, with and without it.

Bee 2.8.5 answers GET /bytes through a look-ahead buffer (pkg/api/bzz.go,
read on 2026-12-31): 256 KiB for a file of up to 10 MB. The first read waits
for that much from the start of the range and starts fetching the next 256 KiB.
The request header `Swarm-Lookahead-Buffer-Size: 0` turns it off. So a small
range read costs up to 128 chunks of traffic unless the header is sent, and
`reads.py` had counted chunks as never read which an earlier read had fetched.

Stand-in bytes only: one fresh blob of 3 MiB, 775 stamps. Each test has its own
chunks, laid out so that nothing read ahead can reach another test's.

    .venv/bin/python spikes/s4/lookahead.py upload LABEL
    .venv/bin/python spikes/s4/lookahead.py gateway LABEL
    .venv/bin/python spikes/s4/lookahead.py node LABEL      # once the node no longer holds what it uploaded
    .venv/bin/python spikes/s4/lookahead.py held LABEL      # a read the node holds, inside 256 KiB it does not
    .venv/bin/python spikes/s4/lookahead.py idle LABEL      # the gateway on a new, a busy and an idle connection
"""

import argparse
import asyncio
import json
import os
import pathlib
import random
import statistics
import time

import aiohttp
import fsspec
import swarmfs

from reads import ADDRESS_READ, tree_ranges

CHUNK = 4096
SIZE = 3 * 1024 * 1024
BEE = os.environ.get("QUODERAT_BEE_URL") or os.environ.get("BEE_API_URL") or "http://localhost:1633"
GATEWAY = "https://api.gateway.ethswarm.org"
HOME = pathlib.Path(os.environ.get("QUODERAT_HOME") or pathlib.Path.home() / ".local/share/quoderat") / "spikes/s4"
OFF = {"Swarm-Lookahead-Buffer-Size": "0"}

# Data chunks by test. The read-ahead-off tests come first and sit side by side; each default test has 150 chunks to itself.
LAYOUT = {
    "gateway": {"single": range(0, 12, 2), "lookup": (12, 21, 30, 39), "detector": 48, "tree": (49, 62), "default": (150, 300)},
    "node": {"single": range(75, 87, 2), "lookup": (87, 96, 105, 114), "detector": 123, "tree": (124, 137), "default": (450, 600)},
}
CANARIES = range(752, 768)


def standin(label: str) -> bytes:
    return random.Random(f"quoderat s4 stand-in look-ahead {label}").randbytes(SIZE)


def addresses(data: bytes) -> tuple:
    root, chunks = swarmfs.split(data)
    by_payload = {bytes(c[8:]): (a.hex() if isinstance(a, bytes) else a) for a, c in chunks.items()}
    return (root.hex() if isinstance(root, bytes) else root), [by_payload[data[i:i + CHUNK]] for i in range(0, SIZE, CHUNK)]


class Reader:
    def __init__(self, session, url, ref, data, chunk_addresses):
        self.s, self.url, self.ref, self.data, self.addr = session, url, ref, data, chunk_addresses

    async def chunk(self, i: int) -> float:
        start = time.perf_counter()
        async with self.s.get(f"{self.url}/chunks/{self.addr[i]}") as r:
            body = await r.read()
            assert r.status == 200, (r.status, body[:80])
        took = time.perf_counter() - start
        assert body[8:] == self.data[i * CHUNK:(i + 1) * CHUNK]
        return took

    async def span(self, off: int, n: int, ahead: bool) -> float:
        start = time.perf_counter()
        headers = {"Range": f"bytes={off}-{off + n - 1}", **({} if ahead else OFF)}
        async with self.s.get(f"{self.url}/bytes/{self.ref}", headers=headers) as r:
            body = await r.read()
            assert r.status == 206, (r.status, body[:80])
        took = time.perf_counter() - start
        assert body == self.data[off:off + n]
        return took


def ms(times) -> str:
    return " ".join(f"{t * 1000:,.0f}" for t in times)


def row(label: str, times: list) -> None:
    print(f"| {label} | {len(times)} | {statistics.median(times) * 1000:,.0f} | {ms(times)} |")


async def run(which: str, label: str) -> None:
    url = GATEWAY if which == "gateway" else BEE
    data = standin(label)
    ref, addr = addresses(data)
    lay = LAYOUT[which]
    rng = random.Random(f"offsets {label} {which}")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120)) as session:
        r = Reader(session, url, ref, data, addr)
        if which == "node":
            canary = [await r.chunk(i) for i in list(CANARIES)[:2]]
            if max(canary) < 0.05:
                print(f"the node still holds what it uploaded (canaries in {ms(canary)} ms): run this later")
                return
        await r.chunk(CANARIES[-1])                                       # opens the connection; the node holds the chunk after this
        again = await r.chunk(CANARIES[-1])
        print(f"through {url}; a chunk it holds comes back in {again * 1000:.0f} ms\n")
        print("| Read, cold | Samples | Median, ms | Each, ms |")
        print("|---|---|---|---|")
        row("one chunk by its address, `/chunks`", [await r.chunk(i) for i in lay["single"]])
        row("32 bytes, read-ahead off", [await r.span(c * CHUNK + 100, 32, False) for c in (lay["single"][0] + 1, lay["single"][2] + 1)])
        lookups = [await r.span(c * CHUNK + 7, ADDRESS_READ, False) for c in lay["lookup"]]
        row("`addresses` lookup, 32,053 bytes, read-ahead off", lookups)
        det = await r.chunk(lay["detector"])
        row("the chunk after those reads, `/chunks`: slow if nothing read ahead", [det])
        paths = []
        for first_chunk in lay["tree"]:
            first, second = tree_ranges(list(range(first_chunk, first_chunk + 13)), rng)
            start = time.perf_counter()
            await asyncio.gather(*(r.span(off, n, False) for off, n in first))
            await r.span(*second, False)
            paths.append(time.perf_counter() - start)
        row("a tree path, 17 ranges together then 1, read-ahead off", paths)
        for start_chunk in lay["default"]:
            t = await r.span(start_chunk * CHUNK + 7, ADDRESS_READ, True)
            row("`addresses` lookup, 32,053 bytes, Bee's default read-ahead", [t])
            await asyncio.sleep(4)
            probes = [await r.chunk(start_chunk + k) for k in (40, 100, 140)]
            row("then the chunks 40, 100 and 140 after its start, `/chunks`", probes)


def fine(times) -> str:
    return " ".join(f"{t * 1000:,.1f}" for t in times)


async def held(label: str, at: int) -> None:
    """Through the node: a lookup's own 9 chunks held, the rest of Bee's read-ahead window not."""
    data = standin(label)
    ref, addr = addresses(data)
    off = at * CHUNK + 7
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120)) as session:
        r = Reader(session, BEE, ref, data, addr)
        await r.chunk(CANARIES[-1])
        look = lambda ahead, n: [r.span(off, ADDRESS_READ, ahead) for _ in range(n)]      # noqa: E731
        print(f"through {BEE}: the `addresses` lookup of {ADDRESS_READ:,} bytes at chunk {at}, in this order\n")
        print("| Read | Each, ms |")
        print("|---|---|")
        print(f"| read-ahead off, the first time | {fine([await c for c in look(False, 1)])} |")
        print(f"| read-ahead off, three more | {fine([await c for c in look(False, 3)])} |")
        print(f"| Bee's default read-ahead, the first time | {fine([await c for c in look(True, 1)])} |")
        print(f"| Bee's default read-ahead, three more | {fine([await c for c in look(True, 3)])} |")
        print(f"| read-ahead off, three more | {fine([await c for c in look(False, 3)])} |")
        print(f"| one of its chunks by address, three times | {fine([await r.chunk(at + 1) for _ in range(3)])} |")


async def idle(label: str) -> None:
    """Through the gateway: the same lookup on a new connection, a busy one and an idle one."""
    data = standin(label)
    ref, addr = addresses(data)
    off = LAYOUT["gateway"]["default"][0] * CHUNK + 7                     # read through the gateway before, by `gateway`
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120)) as session:
        r = Reader(session, GATEWAY, ref, data, addr)
        look = lambda n: [r.span(off, ADDRESS_READ, False) for _ in range(n)]      # noqa: E731
        print(f"through {GATEWAY}: {ADDRESS_READ:,} bytes it has served before\n")
        print("| Read | Each, ms |")
        print("|---|---|")
        print(f"| the first request of a new connection | {ms([await c for c in look(1)])} |")
        print(f"| three more at once | {ms([await c for c in look(3)])} |")
        for pause in (1, 5, 5):
            await asyncio.sleep(pause)
            print(f"| after {pause} s idle, three in a row | {ms([await c for c in look(3)])} |")
        await asyncio.sleep(5)
        small = await r.span(off, 32, False)
        print(f"| after 5 s idle, 32 bytes, then the lookup twice | {ms([small] + [await c for c in look(2)])} |")
        await asyncio.sleep(5)
        print(f"| after 5 s idle, one chunk by address, three times | {ms([await r.chunk(150) for _ in range(3)])} |")


def cmd_upload(args) -> None:
    data = standin(args.label)
    ref, _ = addresses(data)
    client = swarmfs.SyncSwarmClient(BEE)
    usable = [s for s in client.stamps_list() if s.get("usable")]
    assert len(usable) == 1, "expected one usable batch"
    used = lambda: sum(b["collisions"] for b in client.stamp_buckets(usable[0]["batchID"])["buckets"])      # noqa: E731
    before = used()
    start = time.perf_counter()
    got = fsspec.filesystem("bzz", api_url=BEE, stamp="auto", redundancy=0).put_blob(data)
    took = time.perf_counter() - start
    time.sleep(3)
    HOME.mkdir(parents=True, exist_ok=True)
    (HOME / f"lookahead-{args.label}.json").write_text(json.dumps({"ref": got, "uploaded": time.time()}))
    print(f"{SIZE:,} bytes; reference {got} ({'as predicted' if got == ref else 'NOT as predicted'}); put_blob {took:.1f} s; stamps issued {used() - before}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("upload", "gateway", "node", "idle"):
        sub.add_parser(name).add_argument("label")
    h = sub.add_parser("held")
    h.add_argument("label")
    h.add_argument("--at", type=int, default=300, help="first chunk of the lookup; one the node has not read")
    args = ap.parse_args()
    if args.cmd == "upload":
        cmd_upload(args)
    elif args.cmd == "held":
        asyncio.run(held(args.label, args.at))
    elif args.cmd == "idle":
        asyncio.run(idle(args.label))
    else:
        asyncio.run(run(args.cmd, args.label))


if __name__ == "__main__":
    main()
