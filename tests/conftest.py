"""Shared pieces for the tests. No network beyond the loopback, and no `vlean` binary.

The claim and publication files here are written by hand in the documented line
format (docs/VLEAN.md §4) with made-up digests. None of them is a VLean artefact
(D4), and none would pass the real verifier: the tests put a stand-in in its place.
"""

import http.server
import ipaddress
import json
import os
import pathlib
import socket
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
        if rule.get("spawn"):                               # a process of its own, as a build is, which notes its number and stays
            import subprocess
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(" + str(int(rule["spawn"])) + ")"])
            (here / "child.pid").write_text(str(child.pid))
        time.sleep(rule.get("sleep", 0))
        if "write" in rule:
            pathlib.Path(after("-o")).write_bytes(pathlib.Path(rule["write"]).read_bytes())
        out = rule.get("stdout")
        if out is not None:
            sys.stdout.write(out if isinstance(out, str) else json.dumps(out))
        if "raw" in rule:                                   # bytes that need not be text, as hexadecimal digits
            sys.stdout.flush()
            sys.stdout.buffer.write(bytes.fromhex(rule["raw"]))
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
def loopback_only(monkeypatch, request):
    """The first line of this file, kept: a test that asks for any other host fails, whatever caught the error on the way."""
    if request.node.path.name == "test_integration.py":      # those read the one public claim from a node or a gateway
        yield None
        return
    beyond = []
    lookup, connect = socket.getaddrinfo, socket.socket.connect

    def local(host) -> bool:
        host = host.decode() if isinstance(host, bytes) else host
        if host in ("localhost", "", None):
            return True
        try:
            return ipaddress.ip_address(host).is_loopback
        except ValueError:
            return False

    def guarded_lookup(host, *args, **kwargs):
        if not local(host):
            beyond.append(host)
            raise socket.gaierror(socket.EAI_NONAME, "the tests do not leave the loopback")
        return lookup(host, *args, **kwargs)

    def guarded_connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6) and not local(address[0]):
            beyond.append(address[0])
            raise OSError("the tests do not leave the loopback")
        return connect(self, address)

    monkeypatch.setattr(socket, "getaddrinfo", guarded_lookup)
    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    yield beyond
    assert not beyond, f"a test asked for a host beyond the loopback: {beyond}"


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


