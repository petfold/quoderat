"""pull.py: a publication into the local cache, checked against its record. No network: the addresses are stand-ins."""

import gzip
import io
import tarfile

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
    """Stands in for urlopen: serves what it was given, and remembers what was asked."""

    def __init__(self, monkeypatch, pages: dict):
        self.pages, self.asked = pages, []
        monkeypatch.setattr(pull.urllib.request, "urlopen", self.open)

    def open(self, url, timeout=None):
        self.asked.append(url)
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
