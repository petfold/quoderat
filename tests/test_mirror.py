"""mirror.py: the writer's side, with a stand-in verifier. Nothing here touches a network."""

import gzip
import io
import tarfile

import pytest

from conftest import A1, A2, A3, COMMIT, OTHER_ROOT, PROOF, ROOT, STANDARD, accepted, claim_bytes, opened_bytes, publication_bytes
from quoderat import mirror, swarm, wire
from quoderat.index import open_index
from quoderat.mirror import MirrorProblem
from quoderat.resolve import Axioms
from quoderat.vlean import EMPTY_ROOT, Vlean

A4 = "44" * 32
LEAVES = [("Nat.add_comm", A1), ("Real.π_pos", A2), ("Twice", A3), ("Twice", A4)]


@pytest.fixture
def setup(tmp_path, fake):
    keys = fake.checkout()
    vlean = Vlean(str(fake.binary), timeout=20, build_timeout=20)
    pub = tmp_path / "Lib.vlean.txt"
    pub.write_bytes(publication_bytes(LEAVES))
    writer = open_index(str(tmp_path / "idx"), writable=True)
    verifier = mirror.name_verifier(vlean, commit=COMMIT)
    return vlean, writer, verifier, pub, keys


def test_the_writer_must_name_its_verifier(fake, tmp_path):
    vlean = Vlean(str(fake.binary))
    with pytest.raises(MirrorProblem, match="no name"):
        mirror.name_verifier(vlean)
    keys = fake.checkout()
    with pytest.raises(MirrorProblem, match="no name"):          # keys but no commit: the checkout here is not a git repository
        mirror.name_verifier(vlean)
    v = mirror.name_verifier(vlean, commit=COMMIT)
    assert (v.keys, v.commit, v.source) == (keys, COMMIT, "checkout")
    other = tmp_path / "keys.bin"
    other.write_bytes(b"other keys")
    with pytest.raises(MirrorProblem, match="named by its own keys"):       # a keys file that is not the one this binary was built with
        mirror.name_verifier(vlean, keys_file=other, commit=COMMIT)
    v = mirror.name_verifier(vlean, keys_file=fake.dir / "crates/vlean-join/src/verifying_keys.bin", commit=COMMIT)
    assert v.keys == keys and v.source == "given"
    from conftest import FakeVlean
    bare = FakeVlean(tmp_path / "bare")                                      # a binary outside its checkout is named on the operator's word
    v = mirror.name_verifier(Vlean(str(bare.binary)), keys_file=other, commit=COMMIT)
    assert v.keys == swarm.sha256(b"other keys") and v.source == "given"


def test_a_publication_is_listed_not_stored(setup, tmp_path):
    vlean, writer, verifier, pub, keys = setup
    packed = tmp_path / "Lib.vlean.gz"
    packed.write_bytes(gzip.compress(pub.read_bytes()))
    root, record = mirror.add_publication(writer, verifier, pub, url="https://example.org/Lib.vlean.gz", packed=packed,
                                          origin={"lean": "4.36.0", "mathlib": "v4.36.0"}, lean="4.36.0")
    writer.commit("pub")
    assert root == ROOT
    assert record["before"] == EMPTY_ROOT and record["base"] is None and record["keys"] == keys and record["decls"] == 4
    assert (record["wire"], record["hash"]) == (1, 6)
    assert record["plain"] == {"bytes": pub.stat().st_size, "sha256": swarm.sha256(pub.read_bytes())}
    assert record["sources"] == [{"url": "https://example.org/Lib.vlean.gz", "bytes": packed.stat().st_size,
                                  "sha256": swarm.sha256(packed.read_bytes()), "encoding": "gzip"}]
    index = open_index(str(tmp_path / "idx"))
    assert index.publication(ROOT)["origin"] == {"lean": "4.36.0", "mathlib": "v4.36.0"}
    assert index.keys_record(keys) == {"commits": [COMMIT], "lean": ["4.36.0"], "advisories": [], "probe": None}
    assert not (tmp_path / "idx" / "objects").exists()            # no byte of the publication went into the store


