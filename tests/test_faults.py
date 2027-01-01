"""What is not the verifier's answer never has the exit status of one (PROTOCOL §8).

Exit status 1 means that `vlean` rejected a claim. Python ends with 1 as well when an exception escapes, so a
record, a file or an answer in a shape nobody foresaw would read as a rejection. A review of 2026-12-31 found
each case below ending that way; now each ends with status 2 and says what happened.
"""

import json
import os
import signal
import socketserver
import subprocess
import sys
import threading
import time

import pytest

from conftest import A1, A2, A3, COMMIT, ROOT, STANDARD, accepted, claim_bytes, publication_bytes
from quoderat import cli, pull, swarm, wire
from quoderat import index as ix
from quoderat.cli import main
from quoderat.index import IndexProblem, open_index
from quoderat.resolve import PAD, Resolver, project_pins
from quoderat.swarm import BeeBlobs, FetchError
from quoderat.vlean import EMPTY_ROOT, Vlean, VleanUnavailable

NAME = "Nat.add_comm"
FAULT = "failed and has no answer"


class Built:
    """An index in a directory with one stored claim and a probe, and a stand-in verifier that accepts both."""

    def __init__(self, tmp_path, fake, checkout=True):
        self.fake, self.dir = fake, tmp_path / "idx"
        self.keys = fake.checkout() if checkout else "0f" * 32
        self.writer = open_index(str(self.dir), writable=True)
        self.writer.put_keys(self.keys, COMMIT)
        self.writer.put_publication(ROOT, {"before": EMPTY_ROOT, "base": None, "keys": self.keys, "wire": 1, "hash": 6, "decls": 3,
                                           "sources": [], "origin": {"lean": "4.36.0"}})
        recs = self.writer.add_claims(ROOT, {A1: (claim_bytes(A1), NAME), A3: (claim_bytes(A3), None)})
        self.writer.set_probe(self.keys, A3, recs[A3])
        self.writer.commit("built")
        fake.on("verify", {"address": A3, "any_axioms": True}, stdout=accepted(A3))
        self.common = ["--index", str(self.dir), "--vlean", str(fake.binary), "--timeout", "20"]

    def change(self, key: str, **fields):
        self.writer.records.put(key, dict(self.writer.records.get(key), **fields))
        self.writer.commit("changed")

    def verifies(self, **rule):
        self.fake.on("verify", {"address": A1, "any_axioms": False}, **rule)
        return self


@pytest.fixture
def built(tmp_path, fake):
    return Built(tmp_path, fake)


def run(capsys, argv) -> tuple:
    code = main(argv)
    out, err = capsys.readouterr()
    assert "Traceback" not in out + err
    return code, out, err


# ---------------------------------------------------------------- the last resort

def test_a_fault_in_the_check_is_no_result(built, monkeypatch, capsys):
    def broken(self, req):
        raise RuntimeError("boom")
    monkeypatch.setattr(Resolver, "_check", broken)
    code, out, _ = run(capsys, ["check", f"address={A1}", "--standard-axioms", *built.common])
    assert code == 2 and out.startswith("no result") and f"quoderat {FAULT} (RuntimeError: boom)" in out
    assert "not a verdict on any statement" in out
    code, out, _ = run(capsys, ["check", f"address={A1}", "--standard-axioms", "--json", *built.common])
    assert code == 2 and json.loads(out)["result"] == "no result"
    assert main(["check", f"address={A1}", "--standard-axioms", "-v", *built.common]) == 2
    assert 'raise RuntimeError("boom")' in capsys.readouterr().err                   # -v shows where


@pytest.mark.parametrize("argv", [["index", "show"], ["index", "names"], ["pull", ROOT], ["claim", f"address={A1}", "-o", "x"]])
def test_a_fault_in_any_command_ends_with_2_and_not_1(built, monkeypatch, capsys, argv):
    def broken(*a, **k):
        raise KeyError("boom")
    monkeypatch.setattr(cli, "open_index", broken)
    code, out, err = run(capsys, [*argv, *built.common])
    assert code == 2 and out == "" and err.startswith(f"quoderat: {FAULT} (KeyError: 'boom')") and "not a verdict" in err
    assert main([*argv, "-v", *built.common]) == 2
    assert "Traceback" in capsys.readouterr().err


# ---------------------------------------------------------------- an index of another shape

