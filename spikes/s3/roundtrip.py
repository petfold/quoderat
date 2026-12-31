"""S3, and step 6 of S6: a round trip through Swarm with stand-in bytes.

Throwaway. The node this ran against is on mainnet, so nothing of VLean's goes
through it (D4): every upload here is seeded random bytes of the same length
and shape as the file it stands for. What Swarm does with a blob does not
depend on what is in it.

Uploads go through swarmfs as the project will use it:
`fsspec.filesystem("bzz", stamp="auto", redundancy=0)` and `fs.put_blob`.
Reads come back through a second node, a public gateway, so they are not
served from the uploader's own disk. The batch's use is read from
`/stamps/{id}/buckets` before and after each upload, as a count of stamps issued.

    .venv/bin/python spikes/s3/roundtrip.py plan                 # sizes and chunks; touches nothing
    .venv/bin/python spikes/s3/roundtrip.py run  [--gateway URL] # uploads about 1,400 chunks
    .venv/bin/python spikes/s3/roundtrip.py variants             # the claim stand-in at the default redundancy, and as a manifest
    .venv/bin/python spikes/s3/roundtrip.py read [--gateway URL] # range reads and whole reads, from the log of a run
    .venv/bin/python spikes/s3/roundtrip.py cold LABEL           # a fresh 1 MiB blob (259 chunks), read by range only
    .venv/bin/python spikes/s3/roundtrip.py price                # S0's table again, with measured sizes; asks the node its price

It spends no xBZZ. It uses slots of an existing batch. Ask before running it on a batch that is not yours.
"""

import argparse
import hashlib
import json
import math
import os
import pathlib
import random
import statistics
import time

import fsspec
import swarmfs
from swarmfs import stamps

CHUNK = 4096
WORK = pathlib.Path(os.environ.get("QUODERAT_HOME") or pathlib.Path.home() / ".local/share/quoderat") / "spikes/s3"
BEE = os.environ.get("QUODERAT_BEE_URL") or os.environ.get("BEE_API_URL") or "http://localhost:1633"
GATEWAY = "https://api.gateway.ethswarm.org"

# lengths of the files these stand for (S1, S2)
CLAIM = 446_898          # the published claim
PROOF = 573_546          # the proof line of Mathlib's publication
HEAD = 4_096             # a padded claim's head
BIG = 4 << 20            # a slice of a publication or of a tree file, for range reads


def standin(label: str, n: int) -> bytes:
    return random.Random(f"quoderat s3 stand-in {label}").randbytes(n)


def blobs() -> dict:
    proof = standin("proof", PROOF)
    out = {"claim": standin("claim", CLAIM), "proof": proof}
    for i in range(10):
        out[f"padded-{i}"] = standin(f"head {i}", HEAD) + proof
    out["big"] = standin("big", BIG)
    return out


def file_chunks(nbytes: int) -> int:
    return stamps.stamped_chunks(max(1, math.ceil(nbytes / CHUNK)), redundancy=0)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cmd_plan(_args) -> None:
    seen, total = set(), 0
    print("| Stand-in | Bytes | Chunks | New chunks | Reference, computed offline | SHA-256 |")
    print("|---|---|---|---|---|---|")
    for label, data in blobs().items():
        ref, chunks = swarmfs.split(data)
        assert len(chunks) == file_chunks(len(data)) and ref == swarmfs.content_address(data)
        new = set(chunks) - seen
        seen |= set(chunks)
        total += len(new)
        print(f"| {label} | {len(data):,} | {len(chunks)} | {len(new)} | `{ref.hex()}` | `{sha(data)[:16]}…` |")
    print(f"\nnew chunks in all, at redundancy 0: {total:,}")