def test_a_packed_source_must_unpack_to_the_publication(setup, tmp_path):
    vlean, writer, verifier, pub, _ = setup
    wrong = tmp_path / "Other.vlean.gz"
    wrong.write_bytes(gzip.compress(pub.read_bytes() + b"x"))
    with pytest.raises(MirrorProblem, match="does not unpack"):
        mirror.add_publication(writer, verifier, pub, url="https://example.org/x", packed=wrong)
    tarred = tmp_path / "Lib.vlean.tar.gz"
    with tarfile.open(tarred, "w:gz") as tar:
        info = tarfile.TarInfo("some/dir/" + pub.name)
        info.size = pub.stat().st_size
        tar.addfile(info, io.BytesIO(pub.read_bytes()))
    _, record = mirror.add_publication(writer, verifier, pub, url="https://example.org/x", packed=tarred)
    assert record["sources"][0]["encoding"] == "tar+gzip" and record["sources"][0]["member"] == pub.name
    with tarfile.open(tarred, "w:gz") as tar:
        info = tarfile.TarInfo("another-name")
        info.size = pub.stat().st_size
        tar.addfile(info, io.BytesIO(pub.read_bytes()))
    with pytest.raises(MirrorProblem, match="does not unpack"):
        mirror.add_publication(writer, verifier, pub, url="https://example.org/x", packed=tarred)


def test_a_publication_with_a_base(setup, tmp_path):
    vlean, writer, verifier, _, _ = setup
    upper = tmp_path / "Upper.vlean.txt"
    upper.write_bytes(publication_bytes([("Top", A3)], before=EMPTY_ROOT, after=OTHER_ROOT, base=ROOT))
    root, record = mirror.add_publication(writer, verifier, upper)
    assert root == OTHER_ROOT and record["base"] == ROOT and record["sources"] == []


def test_claims_are_made_checked_and_recorded(setup, tmp_path, fake):
    vlean, writer, verifier, pub, _ = setup
    mirror.add_publication(writer, verifier, pub)
    opened = tmp_path / "opened.canned"
    opened.write_bytes(opened_bytes([A1, A2]))
    fake.on("open", write=str(opened), stdout={"result": "ok"})
    fake.on("verify", {"address": A1}, stdout=accepted(A1))
    fake.on("verify", {"address": A2}, exit=1, stdout={"result": "rejected"}, stderr="error: requested inductive member address requires --export")
    made = mirror.add_claims(writer, vlean, verifier, pub, ["Nat.add_comm", "Real.π_pos", "No.such", "Twice", "Nat.add_comm"], Axioms.standard(),
                             bases=["Base.vlean"])
    writer.commit("claims")
    assert made.root == ROOT and made.missing == ["No.such"] and made.ambiguous == ["Twice"]
    assert [(n, a) for n, a, _ in made.stored] == [("Nat.add_comm", A1)]
    assert made.refused == [("Real.π_pos", A2, "error: requested inductive member address requires --export")]
    call, = fake.calls("open")
    assert call["argv"][:4] == ["open", str(pub), f"address={A1}", f"address={A2}"] and call["argv"][-3:] == ["--base", "Base.vlean", "--json"]
    # what was stored is a padded claim with one opening, as wire.single_claim writes it
    index = open_index(str(tmp_path / "idx"))
    (candidate,), _ = index.claims_for(A1)
    data, _ = swarm.fetch(index.blobs, candidate.rec, "the claim")
    assert data == claim_bytes(A1) and data.index(PROOF) % wire.CHUNK == 0
    assert index.claims_for(A2) == ([], [])
    assert [(a, n) for a, n, _, _ in index.named()[0]] == [(A1, "Nat.add_comm")]
    assert made.stored[0][2]["chunks"] == len(swarm.split(data)[1])


def test_claims_only_from_the_empty_tree_and_a_recorded_publication(setup, tmp_path, fake):
    vlean, writer, verifier, pub, _ = setup
    with pytest.raises(MirrorProblem, match="add it first"):
        mirror.add_claims(writer, vlean, verifier, pub, ["Nat.add_comm"], Axioms.standard())
    upper = tmp_path / "Upper.vlean.txt"
    upper.write_bytes(publication_bytes([("Top", A3)], before=ROOT, after=OTHER_ROOT))
    with pytest.raises(MirrorProblem, match="conditional"):
        mirror.add_claims(writer, vlean, verifier, upper, ["Top"], Axioms.standard())
    mirror.add_publication(writer, verifier, pub)
    fake.on("open", exit=1, stdout="", stderr="error: unknown address")
    with pytest.raises(MirrorProblem, match="vlean open did not write a claim"):
        mirror.add_claims(writer, vlean, verifier, pub, ["Nat.add_comm"], Axioms.standard())
    assert mirror.add_claims(writer, vlean, verifier, pub, ["No.such"], Axioms.standard()).stored == []