PUB_SHAPES = [{"sources": 5}, {"sources": [5, "x", None]}, {"sources": [{"url": 5}]}, {"decls": "many"}, {"decls": None}, {"origin": "x"},
              {"origin": {"lean": 5}}, {"tables": [1]}, {"tables": {"claims": 5}}, {"plain": "x"}, {"base": 5}, {"keys": 5},
              {"decls": "many", "sources": [{"url": "https://example.org/a.gz", "bytes": 1, "sha256": "0" * 64, "encoding": "gzip"}]}]
KEYS_SHAPES = [{"commits": 5}, {"commits": [5]}, {"commits": "x"}, {"probe": "x"}, {"probe": {"address": 5}}, {"probe": [1]}, {"lean": {"a": 1}}]


@pytest.mark.parametrize("which, fields", [("pub", f) for f in PUB_SHAPES] + [("keys", f) for f in KEYS_SHAPES])
def test_records_of_another_shape(built, monkeypatch, capsys, which, fields):
    def no_network(*a, **k):
        raise pull.urllib.error.URLError("no network in tests")
    monkeypatch.setattr(pull, "_get", no_network)
    built.change(ix.PUB + ROOT if which == "pub" else ix.KEYS + built.keys, **fields)
    built.verifies(exit=1, stdout={"result": "rejected"}, stderr="error: bad path")
    for argv, allowed in ((["check", f"address={A2}", "--standard-axioms"], {2}), (["check", "Absent", "--standard-axioms"], {2}),
                          (["check", f"address={A1}", "--standard-axioms"], {1, 2}), (["index", "show"], {0}),
                          (["index", "show", "--json"], {0}), (["index", "names"], {0}), (["pull", ROOT], {2})):
        code, out, err = run(capsys, [*argv, *built.common])
        assert code in allowed and FAULT not in out + err, (argv, out, err)
        if argv[0] == "check" and code == 1:
            assert out.startswith("rejected")           # the verifier's own, with the probe accepted
        elif argv[0] == "check":
            assert out.startswith("no result")


def test_a_head_file_that_is_not_text(built, capsys):
    (built.dir / "HEAD").write_bytes(b"\xff\xfe\x00not text")
    code, out, err = run(capsys, ["check", f"address={A1}", "--standard-axioms", *built.common])
    assert code == 2 and out.startswith("no result") and "HEAD file" in out
    code, _, err = run(capsys, ["index", "show", *built.common])
    assert code == 2 and "HEAD file" in err and FAULT not in err
    (built.dir / "HEAD").write_text("not a root\n")
    with pytest.raises(IndexProblem, match="does not hold a root"):
        open_index(str(built.dir))


# ---------------------------------------------------------------- a claim of another shape

def reshaped(change) -> bytes:
    lines = []
    for line in claim_bytes(A1, pad=False).split(b"\n"):
        if line.strip():
            rec = json.loads(line)
            change(rec)
            line = wire.dumps(rec)[:-1]
        lines.append(line)
    return b"\n".join(lines)


def set_id(value):
    def change(rec):
        if rec["k"] == "set":
            rec["id"] = value
        if rec["k"] == "opening":
            rec["set"] = value
    return change


def field(kind, name, value):
    def change(rec):
        if rec["k"] == kind:
            rec[name] = value
    return change


DEEP = b"[" * 100_000 + b"]" * 100_000


@pytest.mark.parametrize("data, said", [
    (reshaped(set_id([0])), "a set without a number"),
    (reshaped(set_id({"a": 1})), "a set without a number"),
    (reshaped(field("set", "axioms", [1, {}])), "a set without a number and a list of axioms"),
    (reshaped(field("opening", "address", ["x"])), "an opening without an address"),
    (reshaped(field("opening", "address", "zz")), "an opening without an address"),
    (reshaped(field("header", "before", 5)), "before root is not 64 hexadecimal digits"),
    (reshaped(field("header", "after", " " * 200 + "accepted")), "after root is not 64 hexadecimal digits"),
    (reshaped(field("header", "kind", [1])), "the header names no kind"),
    (claim_bytes(A1, pad=False).replace(b"\n", b'\n{"k":"set","id":7,"axioms":' + DEEP + b"}\n", 1), "is not JSON"),
    (DEEP + b"\n" + DEEP + b"\n" + DEEP + b"\n", "is not JSON"),
])
def test_a_claim_of_another_shape_is_unusable_and_not_a_crash(built, tmp_path, capsys, data, said):
    with pytest.raises(wire.WireError, match=said):
        wire.read_claim(data)
    path = tmp_path / "odd.vclaim"
    path.write_bytes(data)
    code, out, err = run(capsys, ["check", f"address={A1}", "--claim", str(path), "--standard-axioms", *built.common])
    assert code == 2 and out.startswith("no result") and said in out and FAULT not in out
    assert built.fake.calls("verify") == []                    # such a file never reaches the verifier


