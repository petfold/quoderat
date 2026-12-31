"""S1 step 4: controls on the published Riemann hypothesis claim.

Throwaway. Runs stock `vlean verify --json` on the claim as published, then on
variants of the flags and of the file. Every variant marked 1 must be rejected.
The variants are written outside this repository (D4).

    python3 spikes/s1/controls.py [--vlean BIN] [--claim FILE] [--work DIR]

Nothing here hashes or checks a proof: it changes bytes and reports what the
verifier says.
"""

import argparse
import base64
import json
import os
import pathlib
import subprocess
import time

HERE = pathlib.Path(__file__).resolve().parent
VLEAN_REPO = HERE.parents[2] / "vlean"
HOME = pathlib.Path(os.environ.get("QUODERAT_HOME", "~/.local/share/quoderat")).expanduser()

ADDRESS = "3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d"
AXIOMS = [
    "060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc",
    "194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8",
    "76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4",
]
MATHLIB_ROOT = "084ec02d5f6f05d4519ba5ab1c796e6074e1bdc65bbf960f19fe5afa51875979"


def allow(axioms):
    return [flag for a in axioms for flag in ("--allow-axiom", a)]


def other_digit(c: str) -> str:
    return "0" if c != "0" else "1"


def flip_hex(line: bytes, digest: str, at: int = -1) -> bytes:
    """One hex digit of one digest changed; the digest must occur once in the line."""
    old = digest.encode()
    assert line.count(old) == 1, digest
    i = at % len(digest)
    new = digest[:i] + other_digit(digest[i]) + digest[i + 1:]
    return line.replace(old, new.encode())