def test_a_claim_file_is_recorded_byte_for_byte(setup, tmp_path, fake):
    vlean, writer, verifier, pub, keys = setup
    data = claim_bytes(A1, pad=False)
    path = tmp_path / "published.vclaim.txt"
    path.write_bytes(data)
    fake.on("verify", {"claim_sha256": swarm.sha256(data)}, stdout=accepted(A1))
    with pytest.raises(MirrorProblem, match="add it first"):
        mirror.add_claim_file(writer, vlean, verifier, path, Axioms.standard())
    mirror.add_publication(writer, verifier, pub)
    address, root, rec = mirror.add_claim_file(writer, vlean, verifier, path, Axioms.standard(), name="Nat.add_comm", probe=True)
    writer.commit("claim")
    assert (address, root) == (A1, ROOT) and rec["sha256"] == swarm.sha256(data) and rec["bytes"] == len(data)
    index = open_index(str(tmp_path / "idx"))
    assert index.keys_record(keys)["probe"] == {"address": A1, "ref": rec["ref"], "bytes": rec["bytes"], "sha256": rec["sha256"]}
    assert swarm.fetch(index.blobs, index.claims_for(A1)[0][0].rec, "x")[0] == data


def test_a_claim_file_the_verifier_does_not_accept_is_not_recorded(setup, tmp_path, fake):
    vlean, writer, verifier, pub, _ = setup
    mirror.add_publication(writer, verifier, pub)
    path = tmp_path / "c.txt"
    path.write_bytes(claim_bytes(A1))
    fake.on("verify", {"address": A1}, stdout=accepted(A1, conditional=True))
    with pytest.raises(MirrorProblem, match="conditional: true"):
        mirror.add_claim_file(writer, vlean, verifier, path, Axioms.standard())
    path.write_bytes(claim_bytes(A1, before=OTHER_ROOT))
    with pytest.raises(MirrorProblem, match="empty tree"):
        mirror.add_claim_file(writer, vlean, verifier, path, Axioms.standard())
    path.write_bytes(opened_bytes([A1, A2]))
    with pytest.raises(MirrorProblem, match="2 openings"):
        mirror.add_claim_file(writer, vlean, verifier, path, Axioms.standard())
    assert writer.claims_for(A1) == ([], [])


def built(setup, tmp_path, fake):
    vlean, writer, verifier, pub, keys = setup
    mirror.add_publication(writer, verifier, pub)
    opened = tmp_path / "opened.canned"
    opened.write_bytes(opened_bytes([A1, A2]))
    fake.on("open", write=str(opened)).on("verify", {"address": A1}, stdout=accepted(A1)).on("verify", {"address": A2}, stdout=accepted(A2))
    mirror.add_claims(writer, vlean, verifier, pub, ["Nat.add_comm", "Real.π_pos"], Axioms.standard())
    writer.commit("built")
    return open_index(str(tmp_path / "idx"))


def test_the_plan_counts_shared_chunks_once(setup, tmp_path, fake):
    index = built(setup, tmp_path, fake)
    plan = mirror.plan_push(index)
    assert plan.root == index.root
    assert sorted(what for what, _ in plan.objects.values()) == ["claim", "claim", "the claim_names table", "the claims table"]
    one = swarm.split(claim_bytes(A1))[1]
    two = swarm.split(claim_bytes(A2))[1]
    assert len(one & two) >= len(swarm.split(PROOF)[1]) - 1 > 0              # the proof's chunks are common to both claims
    assert len(plan.chunks) == len(one | two) + 2                             # and each small table is one chunk
    assert len(plan.chunks) < len(one) + len(two) + 2
    assert plan.head and plan.head_stamps == 3 * len(plan.head)              # blobs of one chunk go at level 1: three stamps
    assert plan.stamps == len(plan.chunks) + plan.head_stamps + 1
    assert plan.bytes == sum(n for _, n in plan.objects.values())


