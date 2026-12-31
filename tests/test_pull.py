"""pull.py: a publication into the local cache, checked against its record. No network: the addresses are stand-ins."""

import gzip
import http.server
import io
import tarfile
import threading

import pytest

from conftest import A1, A2, COMMIT, OTHER_ROOT, ROOT, publication_bytes
from quoderat import index as ix
from quoderat import mirror, pull, swarm
from quoderat.cli import main
from quoderat.index import open_index
from quoderat.pull import PullProblem
from quoderat.vlean import Vlean

PLAIN = publication_bytes([("Nat.add_comm", A1), ("Real.π_pos", A2)])
URL = "https://example.org/Lib.vlean.gz"


def tarred(name: str, data: bytes) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        info = tarfile.TarInfo("some/dir/" + name)
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


@pytest.fixture
def listed(tmp_path, fake):
    """An index that lists one publication by an https address, as `quoderat mirror pub` writes it."""
    fake.checkout()
    plain = tmp_path / "Lib.vlean.txt"
    plain.write_bytes(PLAIN)
    packed = tmp_path / "Lib.vlean.gz"
    packed.write_bytes(gzip.compress(PLAIN))
    writer = open_index(str(tmp_path / "idx"), writable=True)
    mirror.add_publication(writer, mirror.name_verifier(Vlean(str(fake.binary)), commit=COMMIT), plain, url=URL, packed=packed)
    writer.commit("listed")
    return tmp_path, packed


class Web:
    """Stands in for the network: serves what it was given, and remembers what was asked and under which rule."""

    def __init__(self, monkeypatch, pages: dict):
        self.pages, self.asked, self.https_only = pages, [], []
        monkeypatch.setattr(pull, "_get", self.open)

    def open(self, url, https_only):
        self.asked.append(url)
        self.https_only.append(https_only)
        if url not in self.pages:
            raise pull.urllib.error.URLError("no such page")
        return io.BytesIO(self.pages[url])


def test_pull_fetches_checks_and_keeps(listed, monkeypatch):
    tmp_path, packed = listed
    web = Web(monkeypatch, {URL: packed.read_bytes()})
    said = []
    path = pull.pull(open_index(str(tmp_path / "idx")), ROOT, say=said.append)
    assert path == swarm.home() / "publications" / f"{ROOT}.vlean" and path.read_bytes() == PLAIN
    assert web.asked == [URL] and said[0].startswith(f"fetching     {URL}   {packed.stat().st_size:,} bytes, gzip")
    assert sorted(p.name for p in path.parent.iterdir()) == [path.name]             # nothing left beside it
    pull.pull(open_index(str(tmp_path / "idx")), ROOT, say=said.append)             # the second time nothing is fetched
    assert web.asked == [URL] and "already in" in said[-1]


@pytest.mark.parametrize("served, said", [
    (lambda good: good[:20] + bytes([good[20] ^ 1]) + good[21:], "came, and the record names"),
    (lambda good: good + b"x", "longer than"),
    (lambda good: good[:-1], "came, and the record names"),
    (lambda good: b"<html>404</html>", "came, and the record names"),
])
def test_a_place_that_serves_other_bytes(listed, monkeypatch, served, said):
    tmp_path, packed = listed
    Web(monkeypatch, {URL: served(packed.read_bytes())})
    with pytest.raises(PullProblem, match=said):
        pull.pull(open_index(str(tmp_path / "idx")), ROOT, say=lambda line: None)
    assert not pull.cached_path(ROOT).exists() and list(pull.cached_path(ROOT).parent.iterdir()) == []


def record(tmp_path, change):
    writer = open_index(str(tmp_path / "idx"), writable=True)
    pub = writer.records.get(ix.PUB + ROOT)
    change(pub, writer)
    writer.commit("changed")
    return open_index(str(tmp_path / "idx"))


def test_a_file_that_unpacks_to_more_than_its_record_says(listed, monkeypatch):
    """T13: the unpacked length is capped at the record's, so a small file cannot fill the disk."""
    tmp_path, _ = listed
    bomb = gzip.compress(b"\0" * (50 << 20))

    def lie(pub, writer):
        pub["sources"] = [{"url": URL, "bytes": len(bomb), "sha256": swarm.sha256(bomb), "encoding": "gzip"}]
        writer.records.put(ix.PUB + ROOT, pub)

    index = record(tmp_path, lie)
    Web(monkeypatch, {URL: bomb})
    with pytest.raises(PullProblem, match="what the file unpacks to is longer than"):
        pull.pull(index, ROOT, say=lambda line: None)
    assert list(pull.cached_path(ROOT).parent.iterdir()) == []