# ---------------------------------------------------------------- a verifier that answers in another shape

@pytest.mark.parametrize("rule", [
    {"raw": "fffe80"},                                                         # not UTF-8
    {"raw": "fffe80", "exit": 1},
    {"stdout": json.dumps(accepted(A1))[:-1], "raw": "ff"},
    {"stdout": DEEP.decode()},
    {"stdout": accepted(A1, axioms=[{}])},
    {"stdout": accepted(A1, axioms=[1])},
    {"stdout": accepted(A1, axioms={"a": 1})},
    {"stdout": accepted(A1, proven=[{"address": A1, "axioms": STANDARD, "premise": False}, {"address": 5}])},
    {"stdout": accepted(A1, proven=[{"address": A1, "axioms": STANDARD, "premise": False}, "x"])},
    {"stdout": accepted(A1, before=5)},
    {"stdout": accepted(A1, after=" " * 300 + "accepted")},
    {"stdout": accepted(A1, result=["accepted"])},
    {"stdout": accepted(A1, initial=[1])},
])
def test_a_verifier_that_answers_in_another_shape(built, capsys, rule):
    built.verifies(**rule)
    code, out, err = run(capsys, ["check", f"address={A1}", "--standard-axioms", *built.common])
    assert code == 2 and out.startswith("no result") and FAULT not in out


def test_a_binary_that_is_not_a_program(built, tmp_path, capsys):
    broken = tmp_path / "broken" / "vlean"
    broken.parent.mkdir()
    broken.write_bytes(b"\x7fELF\x02\x01\x01" + b"\x00" * 9)                     # the start of a binary, and no more
    broken.chmod(0o755)
    with pytest.raises(VleanUnavailable, match="cannot be run"):
        Vlean(str(broken)).run("verify", "x")
    code, out, _ = run(capsys, ["check", f"address={A1}", "--standard-axioms", "--index", str(built.dir), "--vlean", str(broken)])
    assert code == 2 and out.startswith("no result") and "cannot be run" in out and FAULT not in out


@pytest.mark.parametrize("proven, said", [
    ([{"premise": True}, {"premise": False}], "the address is a premise"),
    ([{"premise": False}, {"premise": True}], "the address is a premise"),
    ([{"premise": False}, {"premise": False, "axioms": [A2]}], "axioms outside those allowed"),
    ([{"premise": False}, {"premise": False, "axioms": None}], "no axiom list"),
])
def test_an_address_listed_twice_must_pass_every_time(built, capsys, proven, said):
    """The verifier lists an address once. If it ever lists one twice, the first listing is not taken as the answer."""
    entries = [dict({"address": A1, "info": A1[::-1], "axioms": STANDARD}, **p) for p in proven]
    built.verifies(stdout=accepted(A1, proven=entries))
    code, out, _ = run(capsys, ["check", f"address={A1}", "--standard-axioms", *built.common])
    assert code == 2 and out.startswith("no result") and said in out and "the address is listed 2 times" in out


def test_an_address_listed_twice_and_passing_twice(built, capsys):
    entries = [{"address": A1, "axioms": STANDARD[:1], "premise": False}, {"address": A1, "axioms": STANDARD[1:], "premise": False}]
    built.verifies(stdout=accepted(A1, proven=entries))
    code, out, _ = run(capsys, ["check", f"address={A1}", "--standard-axioms", "--json", *built.common])
    assert code == 0 and [a["address"] for a in json.loads(out)["axioms"]] == STANDARD        # every axiom of every listing


# ---------------------------------------------------------------- a node that does not speak HTTP

