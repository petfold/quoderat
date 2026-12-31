"""Shared pieces for the tests. No network beyond the loopback, and no `vlean` binary.

The claim and publication files here are written by hand in the documented line
format (docs/VLEAN.md §4) with made-up digests. None of them is a VLean artefact
(D4), and none would pass the real verifier: the tests put a stand-in in its place.
"""

import http.server
import json
import os
import pathlib
import stat
import sys
import threading

import pytest

from quoderat import wire
from quoderat.vlean import EMPTY_ROOT, STANDARD_AXIOMS

ROOT = "ab" * 32
OTHER_ROOT = "cd" * 32
KEYS = "0f" * 32
OTHER_KEYS = "1e" * 32
COMMIT = "47a8e7ae" + "0" * 32
A1, A2, A3 = "11" * 32, "22" * 32, "33" * 32          # made-up addresses
STANDARD = sorted(STANDARD_AXIOMS)


def header(kind="claim", before=EMPTY_ROOT, after=ROOT) -> dict:
    return {"k": "header", "format": "hand-written", "version": 1, "hash_version": 6, "kind": kind, "before": before, "after": after}


def opening(address, set_id=0, steps=2) -> dict:
    return {"k": "opening", "address": address, "info": address[::-1], "decl": [[50, [1, 2], ["5a" * 32]], [7, [], []]],
            "set": set_id, "path": [[i % 2, f"{i:02x}" * 32] for i in range(steps)]}


PROOF = wire.dumps({"k": "proof", "codec": "hand-written", "data": "QUJD" * 2000})


def claim_bytes(address=A1, axioms=None, before=EMPTY_ROOT, after=ROOT, pad=True) -> bytes:
    axioms = STANDARD if axioms is None else axioms
    return wire.single_claim(wire.dumps(header("claim", before, after)), axioms, opening(address), PROOF, wire.CHUNK if pad else None)


def accepted(address, axioms=None, before=EMPTY_ROOT, after=ROOT, **changes) -> dict:
    """The JSON `vlean verify` prints for an unconditional acceptance, with any field changed."""
    out = {"result": "accepted", "conditional": False, "before": before, "after": after, "initial": {"basis": "empty"},
           "assumed_axioms_missing_self": [],
           "proven": [{"address": address, "info": address[::-1], "axioms": STANDARD if axioms is None else axioms, "premise": False}]}
    out.update(changes)
    return out


FAKE = r'''#!%(python)s
"""A stand-in for the vlean binary: it answers from behaviour.json beside it and logs every call."""
import hashlib, json, os, pathlib, sys, time
here = pathlib.Path(__file__).resolve().parent
argv = sys.argv[1:]
rules = json.loads((here / "behaviour.json").read_text()).get(argv[0], [])
def after(flag):
    return argv[argv.index(flag) + 1] if flag in argv else None
facts = {"address": after("--address"), "any_axioms": "--allow-any-axioms" in argv, "name": argv[1] if len(argv) > 1 else None}
def digest(path):
    try:
        return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
    except OSError:
        return None
if argv[0] == "verify":
    facts["claim_sha256"] = digest(argv[1])
if argv[0] == "comparator":
    facts["config"] = json.loads(pathlib.Path(after("--config")).read_text())
    facts["claim_sha256"] = digest(after("--claim"))
with open(here / "calls.jsonl", "a") as f:
    f.write(json.dumps({"argv": argv, "cwd": os.getcwd(), "config": facts.get("config")}) + "\n")
for rule in rules:
    if all(facts.get(k) == v for k, v in rule.get("when", {}).items()):
        time.sleep(rule.get("sleep", 0))
        if "write" in rule:
            pathlib.Path(after("-o")).write_bytes(pathlib.Path(rule["write"]).read_bytes())
        out = rule.get("stdout")
        if out is not None:
            sys.stdout.write(out if isinstance(out, str) else json.dumps(out))
        sys.stderr.write(rule.get("stderr", ""))
        sys.exit(rule.get("exit", 0))
sys.stderr.write("fake vlean: no rule for " + " ".join(argv) + "\n")
sys.exit(3)
'''


