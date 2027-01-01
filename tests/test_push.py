"""The writer's push and the reader's follow, end to end, against a stand-in node on the loopback.

mirror.push sends the files through swarmfs and the head through recordstore, and signs the feed's update.
The reader then finds the head by owner and topic, as PROTOCOL §2 says, checking the signature. Both sides
are the real code; only the node is a stand-in, and nothing leaves the machine.
"""

import pytest

pytest.importorskip("coincurve")          # the feed's update is signed: pip install "quoderat[write]"

from conftest import A1, A2, A3, COMMIT, ROOT, accepted, claim_bytes
from quoderat import mirror
from quoderat.cli import main
from quoderat.index import open_index
from quoderat.mirror import MirrorProblem
from quoderat.vlean import EMPTY_ROOT

KEY = "01" * 32                           # a key for these tests and nothing else
TOPIC = "quoderat/test"


@pytest.fixture
def made(tmp_path, fake):
    """A directory index with one stored claim and a probe, ready to be pushed."""
    keys = fake.checkout()
    where = str(tmp_path / "idx")
    writer = open_index(where, writable=True)
    writer.put_keys(keys, COMMIT)
    writer.put_publication(ROOT, {"before": EMPTY_ROOT, "base": None, "keys": keys, "wire": 1, "hash": 6, "decls": 3, "sources": [],
                                  "origin": {"lean": "4.36.0"}})
    recs = writer.add_claims(ROOT, {A1: (claim_bytes(A1), "Nat.add_comm"), A3: (claim_bytes(A3), None)})
    writer.set_probe(keys, A3, recs[A3])
    writer.commit("first")
    fake.on("verify", {"address": A1, "any_axioms": False}, stdout=accepted(A1))
    fake.on("verify", {"address": A2, "any_axioms": False}, stdout=accepted(A2))
    fake.on("verify", {"address": A3, "any_axioms": True}, stdout=accepted(A3))
    return where, ["--vlean", str(fake.binary)]


def follow(owner, node):
    return ["--index", f"{owner}:{TOPIC}", "--bee", node.url]


def test_what_is_pushed_can_be_followed(made, bee, capsys):
    where, vlean = made
    node = bee()
    index = open_index(where)
    plan = mirror.plan_push(index)
    said = []
    owner = mirror.push(index, plan, node.url, KEY, TOPIC, say=said.append)
    assert node.unknown == [] and KEY not in " ".join(said)

    # every file once, as a bare blob at level 0, under the reference computed from its bytes (D7)
    files = [p for p in node.posts if p["ref"] in plan.objects]
    assert sorted(p["ref"] for p in files) == sorted(plan.objects)
    assert {p["level"] for p in files} == {"0"} and {p["path"] for p in files} == {"/bytes"}
    assert all(p["bytes"] == plan.objects[p["ref"]][1] for p in files)
    # the head as recordstore sends it: level 1 while a blob fits one chunk
    head = [p for p in node.posts if p["path"] == "/bytes" and p["ref"] not in plan.objects]
    assert sorted(p["ref"] for p in head) == sorted(ref for ref, _ in plan.head)
    assert all(p["level"] == ("1" if p["bytes"] <= 4096 else "0") for p in head)
    # one signed update of the feed, after everything else, and one batch throughout
    assert [p["path"].startswith("/soc/") for p in node.posts] == [False] * (len(node.posts) - 1) + [True]
    assert {p["batch"] for p in node.posts} == {node.BATCH}

    # a reader who knows the owner and the topic and nothing else
    reader = open_index(f"{owner}:{TOPIC}", url=node.url)
    assert reader.root == plan.root == index.root
    assert main(["check", f"address={A1}", "--standard-axioms", *follow(owner, node), *vlean]) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"accepted     {A1}\n") and f"fetched from {node.url}" in out
    assert main(["index", "names", *follow(owner, node)]) == 0
    assert capsys.readouterr().out == f"{A1} Nat.add_comm\n"
    assert not any(path.startswith("/feeds/") or path.startswith("/chunks/") for path in node.seen[-8:])   # the root was kept


