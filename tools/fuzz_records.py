"""Put odd values into every field of an index's records, and see that no command takes one for a verdict.

An index is anybody's, so a record in it can hold anything (THREATS T19). This builds an index in a
temporary directory, with a stand-in for the verifier, and then writes each of twenty odd values into each
field of the publication record and of the keys record in turn. After every change it runs eight commands.
A run counts as a failure if a command ends with a traceback, reaches the catch at the top of the command
("failed and has no answer"), or ends with a status it has no reason for: the stand-in rejects the one
stored claim and accepts the probe, so `rejected` with status 1 is right for that claim and for nothing else.

    .venv/bin/python tools/fuzz_records.py        about 11,000 runs, four minutes; no network, no vlean

It needs the test helpers in tests/conftest.py, and so pytest. A review ran the first version of it on
2026-12-31 and found 16 places that ended in a traceback (docs/results/phase1-2026-12-31.md §10).
"""

import collections
import contextlib
import copy
import io
import os
import pathlib
import sys
import tempfile
import time
import traceback
import urllib.error

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tests"))
from conftest import A1, A2, A3, COMMIT, ROOT, FakeVlean, accepted, claim_bytes, publication_bytes  # noqa: E402

from quoderat import cli, pull, swarm  # noqa: E402
from quoderat import index as ix  # noqa: E402
from quoderat.index import open_index  # noqa: E402
from quoderat.vlean import EMPTY_ROOT  # noqa: E402

ODD = [None, True, False, 0, -1, 7, 1.5, 10**30, "", "x", "ab" * 32, [], [1], ["x"], [None], {}, {"a": 1}, [[]], [{}], "\ud800"]
ABSENT = "44" * 32
NAME = "Nat.add_comm"
PUBLICATION = publication_bytes([("Foo", A2), (NAME, A1)])


def no_network(*args, **kwargs):
    raise urllib.error.URLError("the fuzz does not use the network")


def fields(record, path=()):
    """Every place in a record where a value sits: each key, and the first item of each list."""
    yield path
    items = record.items() if isinstance(record, dict) else enumerate(record[:1]) if isinstance(record, list) else ()
    for key, value in items:
        yield from fields(value, path + (key,))


def changed(record, path, value):
    record = copy.deepcopy(record)
    at = record
    for key in path[:-1]:
        at = at[key]
    at[path[-1]] = value
    return record


def run(argv) -> tuple:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(argv)
        except SystemExit as e:
            code = f"SystemExit({e.code})"
        except BaseException:
            return None, traceback.format_exc()
    return code, out.getvalue() + err.getvalue()


def main() -> int:
    pull._get = no_network
    started, runs, codes, failures = time.time(), 0, collections.Counter(), collections.OrderedDict()
    with tempfile.TemporaryDirectory(prefix="quoderat-fuzz-") as scratch:
        scratch = pathlib.Path(scratch)
        fake = FakeVlean(scratch / "bin")
        keys = fake.checkout()
        fake.on("verify", {"any_axioms": False}, exit=1, stdout={"result": "rejected"}, stderr="error: bad path")
        fake.on("verify", {"any_axioms": True}, stdout=accepted(A3))
        fake.on("open", exit=1, stderr="error: no such leaf")
        writer = open_index(str(scratch / "idx"), writable=True)
        writer.put_keys(keys, COMMIT, "4.36.0")
        writer.put_publication(ROOT, {
            "before": EMPTY_ROOT, "base": None, "keys": keys, "wire": 1, "hash": 6, "decls": 3, "origin": {"lean": "4.36.0"},
            "plain": {"bytes": len(PUBLICATION), "sha256": swarm.sha256(PUBLICATION)}, "added": "2026-12-31",
            "sources": [{"url": "https://example.invalid/Lib.gz", "bytes": 10, "sha256": "0" * 64, "encoding": "gzip", "member": "Lib"}]})
        recs = writer.add_claims(ROOT, {A1: (claim_bytes(A1), NAME), A3: (claim_bytes(A3), None)})
        writer.set_probe(keys, A3, recs[A3])
        writer.commit("built")
        originals = {ix.PUB + ROOT: writer.records.get(ix.PUB + ROOT), ix.KEYS + keys: writer.records.get(ix.KEYS + keys)}
        common = ["--index", str(scratch / "idx"), "--vlean", str(fake.binary), "--timeout", "20"]
        commands = [   # label, arguments, the statuses it may end with
            ("check, stored claim", ["check", f"address={A1}", "--standard-axioms"], {1, 2}),
            ("check, absent address", ["check", f"address={ABSENT}", "--standard-axioms"], {2}),
            ("check, absent name", ["check", "Absent", "--standard-axioms"], {2}),
            ("check, name in the cache", ["check", "Foo", "--standard-axioms"], {2}),
            ("claim, absent address", ["claim", f"address={ABSENT}", "-o", str(scratch / "out.vclaim")], {2}),
            ("pull", ["pull", ROOT], {2}),
            ("index show", ["index", "show"], {0, 2}),
            ("index names", ["index", "names"], {0, 2}),
        ]
        for key, original in originals.items():
            for path in fields(original):
                if not path:
                    continue
                for value in ODD:
                    for k, record in originals.items():
                        writer.records.put(k, record)
                    try:
                        writer.records.put(key, changed(original, path, value))
                        writer.commit("changed")
                    except Exception:      # a value the store will not write is one no reader will meet
                        continue
                    for cached in (False, True):
                        home = scratch / "home"
                        if home.exists():
                            for file in sorted(home.rglob("*"), reverse=True):
                                file.unlink() if file.is_file() else file.rmdir()
                        os.environ["QUODERAT_HOME"] = str(home)
                        if cached:
                            target = pull.cached_path(ROOT)
                            target.parent.mkdir(parents=True, exist_ok=True)
                            target.write_bytes(PUBLICATION)
                        for label, argv, allowed in commands:
                            if cached and label in ("pull", "index names"):
                                continue
                            runs += 1
                            code, text = run(argv + common)
                            codes[label, code] += 1
                            wrong = ("a traceback" if code is None else "the catch at the top" if "failed and has no answer" in text
                                     else f"status {code}" if code not in allowed
                                     else "status 1 without `rejected`" if code == 1 and not text.startswith("rejected") else None)
                            if wrong:
                                where = f"{key.split('/')[1]}.{'.'.join(map(str, path))} = {value!r}"
                                failures.setdefault((label, wrong), []).append((where, text.strip().splitlines()[-1][:160] if text.strip() else ""))
    print(f"{runs:,} runs in {time.time() - started:.0f} s")
    for label, _, _ in commands:
        print(f"  {label:26}", ", ".join(f"status {code}: {n:,}" for (name, code), n in sorted(codes.items(), key=str) if name == label))
    if not failures:
        print("no traceback, no fault, and no status without its reason")
        return 0
    for (label, wrong), hits in failures.items():
        print(f"FAILED  {label}: {wrong}, {len(hits)} times, first with {hits[0][0]}: {hits[0][1]}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
