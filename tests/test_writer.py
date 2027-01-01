"""The writer's care for its readers, as a second review tested it (docs/results/phase1-2026-12-31.md §10).

A mirror is built before anything is uploaded, and a mistake in it is paid for in postage and read by everyone
who follows the index. Each test here is a way the first version wrote something wrong and said nothing.
"""

import pathlib

import pytest

from conftest import A1, A2, COMMIT, ROOT, FakeVlean, accepted, claim_bytes, opened_bytes, publication_bytes
from quoderat import mirror
from quoderat.cli import main
from quoderat.index import IndexProblem, open_index, shaped_publication
from quoderat.mirror import MirrorProblem
from quoderat.resolve import Axioms
from quoderat.vlean import Vlean

LEAVES = [("Nat.add_comm", A1), ("Real.π_pos", A2)]


@pytest.fixture
def setup(tmp_path, fake):
    fake.checkout()
    vlean = Vlean(str(fake.binary), timeout=20, build_timeout=20)
    pub = tmp_path / "Lib.vlean.txt"
    pub.write_bytes(publication_bytes(LEAVES))
    where = str(tmp_path / "idx")
    writer = open_index(where, writable=True)
    verifier = mirror.name_verifier(vlean, commit=COMMIT)
    opened = tmp_path / "opened.canned"
    opened.write_bytes(opened_bytes([A1]))
    fake.on("open", write=str(opened), stdout={"result": "ok"})
    fake.on("verify", {"address": A1}, stdout=accepted(A1))
    return vlean, writer, verifier, pub, where


def test_a_claim_is_filed_only_under_the_keys_of_the_verifier_that_checked_it(setup, tmp_path, fake, capsys):
    """Filed under other keys, a good claim is rejected by a reader whose probe says that the keys match (D6)."""
    vlean, writer, verifier, pub, where = setup
    mirror.add_publication(writer, verifier, pub)
    writer.commit("pub")
    other = FakeVlean(tmp_path / "other")
    other.checkout(b"the keys of another verifier")
    other.on("open", write=str(tmp_path / "opened.canned"), stdout={"result": "ok"})
    other.on("verify", {"address": A1}, stdout=accepted(A1))
    theirs = ["--index", where, "--vlean", str(other.binary)]
    assert main(["mirror", "claims", str(pub), "Nat.add_comm", "--standard-axioms", *theirs]) == 2
    assert "is recorded under the verifier keys" in capsys.readouterr().err
    claim = tmp_path / "c.vclaim"
    claim.write_bytes(claim_bytes(A1))
    assert main(["mirror", "claim", str(claim), "--standard-axioms", "--commit", COMMIT, *theirs]) == 2
    assert "is recorded under the verifier keys" in capsys.readouterr().err
    assert other.calls("open") == [] and other.calls("verify") == []          # refused before the verifier was asked anything
    assert open_index(where).claims_for(A1) == ([], [])
    # with the verifier the record names, the claim is filed; and a record with claims does not change its keys
    assert main(["mirror", "claims", str(pub), "Nat.add_comm", "--standard-axioms", "--index", where, "--vlean", str(fake.binary)]) == 0
    capsys.readouterr()
    assert main(["mirror", "pub", str(pub), "--commit", COMMIT, *theirs]) == 2
    assert "checked under them" in capsys.readouterr().err
    index = open_index(where)
    assert index.publication(ROOT)["keys"] == verifier.keys and len(index.claims_for(A1)[0]) == 1