class Canned(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.recv(65536)
        self.request.sendall(self.server.answer)


@pytest.mark.parametrize("answer", [
    b"garbage\r\n\r\n",
    b"HTTP/1.1 200 OK\r\n" + b"".join(b"X-%d: y\r\n" % i for i in range(300)) + b"\r\nabc",
    b"HTTP/1.1 200 OK\r\nX-Long: " + b"y" * 70_000 + b"\r\n\r\nabc",
    b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nshort",
    b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\nabc\r\n",
    b"",
])
def test_a_node_that_does_not_speak_http_is_a_failed_fetch(answer):
    rec = {"ref": "ab" * 32, "bytes": 1000, "sha256": "cd" * 32}
    with socketserver.TCPServer(("127.0.0.1", 0), Canned) as server:
        server.answer = answer
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with pytest.raises(FetchError):
                swarm.fetch(BeeBlobs(f"http://127.0.0.1:{server.server_address[1]}", timeout=5), rec, "a file")
        finally:
            server.shutdown()


# ---------------------------------------------------------------- a cached publication of another shape

def odd_leaf(**fields) -> bytes:
    lines = publication_bytes([("Foo", A2), (NAME, A1)]).split(b"\n")
    out = []
    for line in lines:
        if line.strip() and json.loads(line).get("name") == "Foo":
            rec = dict(json.loads(line), **fields)
            for name, value in fields.items():
                if value is DROP:
                    del rec[name]
            # written with other spacing too, so that both of the reader's paths meet it
            line = json.dumps(rec).encode()
        out.append(line)
    return b"\n".join(out)


DROP = object()


@pytest.mark.parametrize("fields", [{"address": DROP}, {"address": ["x"]}, {"address": "zz"}, {"address": 5}, {"address": "AB" * 32}])
def test_a_cached_publication_with_a_leaf_that_has_no_address(built, capsys, fields):
    data = odd_leaf(**fields)
    path = pull.cached_path(ROOT)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    built.change(ix.PUB + ROOT, plain={"bytes": len(data), "sha256": swarm.sha256(data)})
    code, out, _ = run(capsys, ["check", "Foo", "--standard-axioms", *built.common])
    assert code == 2 and out.startswith("no result") and "a leaf without an address of 64 hexadecimal digits" in out and FAULT not in out
    assert built.fake.calls("open") == []                      # nothing of it went to the verifier


def test_a_leaf_whose_name_is_not_text_is_no_leaf_of_that_name(built, capsys):
    data = odd_leaf(name=["Foo"])
    path = pull.cached_path(ROOT)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    built.change(ix.PUB + ROOT, plain={"bytes": len(data), "sha256": swarm.sha256(data)})
    code, out, _ = run(capsys, ["check", "Foo", "--standard-axioms", *built.common])
    assert code == 2 and out.startswith("no result") and "no declaration of that name is in the 1 publication in your cache" in out


def test_a_cached_file_that_failed_its_check_was_not_looked_in(built, capsys):
    data = publication_bytes([("Foo", A2), (NAME, A1)])
    path = pull.cached_path(ROOT)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(publication_bytes([("Bar", A2), (NAME, A1)]))                # a publication, and not the one its record names
    built.change(ix.PUB + ROOT, plain={"bytes": len(data), "sha256": swarm.sha256(data)})
    code, out, _ = run(capsys, ["check", "Absent", "--standard-axioms", *built.common])
    assert code == 2 and "does not match its record" in out
    assert "no declaration of that name is in the" not in out                     # it was not looked in, so it is not counted


# ---------------------------------------------------------------- the user's own machine

def test_a_project_whose_files_are_of_another_shape(tmp_path):
    for manifest, toolchain in ((b'{"packages": 5}', b"\xff\xfe"), (b'{"packages": [5, "x", {"name": "mathlib", "rev": {"a": 1}}]}', b"leanprover/lean4:v4.36.0\n"),
                                (b"[1]", b""), (b"[" * 100_000, b"x" * 5000), (b"\xff", b"\n")):
        (tmp_path / "lake-manifest.json").write_bytes(manifest)
        (tmp_path / "lean-toolchain").write_bytes(toolchain)
        said = project_pins(tmp_path)
        assert said is None or (isinstance(said, str) and len(said) < 400)
    (tmp_path / "lake-manifest.json").write_text(json.dumps({"packages": [{"name": "mathlib", "inputRev": "v4.36.0"}]}))
    (tmp_path / "lean-toolchain").write_text("leanprover/lean4:v4.36.0\n")
    assert project_pins(tmp_path) == "lean 4.36.0, mathlib v4.36.0"


@pytest.mark.skipif(os.geteuid() == 0, reason="root writes anywhere")
def test_a_home_that_cannot_be_written_costs_only_the_cache(tmp_path):
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o500)
    try:
        data = b"some bytes"
        store = tmp_path / "store"
        rec = swarm.DirBlobs(store).put(data)
        got, where = swarm.fetch(swarm.DirBlobs(store), rec, "a file", cache=locked / "objects")
        assert got == data and where != "the local cache"
    finally:
        locked.chmod(0o700)


