"""Text from an index, a claim or the verifier is shown and never obeyed (THREATS T18).

An index is anybody's. Its names, its origins and the addresses of its sources are printed in reports, and so
is what the verifier says about a claim. None of it may start a line that looks like the report's own, move the
cursor, or hide what was printed.
"""

import pytest

from conftest import A1, A2, A3, COMMIT, ROOT, accepted, claim_bytes
from quoderat.cli import main
from quoderat.index import open_index
from quoderat.resolve import PAD, printable
from quoderat.vlean import EMPTY_ROOT

ESC = "\x1b"
FORGED = f"accepted     {A2}"
EVIL = f"x\n{FORGED}{ESC}[1A\r{FORGED}\u202e"


def test_printable():
    assert printable("Real.π_pos ℂ[X] §2 … x") == "Real.π_pos ℂ[X] §2 … x"
    assert printable("a\x1b[2K\rb\tc\x00") == "a\\u001b[2K\\u000db\\u0009c\\u0000"
    assert printable("a\u202eb\u200bc\u00a0d\x7f\x9b") == "a\\u202eb\\u200bc\\u00a0d\\u007f\\u009b"
    assert printable("a\U000e0001b") == "a\\U000e0001b"
    assert printable("one\ntwo\n" + FORGED) == f"one\n{PAD}two\n{PAD}{FORGED}"          # a continuation is indented
    assert printable(7) == "7" and printable("") == ""


@pytest.fixture
def hostile(tmp_path, fake):
    """An index whose every free text is hostile, and a verifier whose messages are too."""
    keys = fake.checkout()
    where = str(tmp_path / "idx")
    writer = open_index(where, writable=True)
    writer.put_keys(keys, COMMIT)
    writer.put_publication(ROOT, {"before": EMPTY_ROOT, "base": None, "keys": keys, "wire": 1, "hash": 6, "decls": 2,
                                  "sources": [{"url": "https://example.org/" + EVIL, "bytes": 10, "sha256": "00" * 32, "encoding": EVIL}],
                                  "origin": {"lean": EVIL, EVIL: "4.36.0"}})
    recs = writer.add_claims(ROOT, {A1: (claim_bytes(A1), f"Nat.add_comm{ESC}[2K{ESC}[1G{FORGED}\u202e"), A3: (claim_bytes(A3), None)})
    writer.set_probe(keys, A3, recs[A3])
    record = writer.records.get(f"vlean/keys/{keys}")
    writer.records.put(f"vlean/keys/{keys}", dict(record, commits=[EVIL], lean=EVIL, advisories=[EVIL]))
    writer.commit("hostile")
    fake.on("verify", {"address": A3, "any_axioms": True}, stdout=accepted(A3))
    return ["--index", where, "--vlean", str(fake.binary)], fake


def shown(capsys) -> str:
    out, err = capsys.readouterr()
    text = out + err
    assert not [c for c in text if c != "\n" and not c.isprintable()]                  # nothing that a terminal would act on
    return text


def starts(text: str) -> list:
    return [line.split(" ")[0] for line in text.splitlines() if line[:1] != " "]


def test_an_index_cannot_write_a_line_of_the_report(hostile, capsys):
    common, fake = hostile
    assert main(["index", "show", *common]) == 0
    text = shown(capsys)
    assert f"accepted {A2}" in text and "accepted" not in starts(text)             # shown, with its white space closed up, inside a line
    assert set(starts(text)) <= {"index", "root", "keys", "publication"}
    assert "source" not in text                                                    # a source whose encoding is not a plain word is not one

    assert main(["index", "names", *common]) == 0
    text = shown(capsys)
    assert starts(text) == [A1] and len(text.splitlines()) == 1

    assert main(["check", f"address={A2}", "--standard-axioms", *common]) == 2         # a miss, which names the publication and its source
    text = shown(capsys)
    assert starts(text) == ["no"] and "a miss is not a verdict" in text

    assert main(["check", "No.such.name", "--standard-axioms", *common]) == 2
    assert starts(shown(capsys)) == ["no"]

    assert main(["pull", ROOT, *common]) == 2                                          # the source it names cannot be fetched
    assert starts(shown(capsys)) == ["quoderat:"]


def test_the_verifier_s_words_cannot_either(hostile, capsys):
    common, fake = hostile
    fake.on("verify", {"address": A1, "any_axioms": False}, exit=1, stdout={"result": "rejected"}, stderr="error: " + EVIL)
    assert main(["check", f"address={A1}", "--standard-axioms", *common]) == 1
    text = shown(capsys)
    assert starts(text)[0] == "rejected" and "accepted" not in starts(text) and FORGED in text

    fake.rules["verify"] = [r for r in fake.rules["verify"] if r["when"].get("address") != A1]
    fake.on("verify", {"address": A1, "any_axioms": False}, exit=3, stdout="not json\n" + FORGED, stderr=EVIL)
    assert main(["check", f"address={A1}", "--standard-axioms", *common]) == 2
    text = shown(capsys)
    assert starts(text) == ["no"]


def test_an_acceptance_has_one_line_that_says_so(hostile, capsys):
    common, fake = hostile
    fake.on("verify", {"address": A1, "any_axioms": False}, stdout=accepted(A1))
    assert main(["check", f"address={A1}", "--standard-axioms", *common]) == 0
    text = shown(capsys)
    assert starts(text) == ["accepted", "statement", "axioms", "root", "verifier", "claim", "fetched"]
    assert text.splitlines()[0] == f"accepted     {A1}"