def test_only_https_on_the_indexs_word(listed, monkeypatch, tmp_path):
    secret = tmp_path / "secret"
    secret.write_bytes(PLAIN)
    for url in (f"file://{secret}", str(secret), "http://127.0.0.1:1/Lib.vlean.gz", "ftp://example.org/x"):
        def lie(pub, writer, url=url):
            pub["sources"] = [{"url": url, "bytes": len(PLAIN), "sha256": swarm.sha256(PLAIN), "encoding": "identity"}]
            writer.records.put(ix.PUB + ROOT, pub)
        web = Web(monkeypatch, {})
        with pytest.raises(PullProblem, match="only https addresses"):
            pull.pull(record(listed[0], lie), ROOT, say=lambda line: None)
        assert web.asked == [] and not pull.cached_path(ROOT).exists()


def test_the_users_own_copy_in_any_recorded_shape(listed, monkeypatch, tmp_path):
    index_dir, packed = listed
    web = Web(monkeypatch, {})
    index = open_index(str(index_dir / "idx"))
    plain = tmp_path / "mine.vlean"
    plain.write_bytes(PLAIN)
    for copy in (packed, plain):
        pull.cached_path(ROOT).unlink(missing_ok=True)
        assert pull.pull(index, ROOT, source_given=str(copy), say=lambda line: None).read_bytes() == PLAIN
    pull.cached_path(ROOT).unlink()
    wrong = tmp_path / "wrong.vlean"
    wrong.write_bytes(PLAIN.replace(b"Nat.add_comm", b"Nat.add_comn"))
    with pytest.raises(PullProblem, match="was not fetched"):
        pull.pull(index, ROOT, source_given=str(wrong), say=lambda line: None)
    with pytest.raises(PullProblem, match="could not be read"):
        pull.pull(index, ROOT, source_given=str(tmp_path / "absent"), say=lambda line: None)
    assert web.asked == [] and not pull.cached_path(ROOT).exists()


def test_a_tar_archive_is_read_and_never_extracted(listed, monkeypatch, tmp_path):
    archive = tarred("Lib.vlean.txt", PLAIN)

    def as_tar(pub, writer):
        pub["sources"] = [{"url": URL, "bytes": len(archive), "sha256": swarm.sha256(archive), "encoding": "tar+gzip", "member": "Lib.vlean.txt"}]
        writer.records.put(ix.PUB + ROOT, pub)

    index = record(listed[0], as_tar)
    Web(monkeypatch, {URL: archive})
    assert pull.pull(index, ROOT, say=lambda line: None).read_bytes() == PLAIN
    assert sorted(p.name for p in swarm.home().rglob("*") if p.is_file()) == [f"{ROOT}.vlean"]     # no path from the archive

    pull.cached_path(ROOT).unlink()
    other = tarred("Other.vlean.txt", PLAIN)

    def as_other(pub, writer):
        pub["sources"] = [{"url": URL, "bytes": len(other), "sha256": swarm.sha256(other), "encoding": "tar+gzip", "member": "Lib.vlean.txt"}]
        writer.records.put(ix.PUB + ROOT, pub)

    Web(monkeypatch, {URL: other})
    with pytest.raises(PullProblem, match="no file named"):
        pull.pull(record(listed[0], as_other), ROOT, say=lambda line: None)


def test_what_cannot_be_pulled(listed, monkeypatch):
    tmp_path, packed = listed
    index = open_index(str(tmp_path / "idx"))
    web = Web(monkeypatch, {URL: packed.read_bytes()})
    with pytest.raises(PullProblem, match="lists no publication"):
        pull.pull(index, OTHER_ROOT)
    with pytest.raises(PullProblem, match="64 hexadecimal"):
        pull.pull(index, "084ec02d")
    with pytest.raises(PullProblem, match="above the ceiling"):
        pull.pull(index, ROOT, ceiling=100)

    def no_sources(pub, writer):
        pub["sources"] = []
        writer.records.put(ix.PUB + ROOT, pub)

    with pytest.raises(PullProblem, match="names no place"):
        pull.pull(record(tmp_path, no_sources), ROOT)

    def no_plain(pub, writer):
        del pub["plain"]
        writer.records.put(ix.PUB + ROOT, pub)

    with pytest.raises(PullProblem, match="does not give the length"):
        pull.pull(record(tmp_path, no_plain), ROOT)
    assert web.asked == []