def test_a_damaged_directory_is_not_pushed(setup, tmp_path, fake):
    index = built(setup, tmp_path, fake)
    (candidate,), _ = index.claims_for(A1)
    (tmp_path / "idx" / "objects" / candidate.rec["ref"]).write_bytes(b"x" * candidate.rec["bytes"])
    with pytest.raises(MirrorProblem, match="damaged"):
        mirror.plan_push(index)


def test_bucket_fit():
    buckets = {"depth": 18, "bucketDepth": 16, "buckets": [{"bucketID": 0x1111, "collisions": 3}, {"bucketID": 5, "collisions": 1}]}
    chunks = {"1111" + "00" * 30, "1111" + "ff" * 30, "2222" + "00" * 30}
    assert mirror.bucket_fit(chunks, buckets) == (5, 4)                       # 3 there already and 2 more: one too many for 4 slots
    assert mirror.bucket_fit({"2222" + "00" * 30}, buckets) == (3, 4)
    assert mirror.bucket_fit(set(), {"depth": 17, "bucketDepth": 16, "buckets": []}) == (0, 2)


def test_push_sends_every_object_once_and_then_the_head(setup, tmp_path, fake, monkeypatch):
    """The order of a push, with the libraries replaced. tests/test_push.py runs the real ones against a stand-in node."""
    import recordstore
    index = built(setup, tmp_path, fake)
    plan = mirror.plan_push(index)
    key = "0x" + "A1" * 32
    sent = []

    def upload(data, url, batch):
        assert (url, batch) == ("http://node", "the-batch")
        sent.append(("file", swarm.split(data)[0]))
        return sent[-1][1]

    class Bee:
        batch = "the-batch"

        def __init__(self, url, batch):
            assert (url, batch) == ("http://node", "auto")

        def put(self, data):
            sent.append(("head", swarm.split(data)[0]))
            return sent[-1][1]

    class Pointer:
        owner = "ab" * 20

        def __init__(self, url, topic, signer, postage_batch_id):
            sent.append(("pointer", url, topic, signer, postage_batch_id))

        def set(self, root):
            sent.append(("feed", root))

    monkeypatch.setattr(swarm, "upload", upload)
    monkeypatch.setattr(recordstore, "BeeBytesStore", Bee)
    monkeypatch.setattr(recordstore, "SwarmFeedPointer", Pointer)
    said = []
    owner = mirror.push(index, plan, "http://node", key, "a/topic", say=said.append)
    assert owner == "ab" * 20
    assert sent[0] == ("pointer", "http://node", "a/topic", "a1" * 32, "the-batch")       # the key and the batch first
    kinds = [item[0] for item in sent[1:]]
    assert kinds == ["file"] * len(plan.objects) + ["head"] * len(plan.head) + ["feed"]    # the feed is moved last
    assert sorted(ref for kind, ref in sent[1:] if kind == "file") == sorted(plan.objects)
    assert sorted(ref for kind, ref in sent[1:] if kind == "head") == sorted(ref for ref, _ in plan.head)
    assert sent[-1] == ("feed", plan.root)
    assert "a1" * 32 not in " ".join(said).lower()

    del sent[:]
    monkeypatch.setattr(swarm, "upload", lambda data, url, batch: "00" * 32)
    with pytest.raises(MirrorProblem, match="went up as") as stopped:
        mirror.push(index, plan, "http://node", key)
    assert "after 0 of 4 files" in str(stopped.value) and "the feed was not moved" in str(stopped.value)
    assert [item[0] for item in sent] == ["pointer"]

    class Leaky(Pointer):
        def set(self, root):
            raise RuntimeError(f"could not sign with {key}, that is {key[2:].lower()}")

    monkeypatch.setattr(swarm, "upload", upload)
    monkeypatch.setattr(recordstore, "SwarmFeedPointer", Leaky)
    with pytest.raises(MirrorProblem, match="could not sign with <the key>, that is <the key>"):
        mirror.push(index, plan, "http://node", key)
