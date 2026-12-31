"""S4: what a lookup's reads cost on Swarm, cold. Stand-in bytes only.

Uploads one fresh blob of 2 MiB of seeded random bytes, a slice the shape of a
table, and reads ranges of the sizes `tables.py` and S6 counted. Every range
is taken from chunks that no reader has asked for before.

    .venv/bin/python spikes/s4/reads.py upload LABEL      # 517 stamps
    .venv/bin/python spikes/s4/reads.py gateway LABEL     # cold reads through the second node
    .venv/bin/python spikes/s4/reads.py node LABEL        # other cold reads through the uploading node, later
"""

import argparse
import asyncio
import json
import os
import pathlib
import random
import statistics
import time

import fsspec
import swarmfs

CHUNK = 4096
SIZE = 2 * 1024 * 1024
BEE = os.environ.get("QUODERAT_BEE_URL") or os.environ.get("BEE_API_URL") or "http://localhost:1633"
GATEWAY = "https://api.gateway.ethswarm.org"
HOME = pathlib.Path(os.environ.get("QUODERAT_HOME") or pathlib.Path.home() / ".local/share/quoderat") / "spikes/s4"
ADDRESS_READ = 32_053        # tables.py: 1,687 rows of 19 bytes
NAME_READ = 38_209           # tables.py: 2,011 rows of 19 bytes
WINDOW = 10 * CHUNK          # the most chunks either read touches


def standin(label: str) -> bytes:
    return random.Random(f"quoderat s4 stand-in table slice {label}").randbytes(SIZE)