def test_a_second_push_moves_the_feed_and_a_reader_notices(made, bee, capsys):
    where, vlean = made
    node = bee()
    index = open_index(where)
    owner = mirror.push(index, mirror.plan_push(index), node.url, KEY, TOPIC, say=lambda line: None)
    assert main(["check", f"address={A2}", "--standard-axioms", *follow(owner, node), *vlean]) == 2    # not stored yet; this reader keeps the root
    assert "no result" in capsys.readouterr().out

    writer = open_index(where, writable=True)
    writer.add_claims(ROOT, {A2: (claim_bytes(A2), "Real.π_pos")})
    writer.commit("second")
    index = open_index(where)
    plan = mirror.plan_push(index)
    assert mirror.push(index, plan, node.url, KEY, TOPIC, say=lambda line: None) == owner
    assert sum(p["path"].startswith("/soc/") for p in node.posts) == 2

    # the reader still holds the first root. The address is not under it, so it asks the feed, once, and finds the second
    assert main(["check", f"address={A2}", "--standard-axioms", *follow(owner, node), *vlean]) == 0
    assert capsys.readouterr().out.startswith(f"accepted     {A2}\n")
    assert open_index(f"{owner}:{TOPIC}", url=node.url).root == plan.root
    assert main(["index", "names", *follow(owner, node)]) == 0
    assert capsys.readouterr().out == f"{A1} Nat.add_comm\n{A2} Real.π_pos\n"


def test_a_node_that_names_another_reference_stops_the_push(made, bee):
    where, _ = made
    index = open_index(where)
    plan = mirror.plan_push(index)
    victim = sorted(plan.objects)[1]
    node = bee(lie=lambda ref: "00" * 32 if ref == victim else ref)
    with pytest.raises(MirrorProblem, match="the feed was not moved") as stopped:
        mirror.push(index, plan, node.url, KEY, TOPIC, say=lambda line: None)
    assert "of 4 files" in str(stopped.value) and KEY not in str(stopped.value)
    assert not any(p["path"].startswith("/soc/") for p in node.posts)
    assert not any(p["ref"] in {ref for ref, _ in plan.head} for p in node.posts)


def test_nothing_is_sent_before_the_key_and_the_batch_are_known(made, bee):
    where, _ = made
    index = open_index(where)
    plan = mirror.plan_push(index)
    node = bee()
    for key in ("", "not a key", KEY[:-2], KEY + "00"):
        with pytest.raises(MirrorProblem, match="key") as refused:
            mirror.push(index, plan, node.url, key, TOPIC)
        assert key == "" or key not in str(refused.value)
    with pytest.raises(MirrorProblem, match="the feed was not moved"):
        mirror.push(index, plan, node.url, KEY, TOPIC, batch="6b" * 32)       # a batch the node does not have
    with pytest.raises(MirrorProblem, match="the feed was not moved"):
        mirror.push(index, plan, "http://127.0.0.1:9", KEY, TOPIC)            # no node there
    assert [p for p in node.posts if p["ref"] in plan.objects] == [] and node.socs == {}


def test_the_command_uploads_only_when_told_to(made, bee, capsys, monkeypatch):
    where, vlean = made
    node = bee()
    push = ["mirror", "push", "--index", where, "--bee", node.url, "--topic", TOPIC]
    assert main(push) == 0
    out = capsys.readouterr().out
    assert "nothing uploaded" in out and node.posts == []
    assert main([*push, "--batch-check"]) == 0
    assert "its fullest bucket would hold 1 of 16" in capsys.readouterr().out and node.posts == []

    assert main([*push, "--upload"]) == 2                                      # no key in the environment
    assert "QUODERAT_SIGNER" in capsys.readouterr().err and node.posts == []

    monkeypatch.setenv("QUODERAT_SIGNER", KEY)
    assert main([*push, "--upload"]) == 0
    out = capsys.readouterr().out
    assert KEY not in out and "nothing uploaded" not in out
    line = [l for l in out.splitlines() if l.startswith("readers follow it with QUODERAT_INDEX=")][0]
    spec = line.split("=", 1)[1]
    assert spec.endswith(f":{TOPIC}") and len(spec.split(":")[0]) == 40
    assert main(["check", f"address={A1}", "--standard-axioms", "--index", spec, "--bee", node.url, *vlean]) == 0
    assert capsys.readouterr().out.startswith(f"accepted     {A1}\n")


