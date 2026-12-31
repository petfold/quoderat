"""S5, once D4 was closed for one file: put named files on Swarm as bare blobs and read them back.

    .venv/bin/python spikes/s5/publish.py FILE [FILE…]             # says what would go; uploads nothing
    .venv/bin/python spikes/s5/publish.py --upload FILE [FILE…]    # uploads. On a mainnet node that is a mainnet upload: ask Peter first

Each file goes with `put_blob` at redundancy level 0 (D7). Its reference is computed offline first and
the upload must return the same. Then the file is read back whole through a second node and compared.
The script does not choose the files. D4 says which of VLean's may go.
"""

import argparse
import hashlib
import json
import os
import pathlib
import time
import urllib.error
import urllib.request

import fsspec
import swarmfs

BEE = os.environ.get("QUODERAT_BEE_URL") or os.environ.get("BEE_API_URL") or "http://localhost:1633"
SECOND = "https://api.gateway.ethswarm.org"
HOME = pathlib.Path(os.environ.get("QUODERAT_HOME") or pathlib.Path.home() / ".local/share/quoderat") / "spikes/s5"


def hexed(x) -> str:
    return x.hex() if isinstance(x, bytes) else x


def describe(path: pathlib.Path) -> dict:
    data = path.read_bytes()
    root, chunks = swarmfs.split(data)
    return {"file": path.name, "bytes": len(data), "chunks": len(chunks), "ref": hexed(root),
            "sha256": hashlib.sha256(data).hexdigest(), "redundancy": 0}


def read_back(ref: str, cap: int, wait: float = 120.0) -> tuple:
    """The whole file through the second node. (bytes, seconds until it answered, seconds the answering read took)"""
    start = time.perf_counter()
    while True:
        tried = time.perf_counter()
        try:
            with urllib.request.urlopen(f"{SECOND}/bytes/{ref}", timeout=60) as r:
                data = r.read(cap + 1)
            return data, time.perf_counter() - start, time.perf_counter() - tried
        except (urllib.error.URLError, OSError):
            if time.perf_counter() - start > wait:
                raise
            time.sleep(1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=pathlib.Path)
    ap.add_argument("--upload", action="store_true")
    args = ap.parse_args()

    records = [describe(p) for p in args.files]
    print("| File | Bytes | Chunks | Reference, level 0 | SHA-256 |")
    print("|---|---|---|---|---|")
    for r in records:
        print(f"| `{r['file']}` | {r['bytes']:,} | {r['chunks']} | `{r['ref']}` | `{r['sha256']}` |")
    total = sum(r["chunks"] for r in records)
    print(f"\n{total} chunks in all, computed offline.")
    if not args.upload:
        print("Nothing uploaded. Pass --upload to send them.")
        return

    client = swarmfs.SyncSwarmClient(BEE)
    usable = [s for s in client.stamps_list() if s.get("usable")]
    assert len(usable) == 1, "expected one usable batch"
    used = lambda: sum(b["collisions"] for b in client.stamp_buckets(usable[0]["batchID"])["buckets"])      # noqa: E731
    fs = fsspec.filesystem("bzz", api_url=BEE, stamp="auto", redundancy=0)
    before = used()
    print(f"\nuploading through {BEE}, reading back through {SECOND}\n")
    print("| File | put_blob, s | Reference returned | Second node answers after, s | That read, s | Bytes back |")
    print("|---|---|---|---|---|---|")
    for path, r in zip(args.files, records):
        data = path.read_bytes()
        start = time.perf_counter()
        got = hexed(fs.put_blob(data))
        took = time.perf_counter() - start
        r["uploaded"] = time.time()
        same = "as computed" if got == r["ref"] else f"NOT as computed: {got}"
        back, after, read = read_back(r["ref"], r["bytes"])
        equal = "identical" if back == data else f"DIFFERENT ({len(back):,} bytes)"
        r["read_back"] = equal
        print(f"| `{r['file']}` | {took:.1f} | {same} | {after:.1f} | {read:.2f} | {equal} |")
    time.sleep(3)
    issued = used() - before
    print(f"\nstamps issued: {issued} (expected {total})")
    HOME.mkdir(parents=True, exist_ok=True)
    (HOME / "published.json").write_text(json.dumps({"records": records, "stamps": issued}, indent=1))


if __name__ == "__main__":
    main()