class Bee:
    """A stand-in for a Bee node that also takes uploads, on the loopback. Nothing leaves the machine.

    It answers the calls swarmfs and recordstore make when they write an index and follow it: /health, /stamps,
    /bytes, /chunks, /soc and /feeds. A blob is kept under the reference swarmfs computes from its bytes and a
    single-owner chunk under keccak256(identifier + owner), as on Swarm. It does not check signatures: the reader
    does (PROTOCOL §2). `posts` lists every upload with the redundancy level and the batch it named.
    """

    BATCH = "5a" * 32

    def __init__(self, lie=None):
        import swarmfs
        from swarmfs.bmt import keccak256
        self.blobs, self.socs, self.posts, self.seen, self.unknown = {}, {}, [], [], []
        self.soc_fails = False         # store the feed's update and then answer with an error, as a node can
        self.lie = lie or (lambda ref: ref)
        stamp = {"batchID": self.BATCH, "utilization": 0, "usable": True, "label": "stand-in", "depth": 20, "amount": "1000000000",
                 "bucketDepth": 16, "blockNumber": 1, "immutableFlag": True, "exists": True, "batchTTL": 30 * 86400}
        buckets = json.dumps({"depth": 20, "bucketDepth": 16, "bucketUpperBound": 16,
                              "buckets": [{"bucketID": i, "collisions": 0} for i in range(1 << 16)]}).encode()
        lock = threading.Lock()
        node = self

        def soc_address(owner: str, topic: str, index: int) -> str:
            identifier = keccak256(bytes.fromhex(topic) + index.to_bytes(8, "big"))
            return keccak256(identifier + bytes.fromhex(owner)).hex()

        class Handler(http.server.BaseHTTPRequestHandler):
            def answer(self, code, body=b"", headers=(), kind="application/octet-stream"):
                if not isinstance(body, bytes):
                    body, kind = json.dumps(body).encode(), "application/json"
                self.send_response(code)
                self.send_header("Content-Type", kind)
                for name, value in headers:
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def body(self) -> bytes:
                if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
                    data = b""
                    while True:
                        size = int(self.rfile.readline().split(b";")[0], 16)
                        data += self.rfile.read(size)
                        self.rfile.readline()
                        if not size:
                            return data
                return self.rfile.read(int(self.headers.get("Content-Length", 0)))

            def do_GET(self):      # noqa: N802
                path, _, query = self.path.partition("?")
                parts = path.strip("/").split("/")
                with lock:
                    node.seen.append(self.path)
                    if path == "/health":
                        return self.answer(200, {"status": "ok", "version": "0.0.0-standin", "apiVersion": "9.3.0"})
                    if path == "/stamps":
                        return self.answer(200, {"stamps": [stamp]})
                    if parts[0] == "stamps" and parts[1:2] == [node.BATCH]:
                        return self.answer(200, buckets, kind="application/json") if parts[2:] == ["buckets"] else self.answer(200, stamp)
                    if parts[0] == "bytes" and parts[1] in node.blobs:
                        data = node.blobs[parts[1]]
                        rng = self.headers.get("Range")
                        if rng:
                            first, last = rng.split("=")[1].split("-")
                            data = data[int(first):int(last) + 1 if last else None]
                        return self.answer(206 if rng else 200, data)
                    if parts[0] == "chunks" and parts[1] in node.socs:
                        return self.answer(200, node.socs[parts[1]])
                    if parts[0] == "chunks" and len(node.blobs.get(parts[1], b"x" * 4097)) <= 4096:
                        return self.answer(200, len(node.blobs[parts[1]]).to_bytes(8, "little") + node.blobs[parts[1]])
                    if parts[0] == "feeds" and len(parts) == 3:
                        last = -1
                        while soc_address(parts[1], parts[2], last + 1) in node.socs:
                            last += 1
                        if last < 0:
                            return self.answer(404, {"code": 404, "message": "lookup failed"})
                        ref = node.socs[soc_address(parts[1], parts[2], last)][32 + 65 + 8 + 8:].hex()
                        return self.answer(200, node.blobs.get(ref, b""), [("Swarm-Feed-Index", f"{last:016x}"),
                                                                           ("Swarm-Feed-Index-Next", f"{last + 1:016x}")])
                    return self.answer(404, {"code": 404, "message": "Not Found"})

            do_HEAD = do_GET       # noqa: N815

            def do_POST(self):     # noqa: N802
                path, _, query = self.path.partition("?")
                parts = path.strip("/").split("/")
                data = self.body()
                batch = self.headers.get("swarm-postage-batch-id")
                with lock:
                    if batch != node.BATCH:
                        node.unknown.append((self.path, batch))
                        return self.answer(404, {"code": 404, "message": "batch with id not found"})
                    post = {"path": path, "bytes": len(data), "batch": batch, "level": self.headers.get("swarm-redundancy-level")}
                    if path == "/bytes":
                        ref = swarmfs.content_address(data).hex()
                        node.blobs[ref] = data
                        node.posts.append(dict(post, ref=ref))
                        return self.answer(201, {"reference": node.lie(ref)})
                    if parts[0] == "soc" and len(parts) == 3:
                        owner, identifier = parts[1], parts[2]
                        signature = query.split("sig=")[1].split("&")[0]
                        ref = keccak256(bytes.fromhex(identifier) + bytes.fromhex(owner)).hex()
                        node.socs[ref] = bytes.fromhex(identifier) + bytes.fromhex(signature) + data
                        node.posts.append(dict(post, ref=ref))
                        if node.soc_fails:
                            return self.answer(500, {"code": 500, "message": "internal server error"})
                        return self.answer(201, {"reference": ref})
                    node.unknown.append((self.path, batch))
                    return self.answer(404, {"code": 404, "message": "Not Found"})

            def log_message(self, *a):
                pass

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

        self.server = Server(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def bee():
    nodes = []

    def make(**how):
        nodes.append(Bee(**how))
        return nodes[-1]

    yield make
    for n in nodes:
        n.close()


@pytest.fixture
def node():
    nodes = []

    def make(body):
        nodes.append(Node(body))
        return nodes[-1]

    yield make
    for n in nodes:
        n.close()