def test_a_relative_path_to_the_binary_is_fixed_once(built, tmp_path, monkeypatch, capsys):
    """The comparator runs in the user's project, where `bin/vlean` would point at nothing."""
    monkeypatch.chdir(tmp_path)
    assert Vlean("bin/vlean").binary == str(tmp_path / "bin" / "vlean") and Vlean("./bin/vlean").binary == str(tmp_path / "bin" / "vlean")
    assert Vlean("vlean").binary == "vlean"                                          # a bare name is looked for on PATH, as before
    project = tmp_path / "proj"
    project.mkdir()
    built.fake.on("hash", {"name": NAME}, stdout={"kind": "theorem", "address": A1, "info": "9" * 64, "axioms": [], "core": "8" * 64})
    built.fake.on("comparator", stdout={"result": "accepted"})
    built.verifies(stdout=accepted(A1))
    code, out, _ = run(capsys, ["check", NAME, "--module", "Challenge", "--project", str(project), "--standard-axioms",
                                "--index", str(built.dir), "--vlean", "bin/vlean"])
    assert code == 0 and out.startswith(f"accepted     {A1}   {NAME}")
    assert built.fake.calls("comparator")[0]["cwd"] == str(project)


def test_the_keys_in_a_report_are_this_machines_or_none(tmp_path, fake, capsys):
    """Without a checkout around the binary its keys are not known here. The index's word is not put in their place."""
    built = Built(tmp_path, fake, checkout=False)
    built.verifies(stdout=accepted(A1))
    code, out, _ = run(capsys, ["check", f"address={A1}", "--standard-axioms", "--json", *built.common])
    report = json.loads(out)
    assert code == 0 and report["result"] == "accepted" and report["keys"] is None and report["keys_recorded"] == built.keys
    with_checkout = Built(tmp_path / "second", fake)
    code, out, _ = run(capsys, ["check", f"address={A1}", "--standard-axioms", "--json", *with_checkout.common])
    report = json.loads(out)
    assert report["keys"] == with_checkout.keys == report["keys_recorded"]


# ---------------------------------------------------------------- rows on a terminal

class Terminal:
    def __init__(self, tty=True):
        self.tty, self.text = tty, ""

    def isatty(self):
        return self.tty

    def write(self, s):
        self.text += s

    def flush(self):
        pass


def test_a_long_line_is_broken_here_and_continued_with_an_indent(monkeypatch):
    """A terminal wraps a long line at its width. Quoted text padded out to that width would then begin a row (T18)."""
    monkeypatch.delenv("COLUMNS", raising=False)                                     # a stream with no terminal to ask is taken as 80 wide
    forged = f"accepted     {A2}"

    def at_the_width(start, fill, end=""):
        return start + fill * (80 - len(start)) + forged + end

    def wide(row):
        return sum(cli.columns(ch) for ch in row)

    lines = [at_the_width("claim        file /tmp/x   12 bytes   (", "x"), at_the_width(f"{PAD}by vlean verify: ", " "),
             at_the_width(f"{PAD}before ", "\u2800"), at_the_width("statement    ", " ", " and more words that go on for a while" * 4)]
    assert all(line.index(forged) == 80 for line in lines)                           # where an 80-column terminal starts its second row
    start = f"{PAD}by vlean verify: "                                                # 30 columns, then 25 characters that take 50
    lines += [start + "\u6f22" * 25 + forged, start + "\uff21" * 25 + forged, start + "\u03c0" * 25 + forged + " " + "\u6f22" * 90]
    for line in lines:
        rows = cli.rows(line, Terminal()).split("\n")
        assert len(rows) > 1 and all(wide(row) <= 79 for row in rows)                # no row is left for the terminal to wrap
        assert all(row.startswith(PAD) for row in rows[1:])
        assert not [row for row in rows if row.startswith("accepted")]
        assert "".join(row.strip() for row in rows).replace(" ", "") == line.replace(" ", "")     # nothing lost but white space
        assert cli.rows(line, Terminal(tty=False)) == line                           # a pipe or a file gets one line a line
    assert cli.broken("a b", 40) == ["a b"] and cli.broken("", 40) == [""] and cli.broken("   ", 40) == ["   "]
    assert cli.broken("x" * 50, 40) == ["x" * 40, PAD + "x" * 10]
    assert cli.broken("word " * 9 + "word", 40) == ["word " * 7 + "word", PAD + "word word"]
    assert cli.broken(PAD + "y" * 20 + "    " + "z" * 20, 40) == [PAD + "y" * 20, PAD + "z" * 20]
    assert cli.broken("\u6f22" * 30, 41) == ["\u6f22" * 20, PAD + "\u6f22" * 10]          # 41 columns hold 20 wide characters, not 41
    short = f"accepted     {A1}"
    assert cli.rows(short, Terminal()) == short and cli.rows("", Terminal()) == ""
    out = Terminal()
    cli.say("vlean verify " + "x" * 200, file=out, whole=True)
    assert out.text == "vlean verify " + "x" * 200 + "\n"                             # a command to copy is left in one piece