def plan(label: str) -> dict:
    """Which chunks each test reads. Nothing overlaps. The last chunks are left for the visibility
    probe, and the first ten are left out because a check by hand read the first byte."""
    chunks = list(range(10, SIZE // CHUNK - 2))
    windows = [chunks[i:i + 10] for i in range(0, len(chunks) - 9, 10)]
    random.Random(f"plan {label}").shuffle(windows)
    it = iter(windows)
    take = lambda n: [next(it) for _ in range(n)]                    # noqa: E731
    pair = lambda n: [next(it) + next(it) for _ in range(n)]         # noqa: E731  a tree path touches 13 chunks
    return {"gw_address": take(8), "gw_name": take(8), "gw_tree": pair(5), "gw_tree_seq": pair(3),
            "node_address": take(5), "node_tree": pair(4), "node_tree_seq": pair(2)}


def tree_ranges(window: list, rng: random.Random) -> tuple:
    """A path in a tree file cut at 16, as S6 counted it: 16 digests in 11 chunks, since the six upper
    levels share the first, and a directory entry; then one block."""
    first = [(window[0] * CHUNK + rng.randrange(0, CHUNK - 32), 32) for _ in range(6)]
    first += [(c * CHUNK + rng.randrange(0, CHUNK - 32), 32) for c in window[1:11]]
    first += [(window[11] * CHUNK + rng.randrange(0, CHUNK - 12), 12)]
    second = (window[12] * CHUNK + rng.randrange(0, CHUNK - 840), 840)
    return first, second


async def read(client, ref, data, off, n) -> float:
    start = time.perf_counter()
    got = await client.bytes_get(ref, off, off + n)
    took = time.perf_counter() - start
    assert got == data[off:off + n], "bytes differ"
    return took


def line(label: str, times: list, requests: str, nbytes: str) -> None:
    times = sorted(times)
    print(f"| {label} | {len(times)} | {requests} | {nbytes} | {statistics.median(times) * 1000:,.0f} | {times[int(0.9 * (len(times) - 1) + 0.5)] * 1000:,.0f} | {times[-1] * 1000:,.0f} |")


async def run(url: str, which: str, label: str) -> None:
    data = standin(label)
    ref = json.loads((HOME / f"reads-{label}.json").read_text())["ref"]
    p = plan(label)
    rng = random.Random(f"offsets {label} {which}")
    client = swarmfs.SwarmClient(url)
    try:
        await read(client, ref, data, SIZE - 32, 32)                 # open the connection; the last chunk is no test's
        print(f"through {url}\n")
        print("| Lookup | Lookups | Requests each | Bytes each | Median, ms | 90%, ms | Slowest, ms |")
        print("|---|---|---|---|---|---|---|")
        if which == "gateway":
            cold = [await read(client, ref, data, w[0] * CHUNK + rng.randrange(0, WINDOW - ADDRESS_READ), ADDRESS_READ) for w in p["gw_address"]]
            line("`addresses`, one read, chunks never read", cold, "1", f"{ADDRESS_READ:,}")
            rng2 = random.Random(f"offsets {label} {which}")
            warm = [await read(client, ref, data, w[0] * CHUNK + rng2.randrange(0, WINDOW - ADDRESS_READ), ADDRESS_READ) for w in p["gw_address"]]
            line("the same again", warm, "1", f"{ADDRESS_READ:,}")
            cold = [await read(client, ref, data, w[0] * CHUNK + rng.randrange(0, WINDOW - NAME_READ), NAME_READ) for w in p["gw_name"]]
            line("`names`, one read, chunks never read", cold, "1", f"{NAME_READ:,}")
            tree, tree_seq = p["gw_tree"], p["gw_tree_seq"]
        else:
            cold = [await read(client, ref, data, w[0] * CHUNK + rng.randrange(0, WINDOW - ADDRESS_READ), ADDRESS_READ) for w in p["node_address"]]
            line("`addresses`, one read, chunks this node must fetch", cold, "1", f"{ADDRESS_READ:,}")
            tree, tree_seq = p["node_tree"], p["node_tree_seq"]

        together = []
        for w in tree:
            first, second = tree_ranges(w, rng)
            start = time.perf_counter()
            await asyncio.gather(*(read(client, ref, data, off, n) for off, n in first))
            await read(client, ref, data, *second)
            together.append(time.perf_counter() - start)
        line("a tree path: 17 ranges together, then 1", together, "18", "1,364")
        in_turn = []
        for w in tree_seq:
            first, second = tree_ranges(w, rng)
            start = time.perf_counter()
            for off, n in first + [second]:
                await read(client, ref, data, off, n)
            in_turn.append(time.perf_counter() - start)
        line("a tree path: the same 18 one after another", in_turn, "18", "1,364")
    finally:
        await client.close()


def cmd_upload(args) -> None:
    data = standin(args.label)
    predicted = swarmfs.content_address(data).hex()
    client = swarmfs.SyncSwarmClient(BEE)
    usable = [s for s in client.stamps_list() if s.get("usable")]
    assert len(usable) == 1, "expected one usable batch"
    batch = usable[0]["batchID"]
    used = lambda: sum(b["collisions"] for b in client.stamp_buckets(batch)["buckets"])      # noqa: E731
    before = used()
    fs = fsspec.filesystem("bzz", api_url=BEE, stamp="auto", redundancy=0)
    start = time.perf_counter()
    ref = fs.put_blob(data)
    took = time.perf_counter() - start
    time.sleep(2)
    HOME.mkdir(parents=True, exist_ok=True)
    (HOME / f"reads-{args.label}.json").write_text(json.dumps({"ref": ref, "uploaded": time.time()}))
    print(f"{SIZE:,} bytes; reference {ref} ({'as predicted' if ref == predicted else 'NOT as predicted: ' + predicted}); "
          f"put_blob {took:.1f} s; stamps issued {used() - before}")
    gw = fsspec.filesystem("bzz", api_url=GATEWAY, allow_gateway=True, verify=False, timeout=300)
    start = time.perf_counter()
    while True:
        try:
            assert gw.read_reference(ref, SIZE - 32, SIZE) == data[-32:]
            break
        except (FileNotFoundError, OSError):          # not there yet
            if time.perf_counter() - start > 600:
                raise
            time.sleep(3)
    print(f"the second node read its last 32 bytes {time.perf_counter() - start:.1f} s later")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("upload", "gateway", "node"):
        sub.add_parser(name).add_argument("label")
    args = ap.parse_args()
    if args.cmd == "upload":
        cmd_upload(args)
    else:
        asyncio.run(run(GATEWAY if args.cmd == "gateway" else BEE, args.cmd, args.label))


if __name__ == "__main__":
    main()