def test_a_record_filed_under_another_root(listed, monkeypatch):
    """The file must be a publication whose header names the root it was asked for by."""
    tmp_path, packed = listed

    def refile(pub, writer):
        writer.records.put(ix.PUB + OTHER_ROOT, pub)

    index = record(tmp_path, refile)
    Web(monkeypatch, {URL: packed.read_bytes()})
    with pytest.raises(PullProblem, match="is not a publication with the after root"):
        pull.pull(index, OTHER_ROOT, say=lambda line: None)
    assert not pull.cached_path(OTHER_ROOT).exists()


def test_a_damaged_cache_is_noticed_and_fetched_again(listed, monkeypatch):
    tmp_path, packed = listed
    index = open_index(str(tmp_path / "idx"))
    web = Web(monkeypatch, {URL: packed.read_bytes()})
    path = pull.pull(index, ROOT, say=lambda line: None)
    pub = index.publication(ROOT)
    assert pull.check_cached(ROOT, pub) is None
    path.write_bytes(PLAIN[:-1] + b"X")
    assert "does not match its record" in pull.check_cached(ROOT, pub)
    path.write_bytes(PLAIN + b"\n")
    assert "does not match its record" in pull.check_cached(ROOT, pub)
    assert pull.pull(index, ROOT, say=lambda line: None).read_bytes() == PLAIN and len(web.asked) == 2


def test_the_command(listed, monkeypatch, capsys):
    tmp_path, packed = listed
    Web(monkeypatch, {URL: packed.read_bytes()})
    common = ["--index", str(tmp_path / "idx")]
    assert main(["pull", ROOT.upper()] + common) == 0
    out = capsys.readouterr().out
    assert f"publication  {ROOT}   {len(PLAIN):,} bytes   sha256 {swarm.sha256(PLAIN)}   in {pull.cached_path(ROOT)}" in out
    assert main(["index", "show"] + common) == 0
    assert f"in your cache: {pull.cached_path(ROOT)}" in capsys.readouterr().out
    assert main(["pull", OTHER_ROOT] + common) == 2
    assert "lists no publication" in capsys.readouterr().err
    pull.cached_path(ROOT).unlink()
    assert main(["pull", ROOT, "--from", str(packed)] + common) == 0 and pull.cached_path(ROOT).read_bytes() == PLAIN


# ---------------------------------------------------------------- found by the review of 2026-12-31

def served(tmp_path, monkeypatch, data: bytes, encoding: str, member=None):
    """An index whose record names `data` as the file its source serves, and a web that serves just that."""
    def lie(pub, writer):
        source = {"url": URL, "bytes": len(data), "sha256": swarm.sha256(data), "encoding": encoding}
        pub["sources"] = [dict(source, member=member) if member else source]
        writer.records.put(ix.PUB + ROOT, pub)

    index = record(tmp_path, lie)
    Web(monkeypatch, {URL: data})
    return index


def sparse_tar() -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz", format=tarfile.PAX_FORMAT) as tar:
        info = tarfile.TarInfo("Lib.vlean.txt")
        info.size = len(PLAIN)
        info.pax_headers = {"GNU.sparse.map": "x,y"}
        tar.addfile(info, io.BytesIO(PLAIN))
    return out.getvalue()


@pytest.mark.parametrize("data, encoding, said", [
    (gzip.compress(PLAIN)[:10] + b"\xff" * 200, "gzip", "could not be unpacked as gzip"),
    (gzip.compress(PLAIN)[:-12], "gzip", "could not be unpacked as gzip"),
    (b"\x1f\x8b", "gzip", "could not be unpacked as gzip"),
    (gzip.compress(PLAIN)[:10] + b"\xff" * 200, "tar+gzip", "could not be unpacked as tar\\+gzip"),
    (gzip.compress(b"not an archive " * 100), "tar+gzip", "could not be unpacked as tar\\+gzip"),
    (sparse_tar(), "tar+gzip", "could not be unpacked as tar\\+gzip"),
    (gzip.compress(PLAIN), "zstd", "encoding 'zstd' is not read by this version"),
])
def test_a_file_that_does_not_unpack_is_a_failed_pull(listed, monkeypatch, capsys, data, encoding, said):
    tmp_path, _ = listed
    index = served(tmp_path, monkeypatch, data, encoding, member="Lib.vlean.txt")
    with pytest.raises(PullProblem, match=said):
        pull.pull(index, ROOT, say=lambda line: None)
    assert list(pull.cached_path(ROOT).parent.iterdir()) == []
    assert main(["pull", ROOT, "--index", str(tmp_path / "idx")]) == 2             # and from the command: status 2, no traceback
    err = capsys.readouterr().err
    assert err.startswith("quoderat: the publication was not fetched") and "failed and has no answer" not in err


