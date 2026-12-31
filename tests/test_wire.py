"""wire.py: reading and writing the line format. Hand-written files, no VLean artefacts."""

import hashlib
import json

import pytest

from conftest import A1, A2, OTHER_ROOT, PROOF, ROOT, STANDARD, claim_bytes, header, opening
from quoderat import wire
from quoderat.vlean import EMPTY_ROOT


def test_read_claim():
    claim = wire.read_claim(claim_bytes(A1, pad=False))
    assert claim.kind == "claim" and claim.before == EMPTY_ROOT and claim.after == ROOT
    assert claim.addresses() == [A1]
    assert claim.axioms_of(claim.openings[0]) == STANDARD
    assert claim.proof_line == PROOF


@pytest.mark.parametrize("data, said", [
    (b"", "header"),
    (b"not json\n" + wire.dumps(opening(A1)) + PROOF, "not JSON"),
    (wire.dumps(opening(A1)) + wire.dumps(opening(A1)) + PROOF, "not a header"),
    (wire.dumps(header()) + wire.dumps({"k": "set", "id": 0, "axioms": []}) + PROOF, "no opening"),
    (wire.dumps(header()) + wire.dumps(opening(A1)) + wire.dumps(opening(A2)), "not the proof"),
    (wire.dumps(header()) + wire.dumps({"k": "leaf", "name": "x"}) + PROOF, "leaf record in a claim"),
    (wire.dumps(header()) + b"[1,2]\n" + PROOF, "not a record"),
    (wire.dumps(header()) + wire.dumps({"k": "opening"}) + PROOF, "without an address"),
])
def test_read_claim_refuses(data, said):
    with pytest.raises(wire.WireError, match=said):
        wire.read_claim(data)


def test_a_missing_set_is_an_error_not_a_crash():
    claim = wire.read_claim(wire.dumps(header()) + wire.dumps(opening(A1, set_id=4)) + PROOF)
    with pytest.raises(wire.WireError, match="set"):
        claim.axioms_of(claim.openings[0])


def test_single_claim_plain_is_the_parts_in_order():
    head = wire.dumps(header())
    data = wire.single_claim(head, ["aa" * 32], opening(A1, set_id=7), PROOF, pad_to=None)
    assert data == head + wire.dumps({"k": "set", "id": 0, "axioms": ["aa" * 32]}) + wire.dumps(opening(A1, set_id=0)) + PROOF


@pytest.mark.parametrize("steps", [0, 1, 20, 60, 200])
def test_padding_puts_the_proof_on_a_chunk_boundary(steps):
    data = wire.single_claim(wire.dumps(header()), STANDARD, opening(A1, steps=steps), PROOF)
    at = data.index(PROOF)
    assert at % wire.CHUNK == 0 and at > 0
    # the padding is JSON whitespace inside the opening: the record itself is unchanged
    claim = wire.read_claim(data)
    assert claim.openings == [opening(A1, steps=steps)]
    assert data[:at].endswith(b" }\n") or (at - len(wire.dumps(header()))) % wire.CHUNK == 0


def test_padded_claims_of_one_publication_share_their_proof_chunks():
    one, two = claim_bytes(A1), claim_bytes(A2)
    assert one != two
    assert one[one.index(PROOF):] == two[two.index(PROOF):]
    assert one.index(PROOF) == two.index(PROOF) == wire.CHUNK


def test_split_claim_gives_one_claim_for_each_opening():
    many = (wire.dumps(header()) + wire.dumps({"k": "set", "id": 0, "axioms": []}) + wire.dumps({"k": "set", "id": 1, "axioms": STANDARD})
            + wire.dumps(opening(A1, set_id=1)) + wire.dumps(opening(A2, set_id=0)) + PROOF)
    out = wire.split_claim(many, pad_to=None)
    assert set(out) == {A1, A2}
    first, second = wire.read_claim(out[A1]), wire.read_claim(out[A2])
    assert first.addresses() == [A1] and first.sets == {0: STANDARD} and first.openings[0]["set"] == 0
    assert second.addresses() == [A2] and second.sets == {0: []}
    assert first.header_line == wire.dumps(header()) and first.proof_line == PROOF
    # the same as writing the claim for one opening directly
    assert out[A1] == wire.single_claim(wire.dumps(header()), STANDARD, opening(A1), PROOF, pad_to=None)


def publication_lines(base=None) -> list:
    leaf = lambda name, address: {"k": "leaf", "name": name, "address": address, "info": address[::-1],      # noqa: E731
                                  "decl": [[50, [], []], [7, [], []]], "set": 0}
    lines = [wire.dumps(header("publication")), wire.dumps({"k": "set", "id": 0, "axioms": STANDARD}),
             wire.dumps(leaf("Nat.add_comm", A1)), wire.dumps(leaf("Real.π_pos", A2)), wire.dumps({"k": "node"})]
    if base:
        lines += [wire.dumps({"k": "base", "root": base}), wire.dumps({"k": "node"})]
    # a leaf written with other spacing: whitespace and field order are free in this format
    lines += [json.dumps(leaf("Nat.add_comm", "44" * 32)).encode() + b"\n", wire.dumps({"k": "node"}), wire.dumps({"k": "empty"}),
              wire.dumps({"k": "node"}), PROOF]
    return lines


def test_scan_publication(tmp_path):
    path = tmp_path / "pub.txt"
    data = b"".join(publication_lines(base=OTHER_ROOT))
    path.write_bytes(data)
    pub = wire.scan_publication(path, ["Nat.add_comm", "Real.π_pos", "No.such"])
    assert pub.header["after"] == ROOT and pub.base == OTHER_ROOT
    assert pub.leaves == 3
    assert pub.bytes == len(data) and pub.sha256 == hashlib.sha256(data).hexdigest()
    assert pub.found == {"Nat.add_comm": [A1, "44" * 32], "Real.π_pos": [A2]}
    assert wire.scan_publication(path).found == {}


def test_scan_publication_wants_a_publication(tmp_path):
    path = tmp_path / "claim.txt"
    path.write_bytes(claim_bytes())
    with pytest.raises(wire.WireError, match="not a publication"):
        wire.scan_publication(path)
    path.write_bytes(b"")
    with pytest.raises(wire.WireError):
        wire.scan_publication(path)
