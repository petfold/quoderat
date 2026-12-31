"""index.py: the tables, and a head in a directory. An index is untrusted, so the tests feed it bad data too."""

import pytest

from conftest import A1, A2, A3, COMMIT, KEYS, OTHER_ROOT, ROOT, claim_bytes
from quoderat import index as ix
from quoderat import swarm
from quoderat.index import IndexProblem, open_index
from quoderat.vlean import EMPTY_ROOT


def rec(n: int) -> dict:
    return {"ref": f"{n:02x}" * 32, "sha256": f"{n + 1:02x}" * 32, "bytes": 1000 + n}


def test_claims_table_rows_are_76_bytes_and_sorted():
    table = ix.claims_table([(A2, rec(2)), (A1, rec(1)), (A1, rec(1))])
    assert len(table) == 2 * ix.CLAIM_ROW
    assert table[:8] == bytes.fromhex(A1)[:8] and table[76:84] == bytes.fromhex(A2)[:8]
    assert table[8:40].hex() == rec(1)["ref"] and table[40:72].hex() == rec(1)["sha256"]
    assert int.from_bytes(table[72:76], "big") == 1001
    assert ix.claims_rows(table, A1) == [(A1[:16], rec(1))]
    assert ix.claims_rows(table, A3) == []
    assert [r for _, r in ix.claims_rows(table)] == [rec(1), rec(2)]


def test_two_claims_for_one_address_are_both_rows():
    table = ix.claims_table([(A1, rec(5)), (A1, rec(3))])
    assert [r for _, r in ix.claims_rows(table, A1)] == [rec(3), rec(5)]


def test_bad_tables_are_a_problem_of_the_index():
    with pytest.raises(IndexProblem, match="76-byte"):
        ix.claims_rows(b"\0" * 77)
    for bad in ((A1, dict(rec(1), ref="zz")), ("11", rec(1)), (A1, dict(rec(1), bytes=1 << 32))):
        with pytest.raises(ValueError):
            ix.claims_table([bad])


def test_names_listing():
    listing = ix.names_listing([(A2, "Real.π_pos"), (A1, "Nat.add_comm"), (A3, "Nat.add_comm"), (A1, "a name with spaces")])
    assert listing.decode().splitlines() == [f"{A1} Nat.add_comm", f"{A3} Nat.add_comm", f"{A2} Real.π_pos", f"{A1} a name with spaces"]
    assert sorted(ix.names_lines(listing)) == sorted([(A1, "Nat.add_comm"), (A3, "Nat.add_comm"), (A2, "Real.π_pos"), (A1, "a name with spaces")])
    for bad in ((A1, "two\nlines"), (A1, ""), ("11", "x")):
        with pytest.raises(ValueError):
            ix.names_listing([bad])
    for bad in (b"\xff\xfe", b"no-address-here\n", f"{A1}\n".encode(), f"{A1[:10]} x\n".encode()):
        with pytest.raises(IndexProblem):
            ix.names_lines(bad)


def pub_record(**changes) -> dict:
    return dict({"before": EMPTY_ROOT, "base": None, "keys": KEYS, "wire": 1, "hash": 6, "decls": 3, "sources": [],
                 "origin": {"lean": "4.36.0", "mathlib": "v4.36.0"}, "added": "2026-12-31"}, **changes)


def build(path) -> ix.IndexWriter:
    writer = open_index(str(path), writable=True)
    writer.put_keys(KEYS, COMMIT, "4.36.0")
    writer.put_publication(ROOT, pub_record())
    return writer


