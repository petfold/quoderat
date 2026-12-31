"""The reader's whole path over HTTP: an index followed by owner and topic, read from a stand-in node on the loopback.

The node serves `GET /bytes/<reference>` out of a directory index, as a Bee node or a gateway would serve the
same bytes from Swarm. The feed itself is not emulated: the reader is given the root it "last resolved", which
is what it keeps between runs (index.KEPT_FOR). Everything after that is the real code: the head through
recordstore, the tables and claims through swarm.BeeBlobs, the checks, the cache.
"""

import json
import time

import pytest

from conftest import A1, A2, A3, COMMIT, ROOT, accepted, claim_bytes
from quoderat import index as ix
from quoderat import swarm
from quoderat.cli import main
from quoderat.index import open_index
from quoderat.vlean import EMPTY_ROOT

OWNER, TOPIC = "ab" * 20, "quoderat/index"
NAME = "Nat.add_comm"
CLAIM, PROBE = claim_bytes(A1), claim_bytes(A3)


@pytest.fixture
def mirror(tmp_path, fake, node):
    """A directory index, a node that serves it, and a reader that already knows its root."""
    keys = fake.checkout()
    writer = open_index(str(tmp_path / "idx"), writable=True)
    writer.put_keys(keys, COMMIT)
    writer.put_publication(ROOT, {"before": EMPTY_ROOT, "base": None, "keys": keys, "wire": 1, "hash": 6, "decls": 2, "sources": [],
                                  "origin": {"lean": "4.36.0"}})
    recs = writer.add_claims(ROOT, {A1: (CLAIM, NAME), A3: (PROBE, None)})
    writer.set_probe(keys, A3, recs[A3])
    root = writer.commit("test")
    lies = {}

    def body(path):
        ref = path.rsplit("/", 1)[-1]
        if not path.startswith("/bytes/"):
            return None
        for file in (tmp_path / "idx" / "objects" / ref, tmp_path / "idx" / "catalogue" / ref[:2] / ref[2:]):
            if file.is_file():
                data = file.read_bytes()
                return lies[ref](data) if ref in lies else data
        return None

    n = node(body)
    kept = ix._kept_file(OWNER, TOPIC)
    kept.parent.mkdir(parents=True)
    kept.write_text(json.dumps({"owner": OWNER, "topic": TOPIC, "root": root, "at": time.time()}))
    fake.on("verify", {"address": A1, "any_axioms": False}, stdout=accepted(A1))
    fake.on("verify", {"address": A3, "any_axioms": True}, stdout=accepted(A3))
    common = ["--index", f"{OWNER}:{TOPIC}", "--bee", n.url, "--vlean", str(fake.binary)]
    return common, n, recs, lies


def test_a_check_over_http(mirror, capsys):
    common, n, recs, _ = mirror
    assert main(["check", NAME, "--standard-axioms", "--json"] + common) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["result"] == "accepted" and report["address"] == A1 and report["claim"]["ref"] == recs[A1]["ref"]
    assert report["claim"]["how"] == f"stored claim, fetched from {n.url}"
    asked = [path for path, _ in n.seen]
    assert all(path.startswith("/bytes/") for path in asked) and f"/bytes/{recs[A1]['ref']}" in asked
    assert report["fetched"]["requests"] == len(asked)                       # every request is counted, the head's too
    assert report["fetched"]["bytes"] >= len(CLAIM) and report["fetched"]["bytes"] < len(CLAIM) + 8000
    # the second run reads the claim and the tables from the cache, and still asks for the head
    before = len(n.seen)
    assert main(["check", NAME, "--standard-axioms", "--json"] + common) == 0
    again = json.loads(capsys.readouterr().out)
    assert again["claim"]["how"] == "stored claim, from the local cache"
    assert f"/bytes/{recs[A1]['ref']}" not in [path for path, _ in n.seen[before:]]


