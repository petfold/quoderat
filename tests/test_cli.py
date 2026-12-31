"""cli.py: the commands end to end, writer then reader, with a stand-in verifier and an index in a directory."""

import json

import pytest

from conftest import A1, A2, COMMIT, PROOF, ROOT, STANDARD, accepted, claim_bytes, opened_bytes, publication_bytes
from quoderat import swarm, wire
from quoderat.cli import main

NAME = "Nat.add_comm"


@pytest.fixture
def built(tmp_path, fake, capsys):
    """An index built through `quoderat mirror`, as an operator would."""
    fake.checkout()
    pub = tmp_path / "Lib.vlean.txt"
    pub.write_bytes(publication_bytes([(NAME, A1), ("Real.π_pos", A2)]))
    opened = tmp_path / "opened.canned"
    opened.write_bytes(opened_bytes([A1, A2]))
    fake.on("open", write=str(opened))
    fake.on("verify", {"address": A1, "any_axioms": False}, stdout=accepted(A1))
    fake.on("verify", {"address": A2, "any_axioms": False}, exit=1, stdout={"result": "rejected"}, stderr="error: bad path")
    fake.on("verify", {"address": A1, "any_axioms": True}, stdout=accepted(A1))
    idx = str(tmp_path / "idx")
    common = ["--index", idx, "--vlean", str(fake.binary)]
    assert main(["mirror", "pub", str(pub), "--commit", COMMIT, "--origin", "lean=4.36.0", "--origin", "mathlib=v4.36.0"] + common) == 0
    assert main(["mirror", "claims", str(pub), NAME, "Real.π_pos", "Absent", "--standard-axioms"] + common) == 0
    out = capsys.readouterr().out
    assert "asked for 3; stored 1 claims" in out and "not in the publication: Absent" in out
    assert f"not accepted by the verifier, so not stored: Real.π_pos {A2}: error: bad path" in out
    return common, tmp_path


def test_check_exit_codes_and_report(built, capsys):
    common, _ = built
    assert main(["check", f"address={A1}", "--standard-axioms"] + common) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"accepted     {A1}\n") and "statement    none: address given by you" in out
    assert main(["check", NAME, "--standard-axioms", "--json"] + common) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["result"] == "accepted" and report["provenance"] == "index" and report["name"] is None
    assert main(["check", f"address={A2}", "--standard-axioms"] + common) == 2
    assert capsys.readouterr().out.startswith(f"no result    no claim for {A2} in the index")


def test_check_wants_one_axiom_flag(built, capsys):
    common, _ = built
    assert main(["check", f"address={A1}"] + common) == 2
    assert "which axioms" in capsys.readouterr().err
    assert main(["check", f"address={A1}", "--standard-axioms", "--no-axioms"] + common) == 2
    assert main(["check", NAME, "--export", "e", "--module", "M", "--standard-axioms"] + common) == 2
    assert main(["check", NAME, "--project", ".", "--standard-axioms"] + common) == 2
    capsys.readouterr()


def test_a_rejection_exits_1(built, capsys, fake, tmp_path):
    common, _ = built
    path = tmp_path / "idx" / "claim-for-a2"
    # record a claim for A2 behind the writer's back, as a careless or hostile index might, and name a probe
    from quoderat.index import open_index
    writer = open_index(str(tmp_path / "idx"), writable=True)
    rec = writer.add_claims(ROOT, {A2: (claim_bytes(A2), None)})[A2]
    (keys, _), = [(k[len("vlean/keys/"):], v) for k, v in writer.records.items("vlean/keys/")]
    probe = writer.claims_for(A1)[0][0].rec
    writer.set_probe(keys, A1, probe)
    writer.commit("careless")
    assert main(["check", f"address={A2}", "--standard-axioms"] + common) == 1
    out = capsys.readouterr().out
    assert out.startswith(f"rejected     {A2}\n") and "by vlean verify: error: bad path" in out
    assert "not about the statement" in out and rec["ref"] in out and not path.exists()


def test_show_command_prints_what_was_run(built, capsys):
    common, _ = built
    assert main(["check", f"address={A1}", "--standard-axioms", "--show-command", "-v"] + common) == 0
    err = capsys.readouterr().err
    assert err.startswith("+ ") and " verify " in err and f"--address {A1}" in err and all(a in err for a in STANDARD)