def test_a_head_in_a_directory(tmp_path):
    writer = build(tmp_path / "idx")
    one, two = claim_bytes(A1), claim_bytes(A2)
    recs = writer.add_claims(ROOT, {A1: (one, "Nat.add_comm")})
    writer.set_probe(KEYS, A1, recs[A1])
    first = writer.commit("first")
    writer.add_claims(ROOT, {A2: (two, None)})                 # rows accumulate; a claim may have no name
    second = writer.commit("second")
    assert first != second and swarm.is_hex64(second)

    index = open_index(str(tmp_path / "idx"))
    assert index.root == second
    (root, pub), = index.publications()
    assert root == ROOT and pub["keys"] == KEYS and pub["tables"]["claims"]["rows"] == 2 and pub["tables"]["claim_names"]["rows"] == 1
    found, notes = index.claims_for(A1)
    assert notes == [] and [(c.root, c.rec) for c in found] == [(ROOT, {k: recs[A1][k] for k in ("ref", "sha256", "bytes")})]
    assert swarm.fetch(index.blobs, found[0].rec, "the claim")[0] == one
    assert index.claims_for(A3) == ([], [])
    assert [(a, n, r) for a, n, r, _ in index.named("Nat.add_comm")[0]] == [(A1, "Nat.add_comm", ROOT)]
    assert index.named("No.such")[0] == [] and len(index.named()[0]) == 1
    keys = index.keys_record(KEYS)
    assert keys["commits"] == [COMMIT] and keys["lean"] == ["4.36.0"] and keys["probe"]["address"] == A1
    assert index.keys_record("00" * 32) is None and index.keys_record("not hex") is None
    assert index.refresh() is False
    # an older root still reads as it was
    from recordstore import RecordStore
    assert ix.Index(RecordStore.at(first, index.records.blobs), index.blobs, "then").claims_for(A2) == ([], [])


def test_put_publication_keeps_the_tables(tmp_path):
    writer = build(tmp_path / "idx")
    writer.add_claims(ROOT, {A1: (claim_bytes(A1), "x")})
    writer.put_publication(ROOT, pub_record(decls=4))
    writer.commit("again")
    pub = open_index(str(tmp_path / "idx")).publication(ROOT)
    assert pub["decls"] == 4 and pub["tables"]["claims"]["rows"] == 1


def test_claims_need_a_publication_record(tmp_path):
    writer = build(tmp_path / "idx")
    with pytest.raises(IndexProblem, match="add it first"):
        writer.add_claims(OTHER_ROOT, {A1: (claim_bytes(A1), None)})


def test_what_is_not_an_index(tmp_path, monkeypatch):
    with pytest.raises(IndexProblem, match="no index named"):
        open_index(None)
    with pytest.raises(IndexProblem, match="no HEAD"):
        open_index(str(tmp_path / "nothing"))
    assert not (tmp_path / "nothing").exists()                         # a reader creates nothing
    with pytest.raises(IndexProblem, match="directory"):
        open_index("0x" + "ab" * 20 + ":some/topic", writable=True)
    monkeypatch.setenv("QUODERAT_INDEX", str(tmp_path / "idx"))
    build(tmp_path / "idx").commit("x")
    assert open_index().root is not None


def test_another_schema_is_not_read(tmp_path):
    writer = build(tmp_path / "idx")
    writer.records.put("meta/schema", {"schema": 2})
    writer.commit("x")
    with pytest.raises(IndexProblem, match="schema"):
        open_index(str(tmp_path / "idx")).publications()
    other = open_index(str(tmp_path / "bare"), writable=True)
    other.records.delete("meta/schema")
    other.records.put("something/else", {"a": 1})
    other.commit("x")
    with pytest.raises(IndexProblem, match="not a quoderat index"):
        open_index(str(tmp_path / "bare")).publications()
    (tmp_path / "void").mkdir()
    (tmp_path / "void" / "HEAD").write_text("")
    with pytest.raises(IndexProblem, match="it is empty"):
        open_index(str(tmp_path / "void")).publications()