@pytest.mark.parametrize("lie", [
    lambda data: data[:100] + bytes([data[100] ^ 1]) + data[101:],          # one byte changed
    lambda data: data + b"\n",                                              # one byte more
    lambda data: data[:-1],                                                 # one byte fewer
    lambda data: b"",
])
def test_T3_a_node_that_serves_other_bytes_for_the_claim(mirror, capsys, lie, fake):
    common, n, recs, lies = mirror
    lies[recs[A1]["ref"]] = lie
    assert main(["check", f"address={A1}", "--standard-axioms"] + common) == 2
    out = capsys.readouterr().out
    assert out.startswith("no result    ") and "accepted" not in out and "rejected" not in out
    assert fake.calls() == []                                               # the bytes never reached the verifier


def test_T3_a_node_that_serves_another_table(mirror, capsys, fake):
    common, n, recs, lies = mirror
    index = open_index(f"{OWNER}:{TOPIC}", url=n.url)
    table = index.publication(ROOT)["tables"]["claims"]["ref"]
    other = swarm.record_of(claim_bytes(A2))
    lies[table] = lambda data: ix.claims_table([(A1, other), (A3, other)])     # as long as the true table, with other rows
    assert main(["check", f"address={A1}", "--standard-axioms"] + common) == 2
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("no result    the claims table of the publication") and lines[0].endswith("the SHA-256 of the fetched bytes does not match its record")
    assert lines[1].strip() == f"no claim for {A1} was found, and part of the index could not be read"     # not "not in the index"
    assert lines[2].strip() == "a miss is not a verdict on any statement" and fake.calls() == []
    assert not any(path.startswith("/feeds") for path, _ in n.seen)            # a failed read is no reason to ask the feed


def test_a_miss_asks_the_feed_once_and_says_so_if_it_cannot(mirror, capsys):
    common, n, recs, _ = mirror
    assert main(["check", f"address={A2}", "--standard-axioms"] + common) == 2
    lines = [line.strip() for line in capsys.readouterr().out.splitlines()]
    assert lines[0].startswith("no result    the feed could not be asked for a newer index: ")
    assert lines[1:] == [f"no claim for {A2} in the index", "a miss is not a verdict on any statement"]
    assert main(["check", "Absent", "--standard-axioms"] + common) == 2
    lines = [line.strip() for line in capsys.readouterr().out.splitlines()]
    assert lines[0].startswith("no result    the feed could not be asked") and lines[1] == "the index names no claim for a declaration called Absent"


def test_T3_a_damaged_cache_file_is_fetched_again(mirror, capsys):
    common, n, recs, _ = mirror
    assert main(["check", f"address={A1}", "--standard-axioms"] + common) == 0
    cached = swarm.home() / "objects" / recs[A1]["sha256"]
    assert cached.read_bytes() == CLAIM
    cached.write_bytes(CLAIM[:-2] + b"X\n")
    capsys.readouterr()
    assert main(["check", f"address={A1}", "--standard-axioms"] + common) == 0
    assert f"stored claim, fetched from {n.url}" in capsys.readouterr().out and cached.read_bytes() == CLAIM


def test_a_node_that_is_gone(mirror, capsys):
    common, n, recs, _ = mirror
    n.close()
    assert main(["check", f"address={A1}", "--standard-axioms"] + common) == 2
    out = capsys.readouterr().out
    assert out.startswith("no result    ") and "could not be read" in out


def test_claim_and_index_commands_over_http(mirror, capsys, tmp_path):
    common, n, recs, _ = mirror
    out_file = tmp_path / "x.vclaim.txt"
    assert main(["claim", f"address={A1}", "-o", str(out_file)] + common) == 0 and out_file.read_bytes() == CLAIM
    capsys.readouterr()
    assert main(["index", "names"] + common) == 0
    assert capsys.readouterr().out == f"{A1} {NAME}\n"
    assert main(["index", "show"] + common) == 0
    shown = capsys.readouterr().out
    assert f"index        the feed of {OWNER}, topic 'quoderat/index', through {n.url}" in shown and "claims stored: 2, with a name: 1" in shown


def test_a_feed_is_read_only(mirror):
    with pytest.raises(ix.IndexProblem, match="built in a directory"):
        open_index(f"{OWNER}:{TOPIC}", writable=True)