def variants(raw: bytes):
    lines = raw.split(b"\n")
    assert lines[-1] == b"" and len(lines) == 5, "expected four LF-terminated lines"
    header, aset, opening, proof = lines[:4]
    rec = json.loads(proof)
    info = json.loads(opening)["info"]
    first_sibling = json.loads(opening)["path"][0][1]

    def join(h=header, s=aset, o=opening, p=proof) -> bytes:
        return b"\n".join([h, s, o, p]) + b"\n"

    def proof_with(data: bytes) -> bytes:
        text = base64.b64encode(data).decode()
        assert proof.count(rec["data"].encode()) == 1
        return proof.replace(rec["data"].encode(), text.encode())

    pbytes = bytearray(base64.b64decode(rec["data"], validate=True))

    def bit_flipped(pos: int) -> bytes:
        b = bytearray(pbytes)
        b[pos] ^= 0x01
        return proof_with(bytes(b))

    std = allow(AXIOMS)
    yield "as published", 0, raw, ADDRESS, std

    # the flags
    yield "wrong address: last digit changed", 1, raw, ADDRESS[:-1] + other_digit(ADDRESS[-1]), std
    yield "wrong address: the info digest given as the address", 1, raw, info, std
    for i in range(3):
        yield f"axiom {i + 1} of 3 left out of the allowed list", 1, raw, ADDRESS, allow(AXIOMS[:i] + AXIOMS[i + 1:])
    yield "--no-axioms", 1, raw, ADDRESS, ["--no-axioms"]
    yield "--allow-any-axioms (not a control: shows what is reported)", 0, raw, ADDRESS, ["--allow-any-axioms"]

    # the proof record
    n = len(pbytes)
    for name, pos in (("first", 0), ("middle", n // 2), ("last", n - 1)):
        yield f"proof: one bit flipped in its {name} byte", 1, join(p=bit_flipped(pos)), ADDRESS, std
    yield "proof: last byte dropped", 1, join(p=proof_with(bytes(pbytes[:-1]))), ADDRESS, std

    # the file's shape
    yield "truncated: final LF missing", 1, raw[:-1], ADDRESS, std
    yield "truncated: cut at half its length", 1, raw[: len(raw) // 2], ADDRESS, std
    yield "truncated: no proof line", 1, b"\n".join([header, aset, opening]) + b"\n", ADDRESS, std
    yield "trailing: a blank line", 1, raw + b"\n", ADDRESS, std
    yield "trailing: the proof line a second time", 1, raw + proof + b"\n", ADDRESS, std
    yield "trailing: an `empty` record", 1, raw + b'{"k":"empty"}\n', ADDRESS, std
    yield "trailing: one byte after the last LF", 1, raw + b"x", ADDRESS, std
    yield "CR before every LF", 1, raw.replace(b"\n", b"\r\n"), ADDRESS, std
    yield "CR before the last LF only", 1, raw[:-1] + b"\r\n", ADDRESS, std
    yield "a byte order mark first", 1, b"\xef\xbb\xbf" + raw, ADDRESS, std

    # the opening, the set and the header
    yield "opening: one digit of the first sibling digest changed", 1, join(o=flip_hex(opening, first_sibling)), ADDRESS, std
    assert opening.count(b'"path":[[1,') == 1
    yield "opening: direction of the first step turned", 1, join(o=opening.replace(b'"path":[[1,', b'"path":[[0,')), ADDRESS, std
    swapped = opening.replace(b'"address":"' + ADDRESS.encode(), b'"address":"' + info.encode())
    assert swapped != opening
    yield "opening: another address written in, and asked for", 1, join(o=swapped), info, std
    two = aset.replace(b'"' + AXIOMS[0].encode() + b'",', b"")
    assert two != aset
    yield "set: one axiom removed, the other two allowed", 1, join(s=two), ADDRESS, allow(AXIOMS[1:])
    none = b'{"k":"set","id":0,"axioms":[]}'
    yield "set: emptied, with --no-axioms", 1, join(s=none), ADDRESS, ["--no-axioms"]
    yield "header: one digit of the after root changed", 1, join(h=flip_hex(header, json.loads(header)["after"])), ADDRESS, std
    before = json.loads(header)["before"]
    yield "header: before root replaced by Mathlib's root", 1, join(h=header.replace(before.encode(), MATHLIB_ROOT.encode())), ADDRESS, std
    yield "header: version 2", 1, join(h=header.replace(b'"version":1', b'"version":2')), ADDRESS, std

    # not a control: whitespace inside a line, which the format allows and S6 relies on
    pad = 4096 - (len(header) + 1 + len(aset) + 1 + len(opening) + 1)
    padded = opening[:1] + b" " * pad + opening[1:]
    yield "opening padded with spaces so the proof starts at byte 4,096 (not a control: S6 relies on it)", 0, join(o=padded), ADDRESS, std


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vlean", default=os.environ.get("QUODERAT_VLEAN", str(VLEAN_REPO / "target/release/vlean")))
    ap.add_argument("--claim", default=str(VLEAN_REPO / "examples/riemann-hypothesis/riemannHypothesis.vclaim"))
    ap.add_argument("--work", default=str(HOME / "spikes/s1/controls"))
    args = ap.parse_args()

    work = pathlib.Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    raw = pathlib.Path(args.claim).read_bytes()

    rows, log = [], []
    for i, (what, expect, data, address, axiom_flags) in enumerate(variants(raw)):
        path = work / f"{i:02d}.vclaim"
        path.write_bytes(data)
        argv = [args.vlean, "verify", str(path), "--address", address, *axiom_flags, "--json"]
        start = time.perf_counter()
        try:
            p = subprocess.run(argv, capture_output=True, text=True, timeout=60)
            code, out, err = p.returncode, p.stdout.strip(), p.stderr.strip()
        except subprocess.TimeoutExpired:
            code, out, err = None, "", "timeout after 60 s"
        ms = (time.perf_counter() - start) * 1000
        try:
            result = json.loads(out).get("result", "?") if out else "—"
        except json.JSONDecodeError:
            result = "not JSON"
        ok = code == expect
        log.append({"n": i, "what": what, "expect": expect, "exit": code, "stdout": out, "stderr": err,
                    "ms": round(ms, 1), "bytes": len(data), "flags": axiom_flags[:1], "ok": ok})
        reason = " ".join(err.split())
        rows.append(f"| {i} | {what} | {expect} | {code} | {result} | {reason[:150]} | {'yes' if ok else '**NO**'} |")

    (work / "controls.json").write_text(json.dumps(log, indent=1))
    print("| # | Variant | Exit expected | Exit | `result` | Reason on stderr | As expected |")
    print("|---|---|---|---|---|---|---|")
    print("\n".join(rows))
    bad = [r for r in log if not r["ok"]]
    print(f"\n{len(log)} runs, {len(bad)} not as expected; variants and full log in {work}")


if __name__ == "__main__":
    main()