def test_a_second_writer_does_not_replace_the_rows_of_the_first(setup):
    """Two runs on one directory each read the head and wrote it: the second to finish dropped the first one's rows, and both ended with 0."""
    vlean, writer, verifier, pub, where = setup
    mirror.add_publication(writer, verifier, pub)
    writer.commit("pub")
    one, two = open_index(where, writable=True), open_index(where, writable=True)
    one.add_claims(ROOT, {A1: (claim_bytes(A1), "Nat.add_comm")})
    two.add_claims(ROOT, {A2: (claim_bytes(A2), "Real.π_pos")})
    one.commit("first")
    with pytest.raises(IndexProblem, match="written to by another run"):
        two.commit("second")
    index = open_index(where)
    assert len(index.claims_for(A1)[0]) == 1 and index.claims_for(A2) == ([], [])
    again = open_index(where, writable=True)                 # the run that was refused is run again, and both are there
    again.add_claims(ROOT, {A2: (claim_bytes(A2), "Real.π_pos")})
    again.commit("second, again")
    index = open_index(where)
    assert len(index.claims_for(A1)[0]) == 1 and len(index.claims_for(A2)[0]) == 1
    assert sorted(n for _, n, _, _ in index.named()[0]) == ["Nat.add_comm", "Real.π_pos"]


def test_the_writer_writes_nothing_its_reader_would_drop(setup, fake, capsys):
    vlean, writer, verifier, pub, where = setup
    common = ["--index", where, "--vlean", str(fake.binary)]
    for bad in (["--url", "http://example.org/Lib.vlean.txt"], ["--url", "https://example.org/Lib π.vlean.txt"],
                ["--commit", "v1.0"], ["--origin", "lean=" + "x" * 300]):
        commit = [] if "--commit" in bad else ["--commit", COMMIT]
        assert main(["mirror", "pub", str(pub), *commit, *bad, *common]) == 2, bad
        assert capsys.readouterr().err.startswith("quoderat: ")
    assert not (pathlib.Path(where) / "HEAD").exists()
    first = ["--url", "https://example.org/Lib.vlean.txt", "--origin", "lean=4.36.0"]
    assert main(["mirror", "pub", str(pub), "--commit", COMMIT.upper(), *first, *common]) == 0
    assert main(["mirror", "pub", str(pub), "--commit", COMMIT, *common]) == 0       # again, with less said: what was recorded stays
    second = ["--url", "https://mirror.example.org/Lib.vlean.txt", "--origin", "mathlib=v4.36.0"]
    assert main(["mirror", "pub", str(pub), "--commit", COMMIT, *second, *common]) == 0
    index = open_index(where)
    record = index.publication(ROOT)
    assert [s["url"] for s in record["sources"]] == ["https://example.org/Lib.vlean.txt", "https://mirror.example.org/Lib.vlean.txt"]
    assert record["origin"] == {"lean": "4.36.0", "mathlib": "v4.36.0"}
    assert index.keys_record(verifier.keys)["commits"] == [COMMIT]


def test_two_names_for_one_declaration_are_both_recorded(tmp_path, fake):
    fake.checkout()
    vlean = Vlean(str(fake.binary), timeout=20, build_timeout=20)
    pub = tmp_path / "Alias.vlean.txt"
    pub.write_bytes(publication_bytes([("Alias.one", A1), ("Alias.two", A1)]))
    writer = open_index(str(tmp_path / "idx"), writable=True)
    verifier = mirror.name_verifier(vlean, commit=COMMIT)
    mirror.add_publication(writer, verifier, pub)
    opened = tmp_path / "opened.canned"
    opened.write_bytes(opened_bytes([A1]))
    fake.on("open", write=str(opened), stdout={"result": "ok"})
    fake.on("verify", {"address": A1}, stdout=accepted(A1))
    made = mirror.add_claims(writer, vlean, verifier, pub, ["Alias.one", "Alias.two"], Axioms.standard())
    writer.commit("claims")
    assert [(n, a) for n, a, _ in made.stored] == [("Alias.one, Alias.two", A1)]
    index = open_index(str(tmp_path / "idx"))
    assert sorted(n for _, n, _, _ in index.named()[0]) == ["Alias.one", "Alias.two"] and len(index.claims_for(A1)[0]) == 1