class Node:
    """The uploading node: swarmfs for the blobs, its client for the batch's buckets."""

    def __init__(self):
        self.fs = fsspec.filesystem("bzz", api_url=BEE, stamp="auto", redundancy=0)
        self.client = swarmfs.SyncSwarmClient(BEE)
        usable = [s for s in self.client.stamps_list() if s.get("usable")]
        assert len(usable) == 1, "expected one usable batch; name it in QUODERAT_BATCH otherwise"
        self.batch = os.environ.get("QUODERAT_BATCH") or usable[0]["batchID"]
        self.depth = usable[0]["depth"]

    def used(self) -> int:
        return sum(b["collisions"] for b in self.client.stamp_buckets(self.batch)["buckets"])


def wait_visible(gw, ref: str, limit: float = 900) -> float:
    """Seconds until the second node can read the first byte."""
    start = time.perf_counter()
    while True:
        try:
            gw.read_reference(ref, 0, 1)
            return time.perf_counter() - start
        except Exception as e:  # noqa: BLE001 - any failure means not there yet
            if time.perf_counter() - start > limit:
                raise TimeoutError(f"{ref} not readable through the second node after {limit} s: {e}") from e
            time.sleep(3)


def timed(f, *a):
    start = time.perf_counter()
    out = f(*a)
    return out, time.perf_counter() - start


