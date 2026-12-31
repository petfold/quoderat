"""S2 steps 4 and 5: what `vlean open` costs, and what is in the claim it writes.

Throwaway. Picks leaves from the listing anatomy.py wrote, with a fixed seed,
opens them by address with stock `vlean open`, and measures time, peak memory
and the bytes of each part of the claim. Claims are written outside this
repository (D4).

    python3 spikes/s2/opening.py PUB LISTING [--counts 1 10 1000] [--base FILE]... [--work DIR]
"""

import argparse
import json
import os
import pathlib
import random
import resource
import subprocess
import time

HERE = pathlib.Path(__file__).resolve().parent
VLEAN_REPO = HERE.parents[2] / "vlean"
HOME = pathlib.Path(os.environ.get("QUODERAT_HOME", "~/.local/share/quoderat")).expanduser()


def run(argv, timeout=3600):
    """Run one child; return exit code, stdout, stderr, wall seconds and its peak RSS in kB."""
    start = time.perf_counter()
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, err = proc.communicate()
        err += "\ntimeout"
    wall = time.perf_counter() - start
    peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss   # the largest child so far
    return proc.returncode, out.strip(), err.strip(), wall, peak


def parts(claim: pathlib.Path):
    sizes = {"header": 0, "set": 0, "opening": 0, "proof": 0}
    counts = dict.fromkeys(sizes, 0)
    openings = []
    with open(claim, "rb") as f:
        for line in f:
            rec = json.loads(line)
            sizes[rec["k"]] += len(line)
            counts[rec["k"]] += 1
            if rec["k"] == "opening":
                openings.append((rec["address"], len(line), len(rec["path"])))
    return sizes, counts, openings


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pub")
    ap.add_argument("listing")
    ap.add_argument("--counts", type=int, nargs="+", default=[1, 10, 1000])
    ap.add_argument("--base", action="append", default=[])
    ap.add_argument("--seed", type=int, default=20261231)
    ap.add_argument("--vlean", default=os.environ.get("QUODERAT_VLEAN", str(VLEAN_REPO / "target/release/vlean")))
    ap.add_argument("--work", default=str(HOME / "spikes/s2"))
    args = ap.parse_args()

    work = pathlib.Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    depth = {}
    with open(args.listing) as f:
        for line in f:
            rec = json.loads(line)
            depth[rec["address"]] = rec["depth"]
    pool = sorted(depth)
    random.Random(args.seed).shuffle(pool)
    base_flags = [flag for b in args.base for flag in ("--base", b)]
    tag = pathlib.Path(args.pub).stem

    print("| Selectors | Exit | Wall, s | Peak memory, MiB | Claim, bytes | header | sets | openings | proof | Bytes an opening |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    log = []
    for n in args.counts:
        chosen = pool[:n]
        out_file = work / f"{tag}-{n}.vclaim"
        out_file.unlink(missing_ok=True)
        argv = [args.vlean, "open", args.pub, *[f"address={a}" for a in chosen], "-o", str(out_file), *base_flags, "--json"]
        code, out, err, wall, peak = run(argv)
        row = {"n": n, "exit": code, "wall": round(wall, 2), "peak_kb": peak, "stdout": out[:2000], "stderr": err[-2000:]}
        if code == 0:
            sizes, counts, openings = parts(out_file)
            total = out_file.stat().st_size
            mism = [(a, steps, depth[a]) for a, _, steps in openings if depth[a] != steps]
            row.update(total=total, sizes=sizes, counts=counts, opening_lengths=[length for _, length, _ in openings],
                       path_steps=[steps for _, _, steps in openings], depth_mismatches=len(mism),
                       order_kept=[a for a, _, _ in openings] == chosen,
                       same_set_of_addresses=sorted(a for a, _, _ in openings) == sorted(chosen))
            print(f"| {n:,} | {code} | {wall:.2f} | {peak / 1024:,.0f} | {total:,} | {sizes['header']:,} | "
                  f"{sizes['set']:,} ({counts['set']}) | {sizes['opening']:,} ({counts['opening']:,}) | {sizes['proof']:,} | "
                  f"{sizes['opening'] / max(1, counts['opening']):,.0f} |")
        else:
            print(f"| {n:,} | {code} | {wall:.2f} | {peak / 1024:,.0f} | — | | | | | {' '.join(err.split())[:160]} |")
        log.append(row)
    (work / f"{tag}-opening.json").write_text(json.dumps(log, indent=1))
    for row in log:
        if "path_steps" in row:
            steps = sorted(row["path_steps"])
            lens = sorted(row["opening_lengths"])
            print(f"\n{row['n']:,} selectors: path steps min {steps[0]}, median {steps[len(steps) // 2]}, max {steps[-1]}; "
                  f"opening line bytes min {lens[0]:,}, median {lens[len(lens) // 2]:,}, max {lens[-1]:,}; "
                  f"openings whose path length differs from the depth in the listing: {row['depth_mismatches']}; "
                  f"openings in the order asked: {row['order_kept']}; the same addresses as asked: {row['same_set_of_addresses']}")
    print(f"\nclaims and log in {work}")


if __name__ == "__main__":
    main()