def test_a_value_of_64_digits_is_never_cut():
    """An address or a reference in two pieces cannot be copied. On an 80-column terminal the first version cut every claim's reference."""
    line = f"claim        bzz://{A1}   12,143 bytes   sha256 {A2}   (stored claim, fetched from the directory /tmp/x/objects)"
    for width in (99, 79, 60, 30):
        rows = cli.broken(line, width)
        assert [r for r in rows if f"bzz://{A1}" in r] and [r for r in rows if A2 in r], width       # each value is whole in one row
        assert all(r.startswith(" ") for r in rows[1:])                                               # and no later row starts in the first column
        assert " ".join(" ".join(rows).split()) == " ".join(line.split())
    assert cli.broken(line, 79)[:2] == ["claim", " " * 9 + f"bzz://{A1}"]                 # moved left as far as it needs, and it fits
    hint = f"{PAD}`quoderat check address={A1}` reports on the claim by its address alone"
    assert [r for r in cli.broken(hint, 79) if f"address={A1}`" in r]
    assert all(len(r) <= 79 for r in cli.broken(PAD + "x" * 70 + f" accepted{A1}", 79))    # text that only looks like a value is cut as before
    assert cli.broken(f"{A1} Nat.add_comm", 30) == [A1, PAD + "Nat.add_comm"]
    told = f"{PAD}{A1}   in the publication with root {A2}"                               # a value after a line's own indent
    for width in (76, 69, 59):
        rows = cli.broken(told, width)
        assert [r for r in rows if A1 in r] and [r for r in rows if A2 in r] and all(r.startswith(" ") for r in rows), width


def test_the_width_is_that_of_the_terminal_the_stream_writes_to(monkeypatch):
    """Standard output may be a file while the errors go to a terminal: the width is asked of the stream that is written to."""
    import fcntl
    import pty
    import struct
    import termios
    master, slave = pty.openpty()
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 50, 0, 0))
        with os.fdopen(os.dup(slave), "w") as stream:
            monkeypatch.delenv("COLUMNS", raising=False)
            assert cli.terminal_columns(stream) == 50
            monkeypatch.setenv("COLUMNS", "200")              # the environment can narrow it and cannot widen it
            assert cli.terminal_columns(stream) == 50
            monkeypatch.setenv("COLUMNS", "30")
            assert cli.terminal_columns(stream) == 30
            monkeypatch.delenv("COLUMNS")
            rows = cli.rows("quoderat: the index has schema " + "word " * 40 + f"accepted     {A1}", stream).split("\n")
            assert max(len(r) for r in rows if A1 not in r) <= 49 and not [r for r in rows if r.startswith("accepted")]
    finally:
        os.close(master)
        os.close(slave)
    assert cli.terminal_columns(Terminal(tty=False)) is None and cli.terminal_columns(Terminal()) == 80