def test_a_node_cannot_move_the_feed(made, bee, capsys):
    """Only the key's owner moves the feed. A node that serves an update the owner did not sign is not believed."""
    from quoderat.index import IndexProblem
    where, vlean = made
    node = bee()
    index = open_index(where)
    plan = mirror.plan_push(index)
    owner = mirror.push(index, plan, node.url, KEY, TOPIC, say=lambda line: None)
    (address, chunk), = node.socs.items()
    other = sorted(plan.objects)[0]                                  # some other reference the node holds

    node.socs[address] = chunk[:-32] + bytes.fromhex(other)          # the update points elsewhere; the signature is the old one
    with pytest.raises(IndexProblem):
        open_index(f"{owner}:{TOPIC}", url=node.url, refresh=True)
    assert main(["index", "root", "--refresh", *follow(owner, node)]) == 2
    out, err = capsys.readouterr()
    assert out == "" and err.startswith("quoderat: ")

    node.socs[address] = chunk[:32] + bytes(65) + chunk[97:]         # no signature at all
    with pytest.raises(IndexProblem):
        open_index(f"{owner}:{TOPIC}", url=node.url, refresh=True)

    node.socs[address] = chunk                                       # as the owner signed it
    assert open_index(f"{owner}:{TOPIC}", url=node.url, refresh=True).root == plan.root


# ---------------------------------------------------------------- what a second review found (results §10)

def test_the_batch_is_the_one_the_environment_names_and_its_id_is_not_printed(made, bee, capsys, monkeypatch):
    where, _ = made
    node = bee()
    push = ["mirror", "push", "--index", where, "--bee", node.url, "--topic", TOPIC]
    other = "6b" * 32
    monkeypatch.setenv("QUODERAT_SIGNER", KEY)
    monkeypatch.setenv("QUODERAT_BATCH", other)
    for more in ([], ["-v"]):
        assert main([*push, "--upload", *more]) == 2        # the node has no such batch, and nothing goes up under another
        out, err = capsys.readouterr()
        assert node.posts == [] and other not in out + err and "<the batch>" in err
    monkeypatch.setenv("QUODERAT_BATCH", node.BATCH)
    assert main([*push, "--upload"]) == 0
    out, err = capsys.readouterr()
    assert node.BATCH not in out + err and {p["batch"] for p in node.posts} == {node.BATCH}
    monkeypatch.setenv("QUODERAT_BATCH", other)             # --batch is the more particular word
    assert main([*push, "--upload", "--batch", node.BATCH]) == 0
    capsys.readouterr()


def test_a_message_that_carries_the_batch_or_the_key_is_shown_without_them(made, bee, monkeypatch):
    where, _ = made
    index = open_index(where)
    plan = mirror.plan_push(index)
    node = bee()

    def refuse(data, url, batch):
        raise RuntimeError(f"the node did not accept postage batch {batch}. Check it with GET /stamps/{batch}; signed with {KEY}")
    monkeypatch.setattr(mirror.swarm, "upload", refuse)
    with pytest.raises(MirrorProblem, match="the feed was not moved") as stopped:
        mirror.push(index, plan, node.url, KEY, TOPIC, say=lambda line: None)
    text = str(stopped.value)
    assert node.BATCH not in text and KEY not in text and "<the batch>" in text and "<the key>" in text


