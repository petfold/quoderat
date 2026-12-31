"""Integration: the real `vlean` binary and the one claim that is on Swarm (D4).

These need QUODERAT_VLEAN and a Bee node or gateway that can serve the published
claim for `riemannHypothesis`, and skip without them. They read from Swarm and
upload nothing. The claim is named here by its reference, its address and its
SHA-256, which are facts; no byte of it is in the repository.

    QUODERAT_VLEAN=…/target/release/vlean QUODERAT_BEE_URL=https://api.gateway.ethswarm.org pytest tests/test_integration.py

The controls are those of THREATS T1 to T3, run with the verifier itself: what a
reader is shown when the index, the store or the claim is wrong.
"""

import json
import os
import shutil

import pytest

from quoderat import swarm, wire
from quoderat.cli import main
from quoderat.index import claims_table, open_index
from quoderat.index import PUB
from quoderat.vlean import EMPTY_ROOT, STANDARD_AXIOMS, Vlean

# Read when the module is loaded: a fixture clears the QUODERAT_ variables for every test.
VLEAN = os.environ.get("QUODERAT_VLEAN")
BEE = (os.environ.get("QUODERAT_BEE_URL") or os.environ.get("BEE_API_URL") or "http://localhost:1633").rstrip("/")

ADDRESS = "3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d"      # riemannHypothesis, in upstream's example
REF = "5d8022cb0c46889e1ae13c94d56bbfa42eda29782379c252a8005f7533545371"
SHA256 = "8313b829ed47024aeed228432bfbc2e58aae0002f7df0fdbe6bff27c106debb2"
BYTES = 446_898
ROOT = "51d792b50e7ea6965e4851446fc3a3353d0885122e46706f6a58ce9d27f3f020"
KEYS = "06617653cae39c22d6714e5bbeda75b37811c54cc6acead3c641b74635a5f476"         # the keys the claim was made under
COMMIT = "47a8e7ae6b3e16724cedfbb5407c5fa7fe36cf96"
OTHER = "4aba957b01df1c513ba777ab56e9f1a02af83576732dadfb20b28616364fb761"        # another declaration's address

pytestmark = pytest.mark.skipif(not (VLEAN and shutil.which(VLEAN)), reason="QUODERAT_VLEAN does not name a vlean binary")


@pytest.fixture(scope="module")
def claim() -> bytes:
    try:
        data = swarm.BeeBlobs(BEE, timeout=60).read(REF, cap=BYTES)
    except swarm.FetchError as e:
        pytest.skip(f"no node or gateway served the claim: {e}")
    assert len(data) == BYTES and swarm.sha256(data) == SHA256
    return data


def run(capsys, *argv) -> tuple:
    capsys.readouterr()
    code = main(list(argv) + ["--vlean", VLEAN, "--bee", BEE])
    return code, capsys.readouterr().out


class Mirror:
    """An index in a directory that holds the published claim, as `quoderat mirror` would record it."""

    def __init__(self, path, claim: bytes, stored: bytes | None = None, name="riemannHypothesis", address=ADDRESS):
        self.path = str(path)
        self.writer = open_index(self.path, writable=True)
        self.writer.put_keys(KEYS, COMMIT)
        self.writer.put_publication(ROOT, {"before": EMPTY_ROOT, "base": None, "keys": KEYS, "wire": 1, "hash": 6, "decls": 1,
                                           "sources": [], "origin": {"lean": "4.36.0", "mathlib": "v4.36.0"}})
        self.recs = self.writer.add_claims(ROOT, {address: (claim if stored is None else stored, name)})
        probe = self.writer.blobs.put(claim)
        self.writer.set_probe(KEYS, ADDRESS, probe)                # the probe is the claim as published, whatever else is stored
        self.writer.commit("integration")