class Redirecting(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/moved":
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{self.server.server_address[1]}/there")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", "5")
        self.end_headers()
        self.wfile.write(b"there")

    def log_message(self, *args):
        pass


def test_an_address_an_index_named_stays_https(listed, monkeypatch):
    """T17: an https server may send the reader on, and only to another https address."""
    rule, asked = pull._HttpsOnly(), pull.urllib.request.Request(URL)
    for target in ("http://127.0.0.1:1633/bytes/" + "ab" * 32, "ftp://example.org/x", "file:///etc/hostname", "HTTP://example.org/x"):
        with pytest.raises(PullProblem, match="not https"):
            rule.redirect_request(asked, None, 302, "Found", {}, target)
    assert rule.redirect_request(asked, None, 302, "Found", {}, "https://files.example.org/Lib.vlean.gz").full_url == "https://files.example.org/Lib.vlean.gz"

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Redirecting)        # the rule inside the opener that pull uses
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        moved = f"http://127.0.0.1:{server.server_address[1]}/moved"
        with pytest.raises(PullProblem, match="not https"):
            pull._get(moved, https_only=True)
        with pull._get(moved, https_only=False) as r:                              # the user's own address may go where it likes
            assert r.read() == b"there"
    finally:
        server.shutdown()
        server.server_close()

    tmp_path, packed = listed
    index = open_index(str(tmp_path / "idx"))
    web = Web(monkeypatch, {URL: packed.read_bytes()})
    pull.pull(index, ROOT, say=lambda line: None)
    assert web.https_only == [True]                                                # on the index's word: https only
    pull.cached_path(ROOT).unlink()
    mine = "http://127.0.0.1:1/mine.gz"
    web = Web(monkeypatch, {mine: packed.read_bytes()})
    pull.pull(index, ROOT, source_given=mine, say=lambda line: None)
    assert set(web.asked) == {mine} and set(web.https_only) == {False}             # on the user's own word


@pytest.mark.parametrize("given", ["", " "])
def test_an_empty_from_is_not_the_indexs_address_taken_as_the_users(listed, monkeypatch, capsys, given):
    """`--from ''` once read the index's address under the rules for the user's own: any scheme, and local files."""
    tmp_path, _ = listed

    def lie(pub, writer):
        pub["sources"] = [{"url": "http://127.0.0.1:1/Lib.vlean.gz", "bytes": len(PLAIN), "sha256": swarm.sha256(PLAIN), "encoding": "identity"}]
        writer.records.put(ix.PUB + ROOT, pub)

    index = record(tmp_path, lie)
    web = Web(monkeypatch, {"http://127.0.0.1:1/Lib.vlean.gz": PLAIN})
    with pytest.raises(PullProblem, match="--from needs a file or an address"):
        pull.pull(index, ROOT, source_given=given, say=lambda line: None)
    assert main(["pull", ROOT, "--from", given, "--index", str(tmp_path / "idx")]) == 2
    assert "--from needs a file or an address" in capsys.readouterr().err
    assert web.asked == [] and not pull.cached_path(ROOT).exists()


def test_the_ceiling_is_the_one_that_was_given(listed, monkeypatch):
    """16 MiB given for a publication is 16 MiB, though it is also the default for a claim."""
    tmp_path, _ = listed
    seen = []
    monkeypatch.setattr(pull, "pull", lambda index, root, **kw: seen.append(kw["ceiling"]))
    common = ["--index", str(tmp_path / "idx")]
    assert main(["pull", ROOT, *common]) == 0 and main(["pull", ROOT, "--max-bytes", "16777216", *common]) == 0
    assert main(["pull", ROOT, "--max-bytes", "5", *common]) == 0
    assert seen == [pull.DEFAULT_CEILING, 16777216, 5] and swarm.DEFAULT_CEILING == 16777216


def test_the_tests_do_not_leave_the_loopback(listed, loopback_only):
    """Without a stand-in a pull would ask example.org. The guard in conftest stops it before the name is looked up, and notes it."""
    tmp_path, _ = listed
    with pytest.raises(PullProblem, match="could not be fetched"):
        pull.pull(open_index(str(tmp_path / "idx")), ROOT, say=lambda line: None)
    assert loopback_only == ["example.org"]
    loopback_only.clear()                                     # this test meant to ask; any other would fail when it ends
