"""swarm.py: bytes by reference, checked against their record. Loopback only."""

import http.server
import threading

import pytest
import swarmfs

from quoderat import swarm
from quoderat.swarm import BeeBlobs, DirBlobs, FetchError, fetch

DATA = b"".join(i.to_bytes(4, "big") for i in range(2560))          # 10,240 bytes: three chunks, all different, and a root


def test_record_names_the_swarm_reference_of_the_bytes():
    rec = swarm.record_of(DATA)
    assert rec["ref"] == swarmfs.content_address(DATA).hex()
    assert rec["bytes"] == len(DATA) and rec["chunks"] == 4 and rec["sha256"] == swarm.sha256(DATA)
    # chunks are counted once each: a file of one repeated chunk is that chunk, its remainder and a root
    assert swarm.record_of(bytes(4096) * 2 + b"x")["chunks"] == 3


def test_dir_blobs(tmp_path):
    blobs = DirBlobs(tmp_path / "objects")
    rec = blobs.put(DATA)
    assert blobs.put(DATA) == rec and blobs.has(rec["ref"])
    assert blobs.read(rec["ref"], cap=len(DATA)) == DATA
    assert blobs.read(rec["ref"], cap=100, offset=300, length=5) == DATA[300:305]
    assert (blobs.counted.requests, blobs.counted.bytes) == (2, len(DATA) + 5)
    with pytest.raises(FetchError, match="larger"):
        blobs.read(rec["ref"], cap=len(DATA) - 1)
    with pytest.raises(FetchError, match="not in"):
        blobs.read("00" * 32, cap=10)
    for bad in ("../../etc/passwd", "AB" * 32, "ab" * 31, None):
        with pytest.raises(FetchError, match="not a Swarm reference"):
            blobs.read(bad, cap=10)


def test_fetch_checks_length_and_sha256(tmp_path):
    blobs = DirBlobs(tmp_path / "objects")
    rec = blobs.put(DATA)
    assert fetch(blobs, rec, "the thing") == (DATA, blobs.where)
    with pytest.raises(FetchError, match="larger"):                      # capped at the recorded length
        fetch(blobs, dict(rec, bytes=len(DATA) - 1), "the thing")
    with pytest.raises(FetchError, match="its record says"):
        fetch(blobs, dict(rec, bytes=len(DATA) + 1), "the thing")
    with pytest.raises(FetchError, match="SHA-256"):
        fetch(blobs, dict(rec, sha256="00" * 32), "the thing")
    with pytest.raises(FetchError, match="ceiling"):
        fetch(blobs, rec, "the thing", ceiling=1000)
    for bad in ({}, None, dict(rec, bytes="10"), dict(rec, bytes=-1), dict(rec, ref="x"), dict(rec, sha256=None), dict(rec, bytes=True)):
        with pytest.raises(FetchError, match="does not give"):
            fetch(blobs, bad, "the thing")


def test_the_cache_is_checked_like_any_other_source(tmp_path):
    blobs, cache = DirBlobs(tmp_path / "objects"), tmp_path / "cache"
    rec = blobs.put(DATA)
    assert fetch(blobs, rec, "x", cache)[1] == blobs.where
    assert fetch(blobs, rec, "x", cache) == (DATA, "the local cache")
    # a damaged cache file is not used, and is replaced
    (cache / rec["sha256"]).write_bytes(DATA[:-1] + b"!")
    assert fetch(blobs, rec, "x", cache) == (DATA, blobs.where)
    assert (cache / rec["sha256"]).read_bytes() == DATA
    # with the store gone, the cache still serves what matches the record, and nothing else
    (tmp_path / "objects" / rec["ref"]).unlink()
    assert fetch(blobs, rec, "x", cache)[0] == DATA
    with pytest.raises(FetchError):
        fetch(blobs, dict(rec, sha256="00" * 32), "x", cache)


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


def test_bee_blobs_whole_and_by_range(node):
    rec = swarm.record_of(DATA)
    n = node(lambda path: DATA if path == f"/bytes/{rec['ref']}" else None)
    blobs = BeeBlobs(n.url + "/")
    assert fetch(blobs, rec, "x") == (DATA, n.url)
    assert "Range" not in n.seen[-1][1]
    assert blobs.read(rec["ref"], cap=100, offset=4096, length=19) == DATA[4096:4115]
    headers = n.seen[-1][1]
    assert headers["Range"] == "bytes=4096-4114" and headers["Swarm-Lookahead-Buffer-Size"] == "0"
    with pytest.raises(FetchError, match="fetch failed"):
        blobs.read("00" * 32, cap=10)
    with pytest.raises(FetchError, match="not a Swarm reference"):
        blobs.read("../chunks/" + "00" * 27, cap=10)
    assert len(n.seen) == 3                     # the bad reference never reached the node


@pytest.mark.parametrize("how, said", [("flip", "SHA-256"), ("grow", "larger"), ("shrink", "its record says")])
def test_a_node_that_lies_is_not_believed(node, how, said):
    """THREATS T3: one byte changed, one byte more, one byte fewer."""
    lies = {"flip": DATA[:5000] + bytes([DATA[5000] ^ 1]) + DATA[5001:], "grow": DATA + b"\n", "shrink": DATA[:-1]}[how]
    n = node(lambda path: lies)
    with pytest.raises(FetchError, match=said):
        fetch(BeeBlobs(n.url), swarm.record_of(DATA), "the claim")


def test_a_node_that_is_not_there():
    with pytest.raises(FetchError, match="fetch failed"):
        BeeBlobs("http://127.0.0.1:9", timeout=2).read("00" * 32, cap=10)


def test_upload_names_level_0_and_checks_the_reference(monkeypatch):
    """D7 and THREATS T12, without a node: the call names redundancy 0, and another reference back is an error."""
    import fsspec
    calls = []

    class Fs:
        def __init__(self, answer):
            self.answer = answer

        def put_blob(self, data):
            return self.answer(data)

    def filesystem(protocol, **options):
        calls.append((protocol, options))
        return Fs(answers.pop(0))

    monkeypatch.setattr(fsspec, "filesystem", filesystem)
    answers = [lambda data: swarmfs.content_address(data), lambda data: "00" * 32]
    assert swarm.upload(DATA, "http://node", "auto") == swarmfs.content_address(DATA).hex()
    assert calls == [("bzz", {"api_url": "http://node", "stamp": "auto", "redundancy": 0})]
    with pytest.raises(RuntimeError, match="not"):
        swarm.upload(DATA, "http://node")