def test_the_published_claim_by_its_reference(claim, capsys):
    code, out = run(capsys, "check", f"address={ADDRESS}", "--standard-axioms", "--claim", f"bzz://{REF}")
    lines = out.splitlines()
    assert code == 0 and lines[0] == f"accepted     {ADDRESS}"
    assert lines[1] == "statement    none: address given by you"
    assert all(f"{name} {address}" in lines[2] for address, name in STANDARD_AXIOMS.items())
    assert lines[3] == f"root         {ROOT}, from the empty tree {EMPTY_ROOT}"
    assert f"bzz://{REF}   446,898 bytes   sha256 {SHA256}" in lines[5]
    assert lines[6] == "fetched      1 request, 446,898 bytes"


def test_by_name_from_an_index(claim, capsys, tmp_path):
    m = Mirror(tmp_path / "idx", claim)
    code, out = run(capsys, "check", "riemannHypothesis", "--standard-axioms", "--index", m.path, "--json")
    report = json.loads(out)
    assert code == 0 and report["result"] == "accepted" and report["address"] == ADDRESS
    assert report["provenance"] == "index" and report["name"] is None and report["before"] == EMPTY_ROOT and report["after"] == ROOT
    assert report["claim"]["ref"] == REF and report["fetched"]["bytes"] < 1_000_000


def test_the_claim_command_writes_what_stock_vlean_accepts(claim, capsys, tmp_path):
    m = Mirror(tmp_path / "idx", claim)
    out_file = tmp_path / "x.vclaim"
    code, _ = run(capsys, "claim", "riemannHypothesis", "-o", str(out_file), "--index", m.path)
    assert code == 0 and out_file.read_bytes() == claim
    v = Vlean(VLEAN).verify(out_file, ADDRESS, list(STANDARD_AXIOMS))
    assert v.unconditional_for(ADDRESS, list(STANDARD_AXIOMS))


def test_a_padded_claim_made_from_its_parts_is_accepted(claim, capsys, tmp_path):
    """D9: the claim rewritten with one opening and padding before the proof, as the first set is stored."""
    padded = wire.split_claim(claim)[ADDRESS]
    assert padded != claim and padded.index(b'{"k":"proof"') % wire.CHUNK == 0
    m = Mirror(tmp_path / "idx", claim, stored=padded)
    code, out = run(capsys, "check", f"address={ADDRESS}", "--standard-axioms", "--index", m.path)
    assert code == 0 and out.startswith(f"accepted     {ADDRESS}\n") and f"sha256 {swarm.sha256(padded)}" in out


def test_T1_a_name_that_leads_elsewhere(claim, capsys, tmp_path):
    """The index calls this claim by an easier name. By name alone the verifier accepts it, as it must,
    and the report carries the address and not the name."""
    m = Mirror(tmp_path / "idx", claim, name="Nat.add_comm")
    code, out = run(capsys, "check", "Nat.add_comm", "--standard-axioms", "--index", m.path)
    first, statement = out.splitlines()[:2]
    assert code == 0 and first == f"accepted     {ADDRESS}"
    assert statement == "statement    none: the index gave this address for the name Nat.add_comm; not checked against a statement"


def test_T1_a_row_that_leads_to_another_declarations_claim(claim, capsys, tmp_path):
    """The index files this claim under another address. It is not handed to the verifier for that address."""
    m = Mirror(tmp_path / "idx", claim)
    pub = m.writer.records.get(PUB + ROOT)
    pub["tables"]["claims"] = dict(m.writer.blobs.put(claims_table([(OTHER, m.recs[ADDRESS])])), rows=1)
    m.writer.records.put(PUB + ROOT, pub)
    m.writer.commit("poisoned")
    code, out = run(capsys, "check", f"address={OTHER}", "--standard-axioms", "--index", m.path)
    assert code == 2 and "the claim does not open this address" in out and "accepted" not in out
    # and the verifier itself, asked for that address with this claim, rejects
    path = tmp_path / "c.vclaim"
    path.write_bytes(claim)
    v = Vlean(VLEAN).verify(path, OTHER, list(STANDARD_AXIOMS))
    assert v.rejected and "requested address missing" in v.reason