def cmd_run(args) -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    node = Node()
    mode = node.client.health()
    chain = node.client.chainstate()
    print(f"node {BEE}: Bee {mode.get('version')}, chain block {chain.get('block')}, price {chain.get('currentPrice')} PLUR per chunk per block")
    print(f"batch: depth {node.depth}, {node.used():,} stamps issued before this run; second node: {args.gateway}\n")
    gw = fsspec.filesystem("bzz", api_url=args.gateway, allow_gateway=True, verify=False, timeout=300)
    log = {"gateway": args.gateway, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "blobs": {}}
    start_used = node.used()

    print("| Stand-in | Bytes | Chunks | Reference as predicted | Stamps issued | `put_blob`, s | Until the second node reads it, s | Cold read, s | Warm read, s | Bytes back the same |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for label, data in blobs().items():
        predicted = swarmfs.content_address(data).hex()
        before = node.used()
        ref, t_put = timed(node.fs.put_blob, data)
        issued = node.used() - before
        t_visible = wait_visible(gw, ref)
        back, t_cold = timed(gw.read_reference, ref)
        back2, t_warm = timed(gw.read_reference, ref)
        same = sha(back) == sha(data) == sha(back2)
        log["blobs"][label] = {"bytes": len(data), "chunks": file_chunks(len(data)), "ref": ref, "predicted": predicted,
                               "sha256": sha(data), "issued": issued, "put": t_put, "visible": t_visible,
                               "cold": t_cold, "warm": t_warm, "same": same}
        print(f"| {label} | {len(data):,} | {file_chunks(len(data))} | {'yes' if ref == predicted else 'NO'} | {issued} "
              f"| {t_put:.1f} | {t_visible:.1f} | {t_cold:.1f} | {t_warm:.1f} | {'yes' if same else 'NO'} |")
        (WORK / "run.json").write_text(json.dumps(log, indent=1))
    log["issued_total"] = node.used() - start_used
    print(f"\nstamps issued by the whole run: {log['issued_total']:,}")
    (WORK / "run.json").write_text(json.dumps(log, indent=1))


def cmd_variants(args) -> None:
    """Step 6: the same bytes at swarmfs's default redundancy, and as a manifest."""
    node = Node()
    log = json.loads((WORK / "run.json").read_text())
    data = blobs()["claim"]
    level0 = log["blobs"]["claim"]["ref"]
    before = node.used()
    default = fsspec.filesystem("bzz", api_url=BEE, stamp="auto")                 # swarmfs's default level
    ref_default = default.put_blob(data)
    mid = node.used()
    tmp = WORK / "claim-standin.bin"
    tmp.write_bytes(data)
    manifest = node.fs.upload(str(tmp))                                          # POST /bzz: a manifest around the file
    after = node.used()
    print(f"redundancy 0, `put_blob`:        `{level0}`")
    print(f"swarmfs default (level {default.redundancy}), `put_blob`: `{ref_default}`  ({mid - before} stamps issued)")
    print(f"redundancy 0, `fs.upload`:       `{manifest}`  ({after - mid} stamps issued)")
    log["variants"] = {"default_level": default.redundancy, "default_ref": ref_default, "default_issued": mid - before,
                       "manifest": str(manifest), "manifest_issued": after - mid}
    (WORK / "run.json").write_text(json.dumps(log, indent=1))


def cmd_read(args) -> None:
    """Range reads and whole reads through the second node, from the log of a run."""
    log = json.loads((WORK / "run.json").read_text())
    gw = fsspec.filesystem("bzz", api_url=args.gateway, allow_gateway=True, verify=False, timeout=300)
    gwv = fsspec.filesystem("bzz", api_url=args.gateway, allow_gateway=True, timeout=300)       # chunk verification on
    own = fsspec.filesystem("bzz", api_url=BEE, redundancy=0)
    data = blobs()
    big = log["blobs"]["big"]["ref"]
    rng = random.Random("quoderat s3 ranges")

    def ranges(label, fs, spans):
        times = []
        for off, n in spans:
            got, t = timed(fs.read_reference, big, off, off + n)
            assert got == data["big"][off:off + n]
            times.append(t)
        times.sort()
        print(f"| {label} | {len(spans)} | {sum(n for _, n in spans):,} | {statistics.median(times) * 1000:.0f} "
              f"| {times[int(len(times) * 0.9)] * 1000:.0f} | {times[-1] * 1000:.0f} | {sum(times):.1f} |")

    path = [(rng.randrange(0, BIG - 32) // 32 * 32, 32) for _ in range(17)] + [(rng.randrange(0, BIG - 4200), 4158)]
    lines = [(rng.randrange(0, BIG - 500), 493) for _ in range(20)]
    print("| Reads of the 4 MiB stand-in | Requests | Bytes | Median, ms | 90%, ms | Slowest, ms | All, s |")
    print("|---|---|---|---|---|---|---|")
    ranges("its first 233 bytes, second node, first time", gw, [(0, 233)])
    ranges("its first 233 bytes, second node, again", gw, [(0, 233)])
    ranges("20 ranges of 493 bytes, a leaf line each, second node, first time", gw, lines)
    ranges("the same 20, again", gw, lines)
    ranges("a path in a tree file cut at 16: 17 ranges of 32 bytes and one of 4,158, second node, first time", gw, path)
    ranges("the same path, again", gw, path)
    ranges("the same path through the uploading node", own, path)

    print("\n| Whole reads | Bytes | Seconds |")
    print("|---|---|---|")
    for label in ("claim", "padded-3"):
        ref = log["blobs"][label]["ref"]
        for what, fs in (("second node, `/bytes`", gw), ("second node, each chunk verified by swarmfs", gwv), ("the uploading node", own)):
            got, t = timed(fs.read_reference, ref)
            assert got == data[label]
            print(f"| {label}, {what} | {len(got):,} | {t:.2f} |")


def cmd_cold(args) -> None:
    """Range reads of a blob that no reader has fetched before: what a cold lookup costs."""
    node = Node()
    data = standin(f"cold {args.label}", 1 << 20)
    gw = fsspec.filesystem("bzz", api_url=args.gateway, allow_gateway=True, verify=False, timeout=300)
    own = fsspec.filesystem("bzz", api_url=BEE, redundancy=0)
    before = node.used()
    ref, t_put = timed(node.fs.put_blob, data)
    print(f"1 MiB stand-in `{ref}`: {node.used() - before} stamps issued, `put_blob` {t_put:.2f} s; reference as predicted: "
          f"{ref == swarmfs.content_address(data).hex()}")
    # the last chunk is read first, so the wait does not warm any chunk used below
    last = len(data) - 32
    start = time.perf_counter()
    while True:
        try:
            assert gw.read_reference(ref, last, last + 32) == data[last:]
            break
        except Exception:  # noqa: BLE001
            if time.perf_counter() - start > 900:
                raise
            time.sleep(2)
    print(f"the second node read its last 32 bytes {time.perf_counter() - start:.1f} s after `put_blob` returned\n")
    rng = random.Random(f"quoderat s3 cold ranges {args.label}")
    leaves = rng.sample(range(0, 250), 80)               # distinct data chunks, none of them the last
    spans = [(c * CHUNK + rng.randrange(0, CHUNK - 32) // 32 * 32, 32) for c in leaves]
    line_spans = [(c * CHUNK + rng.randrange(0, CHUNK - 500), 493) for c in leaves]

    def ranges(label, fs, which):
        times = []
        for off, n in which:
            got, t = timed(fs.read_reference, ref, off, off + n)
            assert got == data[off:off + n]
            times.append(t)
        times.sort()
        print(f"| {label} | {len(which)} | {statistics.median(times) * 1000:.0f} | {times[int(len(times) * 0.9)] * 1000:.0f} "
              f"| {times[-1] * 1000:.0f} | {sum(times):.1f} |")

    print("| Range reads, one data chunk each | Requests | Median, ms | 90%, ms | Slowest, ms | All, s |")
    print("|---|---|---|---|---|---|")
    ranges("second node, 32 bytes, chunks never read before", gw, spans[:20])
    ranges("second node, the same again", gw, spans[:20])
    ranges("second node, 493 bytes, chunks never read before", gw, line_spans[20:40])
    ranges("uploading node, 32 bytes, chunks it has not read back", own, spans[40:60])
    ranges("uploading node, the same again", own, spans[40:60])
    ranges("uploading node, 493 bytes, chunks it has not read back", own, line_spans[60:80])


def cmd_price(_args) -> None:
    """What a batch for each stored form costs, at the node's price now. Planning calls only."""
    chain = swarmfs.SyncSwarmClient(BEE).chainstate()
    price = int(chain["currentPrice"])

    def depth_for(chunks: int) -> int:
        depth = stamps.MIN_DEPTH
        while stamps.overflow_risk(chunks, depth) > stamps.DEFAULT_RISK:
            depth += 1
        return depth

    def bzz(depth: int, days: int) -> float:
        return stamps.batch_cost_bzz(stamps.ttl_to_amount(days * 86_400, price), depth)

    pubs = file_chunks(142_295_658) + file_chunks(7_298_774)
    tables = file_chunks(739_452 * 100) + file_chunks(739_452 * 50)          # row sizes still guessed (S4)
    tree = file_chunks(49_821_400)                                           # S6, cut at 16
    plain = file_chunks(374_578_817)
    rows = [
        ("(a) the first set: the published claim and 108 padded claims of Mathlib's publication", 111 + 145 + 107 * 3),
        ("Both publications as published", pubs),
        ("The same with the two tables (guessed rows)", pubs + tables),
        ("The same with the tree file and Mathlib's publication unpacked: every declaration served", pubs + tables + tree + plain),
        ("(b) every opening of Mathlib's publication, alone", file_chunks(1_402_435_331)),
    ]
    print(f"price: {price:,} PLUR per chunk per block at block {chain['block']}; swarmfs {swarmfs.__version__}, redundancy 0, overflow risk 1%\n")
    print("| Stored | Chunks | Batch depth | xBZZ a month | xBZZ a year |")
    print("|---|---|---|---|---|")
    for label, chunks in rows:
        d = depth_for(chunks)
        print(f"| {label} | {chunks:,} | {d} | {bzz(d, 30):.2f} | {bzz(d, 365):.1f} |")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan")
    sub.add_parser("price")
    for name in ("run", "variants", "read", "cold"):
        p = sub.add_parser(name)
        p.add_argument("--gateway", default=GATEWAY)
        if name == "cold":
            p.add_argument("label")
    args = ap.parse_args()
    {"plan": cmd_plan, "run": cmd_run, "variants": cmd_variants, "read": cmd_read, "cold": cmd_cold, "price": cmd_price}[args.cmd](args)


if __name__ == "__main__":
    main()