@pytest.mark.skipif(not os.path.exists("/dev/full"), reason="needs /dev/full")
def test_output_that_cannot_be_written_does_not_change_what_a_status_means(built):
    """The interpreter ends with 120 when it cannot flush a stream, which is none of this program's statuses (PROTOCOL §8)."""
    built.verifies(stdout=accepted(A1))
    command = [sys.executable, "-c", "import sys; from quoderat.cli import main; sys.exit(main(sys.argv[1:]))",
               "check", f"address={A1}", "--standard-axioms", *built.common]

    def status(extra=(), out=None, err=None):
        with open("/dev/full", "w") as full:
            done = subprocess.run([*command, *extra], env=dict(os.environ), stdout=full if out else subprocess.PIPE,
                                  stderr=full if err else subprocess.PIPE, timeout=60)
        return done.returncode, done.stdout or b"", done.stderr or b""

    code, out, _ = status()
    assert code == 0 and out.startswith(b"accepted")
    code, _, err = status(out="full")
    assert code == 2 and b"could not be written" in err                 # a report that did not arrive is no report
    code, out, _ = status(["-v", "--show-command"], err="full")
    assert code == 0 and out.startswith(b"accepted")                    # the notes are lost, and the report is not
    assert status(["-v"], out="full", err="full")[0] == 2
    built.fake.rules["verify"].clear()
    built.fake.on("verify", {"address": A3, "any_axioms": True}, stdout=accepted(A3))
    built.verifies(stdout=accepted(A1), sleep=0.5)                      # the reader of the pipe has gone before the report is written
    piped = subprocess.run(["bash", "-c", '"$@" | true; echo "${PIPESTATUS[0]}"', "bash", *command], env=dict(os.environ),
                           capture_output=True, timeout=60)
    assert piped.stdout.strip() == b"2" and piped.stderr == b""          # no report arrived, and nobody is there to be told
    names = [sys.executable, "-c", "import sys; from quoderat.cli import main; sys.exit(main(sys.argv[1:]))", "index", "names", *built.common]
    piped = subprocess.run(["bash", "-c", '"$@" | head -c 1 >/dev/null; echo "${PIPESTATUS[0]}"', "bash", *names], env=dict(os.environ),
                           capture_output=True, timeout=60)
    assert piped.stdout.strip() in (b"0", b"2") and piped.stderr == b""  # a listing cut short by its reader is no fault to describe
    # with the error stream closed, a note must not go to the other stream and fail there: that ended with status 1
    unbuffered = dict(os.environ, PYTHONUNBUFFERED="1")
    for redirect in (">/dev/full 2>&-", "2>&- | true", "--json >/dev/full 2>&-"):
        done = subprocess.run(["bash", "-c", f'"$@" {redirect}; exit "${{PIPESTATUS[0]}}"', "bash", *command], env=unbuffered,
                              capture_output=True, timeout=60)
        assert done.returncode == 2, redirect
    for env in (dict(os.environ), unbuffered):                          # argparse leaves before the command starts, and passes over a failed write
        for what in ("--version", "--help", "check --help"):
            asked = subprocess.run(["bash", "-c", f'"$@" {what} >/dev/full', "bash", *command[:3]], env=env, capture_output=True, timeout=60)
            assert asked.returncode == 2 and b"Exception ignored" not in asked.stderr and b"Traceback" not in asked.stderr, what
    helped = subprocess.run([*command[:3], "--help"], env=dict(os.environ), capture_output=True, timeout=60)
    assert helped.returncode == 0 and b"usage: quoderat" in helped.stdout
    built.writer.add_claims(ROOT, {A2: (claim_bytes(A2), [f"Name.number{i}" for i in range(600)])})
    built.writer.commit("many names")
    piped = subprocess.run(["bash", "-c", '"$@" | head -c 1 >/dev/null; echo "${PIPESTATUS[0]}"', "bash", *names], env=dict(os.environ),
                           capture_output=True, timeout=60)
    assert piped.stdout.strip() in (b"0", b"2") and piped.stderr == b""  # also when the listing is longer than a buffer
    for closed in (">&-", "2>&-", ">&- 2>&-"):                          # streams the caller closed are the caller's choice, as /dev/null is
        done = subprocess.run(["sh", "-c", f'exec "$@" {closed}', "sh", *command, "-v"], env=dict(os.environ), capture_output=True, timeout=60)
        assert done.returncode == 0, closed


# ---------------------------------------------------------------- a run that does not finish

def test_a_second_signal_does_not_interrupt_the_ending(capsys):
    """Told twice within the grace a build is given, the command stopped ending it, and the build went on."""
    kinds = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)
    before = {s: signal.getsignal(s) for s in kinds}
    seen = []
    with pytest.raises(cli.Stopped) as stopped:
        with cli.stoppable():
            try:
                os.kill(os.getpid(), signal.SIGTERM)
                time.sleep(1)                                   # the signal arrives here, as an exception
            finally:
                for again in kinds:                             # told again while ending: nothing is raised
                    os.kill(os.getpid(), again)
                time.sleep(0.2)
                seen.append("ended in peace")
    assert stopped.value.signum == signal.SIGTERM and seen == ["ended in peace"]
    assert {s: signal.getsignal(s) for s in kinds} == before
    assert capsys.readouterr().err == ""                        # and the interpreter has nothing to say about a signal it met while ignored