def test_a_claim_is_filed_under_the_root_the_verifier_names(setup, tmp_path, fake):
    vlean, writer, verifier, pub, where = setup
    mirror.add_publication(writer, verifier, pub)
    path = tmp_path / "c.vclaim"
    path.write_bytes(claim_bytes(A1))
    fake.rules["verify"].clear()                        # the stand-in answers with its first rule that fits
    fake.on("verify", {"address": A1}, stdout=accepted(A1, after="cd" * 32))
    with pytest.raises(MirrorProblem, match="the verifier names the after root"):
        mirror.add_claim_file(writer, vlean, verifier, path, Axioms.standard())
    made = mirror.add_claims(writer, vlean, verifier, pub, ["Nat.add_comm"], Axioms.standard())
    assert made.stored == [] and "the verifier names the after root" in made.refused[0][2]


def test_the_tables_a_reader_knows_are_taken_whatever_else_the_record_holds():
    """A cap of sixteen tables, taken in the record's order, could leave out `claims`: a hit became a plain miss."""
    rec = {"bytes": 76, "sha256": "ab" * 32, "ref": "cd" * 32}
    others = {f"table{i:02}": rec for i in range(20)}
    taken = shaped_publication({"tables": {**others, "claims": rec, "claim_names": rec}})["tables"]
    assert len(taken) == 16 and taken["claims"] == rec and taken["claim_names"] == rec


# ---------------------------------------------------------------- a third pass, over the fixes above

def test_a_keys_file_does_not_rename_a_verifier_that_has_keys_of_its_own(setup, tmp_path, fake, capsys):
    """`--keys-file` is for a binary outside its checkout. Given to one inside, it filed claims under keys the binary does not have."""
    vlean, writer, verifier, pub, where = setup
    mirror.add_publication(writer, verifier, pub)
    writer.commit("pub")
    other = FakeVlean(tmp_path / "other")
    other.checkout(b"the keys of another verifier")
    other.on("open", write=str(tmp_path / "opened.canned"), stdout={"result": "ok"})
    other.on("verify", {"address": A1}, stdout=accepted(A1))
    recorded = fake.dir / "crates/vlean-join/src/verifying_keys.bin"
    assert main(["mirror", "claims", str(pub), "Nat.add_comm", "--standard-axioms", "--keys-file", str(recorded),
                 "--index", where, "--vlean", str(other.binary)]) == 2
    assert "named by its own keys" in capsys.readouterr().err
    assert open_index(where).claims_for(A1) == ([], [])


def test_a_record_is_not_written_past_what_a_reader_takes(setup, fake, capsys):
    """The check against the reader ran before the new source joined the old ones: a ninth was written, and a reader takes eight."""
    vlean, writer, verifier, pub, where = setup
    common = ["--index", where, "--vlean", str(fake.binary), "--commit", COMMIT]
    for i in range(8):
        assert main(["mirror", "pub", str(pub), "--url", f"HTTPS://mirror{i}.example.org/Lib.vlean.txt", *common]) == 0     # the scheme in any case
    capsys.readouterr()
    assert main(["mirror", "pub", str(pub), "--url", "https://mirror8.example.org/Lib.vlean.txt", *common]) == 2
    assert "PROTOCOL §3" in capsys.readouterr().err
    assert len(open_index(where).publication(ROOT)["sources"]) == 8
    assert main(["mirror", "pub", str(pub), *[x for i in range(17) for x in ("--origin", f"k{i}=v")], *common]) == 2
    assert "PROTOCOL §3" in capsys.readouterr().err


def test_the_head_a_writer_builds_on_is_the_one_its_records_were_read_at(setup):
    """Read once. Read twice, another run's commit between the two readings went unnoticed, and its rows were lost."""
    vlean, writer, verifier, pub, where = setup
    assert writer.base == writer.records.root
    mirror.add_publication(writer, verifier, pub)
    writer.commit("pub")
    assert writer.base == writer.records.root == open_index(where).root