def test_claim_writes_the_file_and_says_it_is_not_verified(built, capsys, tmp_path, fake):
    common, _ = built
    before = len(fake.calls())
    out_file = tmp_path / "x.vclaim.txt"
    assert main(["claim", NAME, "-o", str(out_file)] + common) == 0
    data = out_file.read_bytes()
    assert data == claim_bytes(A1) and data.index(PROOF) == wire.CHUNK
    out = capsys.readouterr().out
    assert f"claim        {A1}   written to {out_file}" in out and "not verified" in out and "the index gave this address" in out
    assert len(fake.calls()) == before                                        # the verifier was not run
    assert main(["claim", "Absent", "-o", str(tmp_path / "y")] + common) == 2
    assert not (tmp_path / "y").exists() and capsys.readouterr().out.startswith("no result    ")
    assert main(["claim", f"address={A1}", "-o", str(tmp_path / "z"), "--json"] + common) == 0
    said = json.loads(capsys.readouterr().out)
    assert said["verified"] is False and said["sha256"] == swarm.sha256(data) and said["provenance"] == "given"


def test_index_commands(built, capsys):
    common, tmp_path = built
    assert main(["index", "show"] + common) == 0
    out = capsys.readouterr().out
    assert f"publication  {ROOT}   from the empty tree   2 declarations   built from lean 4.36.0, mathlib v4.36.0" in out
    assert "claims stored: 1, with a name: 1" in out and COMMIT[:8] in out and "no probe" in out
    assert main(["index", "names"] + common) == 0
    assert capsys.readouterr().out == f"{A1} {NAME}\n"
    assert main(["index", "root"] + common) == 0
    root = capsys.readouterr().out.strip()
    assert swarm.is_hex64(root)
    assert main(["index", "show", "--json"] + common) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["root"] == root and ROOT in shown["publications"]
    assert main(["index", "prove", "meta/schema"] + common) == 0
    proof = json.loads(capsys.readouterr().out)
    assert proof["present"] is True and proof["root"] == root
    assert main(["index", "prove"] + common) == 2
    assert main(["index", "show", "--index", str(tmp_path / "nowhere")]) == 2
    assert "no index at" in capsys.readouterr().err


def test_mirror_claim_and_push_dry_run(built, capsys, tmp_path, fake):
    common, _ = built
    published = tmp_path / "published.txt"
    published.write_bytes(claim_bytes(A1, pad=False))
    assert main(["mirror", "claim", str(published), "--name", NAME, "--probe", "--standard-axioms", "--commit", COMMIT] + common) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"claim        {A1}   bzz://") and "(the probe for these keys)" in out
    assert main(["mirror", "push"] + common) == 0
    out = capsys.readouterr().out
    assert "objects      4 files (2 claims)" in out and "nothing uploaded" in out and "depth        the chunks alone fit a batch of depth 17" in out
    assert main(["mirror", "claims", str(tmp_path / "Lib.vlean.txt"), "--standard-axioms"] + common) == 2
    assert main(["mirror", "claims", str(tmp_path / "Lib.vlean.txt"), NAME] + common) == 2
    assert main(["mirror", "pub", str(tmp_path / "Lib.vlean.txt"), "--vlean", str(fake.binary)]) == 2
    capsys.readouterr()


def test_push_needs_the_signer_from_the_environment(built, capsys, monkeypatch):
    common, _ = built
    from quoderat import mirror
    monkeypatch.setattr(mirror, "bucket_fit", lambda chunks, buckets: (1, 16))
    import swarmfs

    class Client:
        def __init__(self, url):
            pass

        def stamps_list(self):
            return [{"usable": True, "batchID": "ba" * 32}]

        def stamp_buckets(self, batch):
            return {}

    monkeypatch.setattr(swarmfs, "SyncSwarmClient", Client)
    assert main(["mirror", "push", "--upload"] + common) == 2
    captured = capsys.readouterr()
    assert "QUODERAT_SIGNER" in captured.err and "ba" * 32 not in captured.out + captured.err      # the batch id is not printed


def test_axioms_command(fake, capsys):
    by_name = {name: address for address, name in __import__("quoderat.vlean", fromlist=["x"]).STANDARD_AXIOMS.items()}
    for name, address in by_name.items():
        fake.on("hash", {"name": name}, stdout={"kind": "axiom", "address": address, "info": "0" * 64})
    assert main(["axioms", "--export", "mine.ndjson", "--vlean", str(fake.binary)]) == 0
    out = capsys.readouterr().out
    assert all(f"{address} {name}   (as this tool's table has it)" in out for name, address in by_name.items())
    assert [c["argv"][1] for c in fake.calls("hash")] == ["propext", "Classical.choice", "Quot.sound"]


def test_version(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0 and capsys.readouterr().out.startswith("quoderat ")