def test_T2_a_claim_from_another_root(claim, capsys, tmp_path):
    """Two layers: quoderat does not hand a conditional claim to the verifier, and the verifier refuses it anyway."""
    conditional = claim.replace(EMPTY_ROOT.encode(), b"084ec02d5f6f05d4519ba5ab1c796e6074e1bdc65bbf960f19fe5afa51875979", 1)
    assert conditional != claim and wire.read_claim(conditional).before != EMPTY_ROOT
    m = Mirror(tmp_path / "idx", claim, stored=conditional)
    code, out = run(capsys, "check", f"address={ADDRESS}", "--standard-axioms", "--index", m.path)
    assert code == 2 and "does not start from the empty tree" in out and "accepted" not in out
    path = tmp_path / "conditional.vclaim"
    path.write_bytes(conditional)
    code, out = run(capsys, "check", f"address={ADDRESS}", "--standard-axioms", "--claim", str(path))
    assert code == 2 and "does not start from the empty tree" in out
    v = Vlean(VLEAN).verify(path, ADDRESS, list(STANDARD_AXIOMS))
    assert not v.accepted and v.rejected and "initial" in v.reason


def test_T3_bytes_that_are_not_those_recorded(claim, capsys, tmp_path):
    m = Mirror(tmp_path / "idx", claim)
    stored = tmp_path / "idx" / "objects" / REF
    for damaged in (claim[:1000] + bytes([claim[1000] ^ 1]) + claim[1001:], claim + b"\n", claim[:-1]):
        stored.write_bytes(damaged)
        # the probe is the same object here, so restore nothing: the check never gets as far as the verifier
        code, out = run(capsys, "check", f"address={ADDRESS}", "--standard-axioms", "--index", m.path)
        assert code == 2 and out.startswith("no result    ") and "accepted" not in out and "rejected" not in out


def test_T3_a_damaged_claim_with_a_record_to_match_is_the_verifiers_to_reject(claim, capsys, tmp_path):
    """If the index itself records the damaged bytes, the checks pass and the verifier is what stops it.
    The probe, the claim as published, is accepted, so the report is `rejected` and not a mismatch of keys."""
    middle = len(claim) - 200_000
    damaged = claim[:middle] + bytes([claim[middle] ^ 1]) + claim[middle + 1:]
    m = Mirror(tmp_path / "idx", claim, stored=damaged)
    code, out = run(capsys, "check", f"address={ADDRESS}", "--standard-axioms", "--index", m.path)
    lines = out.splitlines()
    assert code == 1 and lines[0] == f"rejected     {ADDRESS}" and lines[1].strip().startswith("by vlean verify: ")
    assert lines[2].strip() == "this is the verifier's answer about this claim file, not about the statement"


def test_axioms_the_user_does_not_allow(claim, capsys, tmp_path):
    m = Mirror(tmp_path / "idx", claim)
    code, out = run(capsys, "check", f"address={ADDRESS}", "--no-axioms", "--index", m.path)
    assert code == 1 and out.startswith(f"rejected     {ADDRESS}\n") and "axiom outside allowlist" in out
    two = sorted(STANDARD_AXIOMS)[:2]
    code, out = run(capsys, "check", f"address={ADDRESS}", "--allow-axiom", two[0], "--allow-axiom", two[1], "--index", m.path)
    assert code == 1 and "axiom outside allowlist" in out


def test_a_miss_is_no_result(claim, capsys, tmp_path):
    m = Mirror(tmp_path / "idx", claim)
    code, out = run(capsys, "check", f"address={OTHER}", "--standard-axioms", "--index", m.path)
    assert code == 2 and out.splitlines() == [f"no result    no claim for {OTHER} in the index",
                                              "             a miss is not a verdict on any statement"]


def test_the_local_build_is_named_by_its_keys(claim):
    local = Vlean(VLEAN).identity()
    if local.keys is None:
        pytest.skip("this vlean does not sit in its checkout, so it has no name here")
    assert local.keys == KEYS, "this vlean was built with other keys than the published claim was made under"