def test_a_signal_that_the_caller_ignored_stays_ignored():
    """`nohup quoderat …` ignores a hang-up, and a shell ignores the interrupt for a command in the background."""
    before = signal.signal(signal.SIGHUP, signal.SIG_IGN)
    try:
        with cli.stoppable():
            assert signal.getsignal(signal.SIGHUP) is signal.SIG_IGN
            os.kill(os.getpid(), signal.SIGHUP)
            time.sleep(0.1)                                     # nothing is raised
            assert signal.getsignal(signal.SIGTERM) is not before
        assert signal.getsignal(signal.SIGHUP) is signal.SIG_IGN
    finally:
        signal.signal(signal.SIGHUP, before)


def test_told_twice_to_end_a_run_it_is_still_ended(monkeypatch, fake):
    from quoderat import vlean as vl
    calls = []

    def ending(p, grace=3.0):
        calls.append(grace)
        if len(calls) == 1:
            raise KeyboardInterrupt                             # a second interrupt, inside the first ending

    class Run:
        pid = 0

        def communicate(self, timeout=None):
            raise KeyboardInterrupt

    monkeypatch.setattr(vl, "_end", ending)
    monkeypatch.setattr(vl.subprocess, "Popen", lambda *a, **k: Run())
    with pytest.raises(KeyboardInterrupt):
        Vlean(str(fake.binary)).run(["verify", "x"])
    assert calls == [3.0, 0]

def gone(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[0] == "Z"       # ended, and waiting to be collected
    except OSError:
        return False


def test_a_timeout_ends_everything_the_run_started(built, capsys):
    """`vlean hash` starts a build, which is a tree of processes. Stopping `vlean` alone left the build running for hours."""
    built.fake.on("hash", spawn=120, sleep=120, stdout={})
    started = time.monotonic()
    with pytest.raises(VleanUnavailable, match="did not finish in 1 s, and was stopped with everything it had started"):
        Vlean(str(built.fake.binary), timeout=1).run(["hash", "x"])
    child = int((built.fake.dir / "child.pid").read_text())
    until = time.monotonic() + 5
    while not gone(child) and time.monotonic() < until:
        time.sleep(0.05)
    assert gone(child) and time.monotonic() - started < 10
    (built.fake.dir / "child.pid").unlink()
    code, out, _ = run(capsys, ["check", NAME, "--module", "Challenge", "--project", ".", "--standard-axioms", "--build-timeout", "1", *built.common])
    assert code == 2 and out.startswith("no result    vlean hash did not finish in 1 s")
    assert gone(int((built.fake.dir / "child.pid").read_text()))


def test_an_interrupt_ends_everything_the_run_started(built, monkeypatch):
    built.fake.on("hash", spawn=120, sleep=120, stdout={})

    def interrupted(self, timeout=None):
        until = time.monotonic() + 5
        while not (built.fake.dir / "child.pid").exists() and time.monotonic() < until:
            time.sleep(0.05)
        raise KeyboardInterrupt

    monkeypatch.setattr("subprocess.Popen.communicate", interrupted)
    with pytest.raises(KeyboardInterrupt):
        Vlean(str(built.fake.binary), timeout=60).run(["hash", "x"])
    child = int((built.fake.dir / "child.pid").read_text())
    until = time.monotonic() + 5
    while not gone(child) and time.monotonic() < until:
        time.sleep(0.05)
    assert gone(child)


@pytest.mark.parametrize("signum", [signal.SIGTERM, signal.SIGHUP, signal.SIGINT, signal.SIGQUIT])
def test_a_command_that_is_told_to_end_ends_the_build_too(built, tmp_path, signum):
    """The verifier has a session of its own, so a signal to the command does not reach what the verifier started."""
    built.fake.on("hash", spawn=120, sleep=120, stdout={})
    command = [sys.executable, "-c", "import sys; from quoderat.cli import main; sys.exit(main(sys.argv[1:]))",
               "check", NAME, "--module", "Challenge", "--project", str(tmp_path), "--standard-axioms", *built.common]
    p = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ))
    try:
        until = time.monotonic() + 20
        while not (built.fake.dir / "child.pid").exists() and time.monotonic() < until:
            time.sleep(0.05)
        child = int((built.fake.dir / "child.pid").read_text())
        p.send_signal(signum)
        out, err = p.communicate(timeout=20)
    finally:
        p.kill()
    assert p.returncode == 128 + signum and out == b"" and b"stopped before it had an answer" in err and b"Traceback" not in err
    until = time.monotonic() + 5
    while not gone(child) and time.monotonic() < until:
        time.sleep(0.05)
    assert gone(child)