def test_a_lying_table_record_is_a_note_not_a_crash(tmp_path):
    writer = build(tmp_path / "idx")
    writer.add_claims(ROOT, {A1: (claim_bytes(A1), "x")})
    pub = writer.records.get(ix.PUB + ROOT)
    pub["tables"]["claims"]["sha256"] = "00" * 32
    pub["tables"]["claim_names"] = {"ref": "zz", "bytes": 3, "sha256": "00" * 32}
    writer.records.put(ix.PUB + ROOT, pub)
    writer.records.put(ix.PUB + "not-a-root", {"a": 1})
    writer.commit("lies")
    index = open_index(str(tmp_path / "idx"))
    with pytest.raises(IndexProblem, match="not a publication record"):
        index.publications()
    writer.records.delete(ix.PUB + "not-a-root")
    writer.commit("fewer lies")
    index = open_index(str(tmp_path / "idx"))
    found, notes = index.claims_for(A1)
    assert found == [] and "SHA-256" in notes[0]
    found, notes = index.named("x")
    assert found == [] and "does not give" in notes[0]


@pytest.mark.parametrize("tables", [[1], "x", 5, {"claims": "x", "claim_names": [1]}, {"claims": {"ref": 5}, "claim_names": {}}])
def test_tables_of_another_shape_are_a_note_not_a_miss(tmp_path, tables):
    writer = build(tmp_path / "idx")
    writer.add_claims(ROOT, {A1: (claim_bytes(A1), "x")})
    writer.records.put(ix.PUB + ROOT, dict(writer.records.get(ix.PUB + ROOT), tables=tables))
    writer.commit("lies")
    index = open_index(str(tmp_path / "idx"))
    for found, notes in (index.claims_for(A1), index.named("x")):
        assert found == [] and "does not give" in notes[0]


def test_a_record_is_taken_in_the_shape_the_protocol_gives_it():
    """Whatever a record holds, a reader meets only fields of the documented types (PROTOCOL §3)."""
    good = {"url": "https://example.org/a.gz", "bytes": 3, "sha256": "ab" * 32, "encoding": "gzip"}
    pub = ix.shaped_publication({
        "before": 5, "base": ["x"], "keys": "zz", "wire": "1", "hash": True, "decls": "many", "plain": {"bytes": -1, "sha256": "ab" * 32},
        "sources": [5, "x", None, {"url": 5}, dict(good, bytes="3"), dict(good, encoding="GZIP\n"), dict(good, url="https://example.org/a b"),
                    dict(good, url="https://example.org/\u2800"), dict(good, encoding="zstd", member=["x"]), good],
        "origin": {"lean": "4.36.0\n  accepted   x", 5: "x", "n": 7, "deep": {"a": [1]}, "none": None}, "tables": None, "added": 5})
    assert pub == {"before": None, "base": None, "keys": None, "wire": None, "hash": None, "decls": None, "plain": None,
                   "sources": [dict(good, encoding="zstd"), good],
                   "origin": {"lean": "4.36.0 accepted x", "n": "7", "deep": '{"a": [1]}'}, "tables": {}, "added": None}
    for odd in (5, "x", [1], None):
        assert ix.shaped_publication({"sources": odd, "origin": odd})["sources"] == []
        assert ix.shaped_publication({"sources": odd, "origin": odd})["origin"] == {}
    keys = ix.shaped_keys({"commits": [5, "47a8e7ae", "not hex", None], "lean": "4.36.0", "advisories": 5, "probe": "x"})
    assert keys == {"commits": ["47a8e7ae"], "lean": ["4.36.0"], "advisories": [], "probe": None}
    probe = {"address": A1, "ref": "cd" * 32, "bytes": 9, "sha256": "ab" * 32}
    assert ix.shaped_keys({"commits": 5, "probe": dict(probe, extra=[1])}) == {"commits": [], "lean": [], "advisories": [], "probe": probe}
    assert ix.shaped_keys({"probe": dict(probe, address="zz")})["probe"] is None
    assert ix.shaped_keys({"probe": dict(probe, bytes=None)})["probe"] is None