class FakeVlean:
    """A stand-in `vlean` in a directory of its own. `rules` maps a subcommand to a list of rules, first match wins."""

    def __init__(self, directory: pathlib.Path):
        self.dir = directory
        self.dir.mkdir(parents=True, exist_ok=True)
        self.binary = self.dir / "vlean"
        self.binary.write_text(FAKE % {"python": sys.executable})
        self.binary.chmod(self.binary.stat().st_mode | stat.S_IXUSR)
        self.rules = {}
        self.save()

    def save(self) -> None:
        (self.dir / "behaviour.json").write_text(json.dumps(self.rules))

    def on(self, command: str, when: dict | None = None, **rule) -> "FakeVlean":
        self.rules.setdefault(command, []).append(dict(rule, when=when or {}))
        self.save()
        return self

    def checkout(self, keys_file: bytes = b"the keys of this stand-in") -> str:
        """Make the stand-in look built inside a VLean checkout. Returns the name of its keys (D6)."""
        import hashlib
        path = self.dir / "crates/vlean-join/src/verifying_keys.bin"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(keys_file)
        return hashlib.sha256(keys_file).hexdigest()

    def calls(self, command: str | None = None) -> list:
        log = self.dir / "calls.jsonl"
        calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return [c for c in calls if command is None or c["argv"][0] == command]


@pytest.fixture
def fake(tmp_path) -> FakeVlean:
    return FakeVlean(tmp_path / "bin")


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Every test gets its own QUODERAT_HOME and no index, node or verifier from the environment."""
    monkeypatch.setenv("QUODERAT_HOME", str(tmp_path / "home"))
    for name in ("QUODERAT_INDEX", "QUODERAT_VLEAN", "QUODERAT_BEE_URL", "BEE_API_URL", "QUODERAT_SIGNER", "QUODERAT_BATCH"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path / "home"


def environ_copy() -> dict:
    return dict(os.environ)


def leaf(name, address, set_id=0) -> dict:
    return {"k": "leaf", "name": name, "address": address, "info": address[::-1], "decl": [[50, [], []], [7, [], []]], "set": set_id}


def publication_bytes(leaves, before=EMPTY_ROOT, after=ROOT, base=None) -> bytes:
    """A hand-written publication: a header, a set, the leaves joined one after another, and a proof line."""
    lines = [wire.dumps(header("publication", before, after)), wire.dumps({"k": "set", "id": 0, "axioms": STANDARD})]
    for n, (name, address) in enumerate(leaves):
        lines.append(wire.dumps(leaf(name, address)))
        if n:
            lines.append(wire.dumps({"k": "node"}))
    if base:
        lines += [wire.dumps({"k": "base", "root": base}), wire.dumps({"k": "node"})]
    return b"".join(lines) + PROOF


def opened_bytes(addresses, before=EMPTY_ROOT, after=ROOT) -> bytes:
    """What `vlean open` would write for several addresses: one claim with an opening for each."""
    return (wire.dumps(header("claim", before, after)) + wire.dumps({"k": "set", "id": 0, "axioms": STANDARD})
            + b"".join(wire.dumps(opening(a)) for a in addresses) + PROOF)


class Node:
    """A stand-in for a Bee node on the loopback. `body` maps a path to the bytes it answers with."""

    def __init__(self, body):
        self.seen = []
        node = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):      # noqa: N802
                node.seen.append((self.path, dict(self.headers)))
                data = body(self.path)
                if data is None:
                    self.send_error(404)
                    return
                rng = self.headers.get("Range")
                if rng:
                    first, last = rng.split("=")[1].split("-")
                    data = data[int(first):int(last) + 1 if last else None]
                self.send_response(206 if rng else 200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass

        self.server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def node():
    nodes = []

    def make(body):
        nodes.append(Node(body))
        return nodes[-1]

    yield make
    for n in nodes:
        n.close()