def test_a_file_that_changed_after_the_count_is_not_sent(made, bee):
    """Postage is spent on what was counted. The first version sent the changed bytes and compared afterwards."""
    import pathlib
    where, _ = made
    index = open_index(where)
    plan = mirror.plan_push(index)
    node = bee()
    victim = [ref for ref, (what, _) in plan.objects.items() if what == "claim"][0]
    path = pathlib.Path(where) / "objects" / victim
    changed = b"x" * len(path.read_bytes())
    path.write_bytes(changed)
    with pytest.raises(MirrorProblem, match="is not the file that was counted") as stopped:
        mirror.push(index, plan, node.url, KEY, TOPIC, say=lambda line: None)
    assert "the feed was not moved" in str(stopped.value) and node.socs == {}
    assert changed not in node.blobs.values() and all(p["ref"] in plan.objects for p in node.posts)


def test_an_error_after_the_feed_was_sent_is_not_reported_as_a_feed_that_did_not_move(made, bee):
    where, _ = made
    index = open_index(where)
    plan = mirror.plan_push(index)
    node = bee()
    node.soc_fails = True                   # the node stores the update and answers 500
    with pytest.raises(MirrorProblem) as stopped:
        mirror.push(index, plan, node.url, KEY, TOPIC, say=lambda line: None)
    text = str(stopped.value)
    assert "the feed was not moved" not in text and "is not known" in text
    assert f"the feed gives {plan.root}, which is the new head" in text
    assert KEY not in text and node.BATCH not in text


def test_a_blob_of_the_head_that_changed_after_the_count_is_not_sent(made, bee):
    """Also a blob of more than one chunk, which the first fix compared by its length alone."""
    import pathlib
    from quoderat.index import PUB
    where, _ = made
    writer = open_index(where, writable=True)
    record = dict(writer.records.get(PUB + ROOT))
    record["sources"] = [{"url": "https://example.org/" + "x" * 2000 + str(i), "bytes": 1, "sha256": "ab" * 32, "encoding": "identity"}
                         for i in range(3)]
    writer.records.put(PUB + ROOT, record)
    writer.commit("a long record")
    index = open_index(where)
    plan = mirror.plan_push(index)
    ref, size = max(plan.head, key=lambda blob: blob[1])
    assert size > 4096
    file, = [f for f in (pathlib.Path(where) / "catalogue").rglob("*") if f.is_file() and f.stat().st_size == size]
    changed = b"y" * size
    file.write_bytes(changed)
    node = bee()
    with pytest.raises(MirrorProblem, match="is not the one that was counted") as stopped:
        mirror.push(index, plan, node.url, KEY, TOPIC, say=lambda line: None)
    assert "the feed was not moved" in str(stopped.value) and node.socs == {} and changed not in node.blobs.values()


def test_a_batch_named_with_white_space_is_still_not_printed(made, bee, capsys, monkeypatch):
    where, _ = made
    node = bee()
    push = ["mirror", "push", "--index", where, "--bee", node.url, "--topic", TOPIC, "--upload"]
    monkeypatch.setenv("QUODERAT_SIGNER", KEY)
    monkeypatch.setenv("QUODERAT_BATCH", node.BATCH + "\r")              # as a file with DOS line ends leaves it
    assert main(push) == 0
    out, err = capsys.readouterr()
    assert node.BATCH not in out + err
    for bad in ("6b" * 31, "not a batch", node.BATCH + "0", "0xauto"):
        posts = len(node.posts)
        assert main([*push, "--batch", bad]) == 2                        # refused before the node is asked, and not shown
        out, err = capsys.readouterr()
        assert bad not in out + err and "64 hexadecimal digits" in err and len(node.posts) == posts
    text = mirror.hidden(f"'{node.BATCH}\\r' is not a postage batch id; nor {node.BATCH.upper()}", {node.BATCH + "\r": "<the batch>"})
    assert node.BATCH not in text and node.BATCH.upper() not in text
