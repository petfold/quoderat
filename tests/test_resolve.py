"""resolve.py: from a selector to a report, with a stand-in verifier and an index in a directory.

The controls of THREATS T1 to T4 are here, each named. What they share: whatever the index, the store or
the verifier's output says, `accepted` is printed only for an unconditional acceptance.
"""

import json
import re

import pytest

from conftest import A1, A2, A3, COMMIT, OTHER_KEYS, OTHER_ROOT, ROOT, STANDARD, FakeVlean, accepted, claim_bytes, publication_bytes
from quoderat import index as ix
from quoderat import pull, swarm
from quoderat.index import open_index
from quoderat.resolve import NOT_A_VERDICT, Axioms, Request, Resolver, Usage
from quoderat.vlean import EMPTY_ROOT, Vlean

NAME = "Nat.add_comm"
CLAIM, OTHER, PROBE = claim_bytes(A1), claim_bytes(A2), claim_bytes(A3)
SORRY = "3e" * 32


class World:
    """An index in a directory, a stand-in verifier, and a resolver over both."""

    def __init__(self, tmp_path, fake: FakeVlean, local_keys=True, pub_keys=None, probe=True, claims=None, origin=None):
        self.fake, self.dir = fake, tmp_path / "idx"
        self.keys = fake.checkout() if local_keys else "0f" * 32
        self.pub_keys = pub_keys or self.keys
        self.writer = open_index(str(self.dir), writable=True)
        self.writer.put_keys(self.pub_keys, COMMIT)
        self.writer.put_publication(ROOT, {"before": EMPTY_ROOT, "base": None, "keys": self.pub_keys, "wire": 1, "hash": 6, "decls": 3,
                                           "sources": [], "origin": origin or {"lean": "4.36.0", "mathlib": "v4.36.0"}})
        self.recs = self.writer.add_claims(ROOT, {A1: (CLAIM, NAME)} if claims is None else claims)
        if probe:
            rec = self.writer.add_claims(ROOT, {A3: (PROBE, None)})[A3]
            self.writer.set_probe(self.pub_keys, A3, rec)
        self.writer.commit("test")
        self.vlean = Vlean(str(fake.binary), timeout=20, build_timeout=20)
        self.reopen()

    def reopen(self):
        """A resolver reads the head once, as one run of the command does. After a change to the index, start another."""
        self.resolver = Resolver(self.vlean, lambda counted: open_index(str(self.dir), counted=counted), url="http://127.0.0.1:9")

    def check(self, selector, axioms=None, **kw):
        return self.resolver.check(Request(selector, Axioms.standard() if axioms is None else axioms, **kw))

    def accepts(self, data=CLAIM, address=A1, **changes):
        self.fake.on("verify", {"claim_sha256": swarm.sha256(data), "any_axioms": False}, stdout=accepted(address, **changes))
        return self

    def rejects(self, data=CLAIM, reason="error: opening path does not reach the root"):
        self.fake.on("verify", {"claim_sha256": swarm.sha256(data), "any_axioms": False}, exit=1, stdout={"result": "rejected"}, stderr=reason)
        return self

    def probe_accepted(self, yes=True):
        if yes:
            self.fake.on("verify", {"claim_sha256": swarm.sha256(PROBE), "any_axioms": True}, stdout=accepted(A3))
        else:
            self.fake.on("verify", {"any_axioms": True}, exit=1, stdout={"result": "rejected"}, stderr="error: root key pair at 1")
        return self


@pytest.fixture
def world(tmp_path, fake):
    return World(tmp_path, fake)


# ---------------------------------------------------------------- acceptance, and what is printed

def test_accepted_by_address(world):
    r = world.accepts().check(f"address={A1}")
    assert (r.result, r.exit_code, r.provenance) == ("accepted", 0, "given")
    text = r.text().splitlines()
    assert text[0] == f"accepted     {A1}"
    assert text[1] == "statement    none: address given by you"
    assert all(a in text[2] for a in STANDARD) and "Classical.choice" in text[2] and "(allowed: the standard three)" in text[2]
    assert text[3] == f"root         {ROOT}, from the empty tree {EMPTY_ROOT}"
    assert world.keys in text[4]
    assert f"bzz://{world.recs[A1]['ref']}" in text[5] and f"{len(CLAIM):,} bytes" in text[5] and swarm.sha256(CLAIM) in text[5]
    assert text[6].startswith("fetched      ")
    d = r.as_dict()
    assert d["result"] == "accepted" and d["address"] == A1 and d["before"] == EMPTY_ROOT and d["after"] == ROOT
    assert d["keys"] == world.keys and d["claim"]["sha256"] == swarm.sha256(CLAIM) and d["fetched"]["bytes"] > len(CLAIM)
    assert [a["address"] for a in d["axioms"]] == STANDARD and json.dumps(d)
    assert len(d["commands"]) == 1 and " verify " in d["commands"][0]


def test_never_the_words_true_or_proved(world):
    text = world.accepts().check(f"address={A1}").text().lower()
    assert not re.search(r"\b(true|proved|proven)\b", text)


def test_an_axiom_flag_is_required(world):
    with pytest.raises(Usage, match="which axioms"):
        world.resolver.check(Request(f"address={A1}", None))


def test_no_axioms_allowed(world):
    world.accepts(axioms=[])
    r = world.check(f"address={A1}", Axioms.none())
    assert r.result == "accepted" and "axioms       none   (allowed: none)" in r.text()
    assert "--no-axioms" in world.fake.calls("verify")[0]["argv"]


def test_axioms_given_by_address(world):
    world.accepts(axioms=[STANDARD[0]])
    r = world.check(f"address={A1}", Axioms.given([STANDARD[0]]))
    assert r.result == "accepted" and "(allowed: 1 given by address)" in r.text()
    with pytest.raises(Usage):
        Axioms.given(["propext"])


# ---------------------------------------------------------------- T1: the index points a name at the wrong declaration

def test_by_name_alone_the_report_does_not_carry_the_name(world):
    """T1. The name comes from the index, so the first line shows the address without it and the statement line says why."""
    r = world.accepts().check(NAME)
    assert r.result == "accepted" and r.provenance == "index"
    first, statement = r.text().splitlines()[:2]
    assert first == f"accepted     {A1}" and NAME not in first
    assert statement == f"statement    none: the index gave this address for the name {NAME}; not checked against a statement"
    assert r.as_dict()["name"] is None


def test_T1_a_poisoned_name_cannot_borrow_the_users_statement(tmp_path, fake):
    """T1. The index says the name is another, easy declaration (A2). With a statement, the address is computed from the
    user's own project (A1), so the index's word for the name is never used."""
    w = World(tmp_path, fake, claims={A2: (OTHER, NAME)})                     # the only claim under that name is for A2
    fake.on("hash", {"name": NAME}, stdout={"kind": "theorem", "address": A1, "info": "9" * 64, "axioms": [SORRY], "core": "8" * 64})
    r = w.accepts(OTHER, A2).check(NAME, module="Challenge", project=str(tmp_path))
    assert r.result == "no result" and "accepted" not in r.text()
    assert r.reason[0] == f"no claim for {A1}, the address your build gives {NAME}"
    assert f"the name is published at {A2}, built from lean 4.36.0, mathlib v4.36.0" in r.reason
    assert fake.calls("comparator") == [] and fake.calls("verify") == []
    # by name alone the same index does lead to A2, and the report says the name is only the index's word
    r = w.check(NAME)
    assert r.result == "accepted" and r.address == A2 and NAME not in r.text().splitlines()[0]


def test_T1_a_claim_for_another_address_never_reaches_the_comparator(tmp_path, fake):
    """T1 and D15. The index files another declaration's claim under the address of the user's statement."""
    w = World(tmp_path, fake)
    pub = w.writer.records.get(ix.PUB + ROOT)
    lie = ix.claims_table([(A1, swarm.record_of(OTHER))])                     # the row for A1 leads to a claim that opens A2
    w.writer.blobs.put(OTHER)
    pub["tables"]["claims"] = dict(w.writer.blobs.put(lie), rows=1)
    w.writer.records.put(ix.PUB + ROOT, pub)
    w.writer.commit("poisoned")
    fake.on("hash", stdout={"kind": "theorem", "address": A1, "info": "9" * 64})
    fake.on("comparator", stdout={"result": "accepted"}).on("verify", stdout=accepted(A2))
    for r in (w.check(NAME, module="Challenge", project=str(tmp_path)), w.check(f"address={A1}")):
        assert r.result == "no result" and "accepted" not in r.text()
        assert "the claim does not open this address" in r.reason[0]
    assert fake.calls("comparator") == [] and fake.calls("verify") == []


def test_a_name_with_two_addresses_is_listed_not_chosen(tmp_path, fake):
    w = World(tmp_path, fake, claims={A1: (CLAIM, NAME), A2: (OTHER, NAME)})
    r = w.accepts().check(NAME)
    assert r.result == "no result" and r.reason[0].startswith(f"the index has 2 declarations named {NAME}")
    assert any(A1 in line for line in r.reason[1:]) and any(A2 in line for line in r.reason[1:])
    assert fake.calls() == []


# ---------------------------------------------------------------- with a statement (D15)

def with_statement(w, tmp_path, comparator=None, **hashed):
    w.fake.on("hash", {"name": NAME}, stdout=dict({"kind": "theorem", "address": A1, "info": "9" * 64, "axioms": [SORRY], "core": "8" * 64}, **hashed))
    w.fake.on("comparator", **(comparator or {"stdout": {"result": "accepted"}}))
    return w.check(NAME, module="Challenge", project=str(tmp_path))


def test_with_a_statement_the_comparator_gives_the_verdict(world, tmp_path):
    r = with_statement(world.accepts(), tmp_path)
    assert r.result == "accepted" and r.provenance == "computed"
    first, statement = r.text().splitlines()[:2]
    assert first == f"accepted     {A1}   {NAME}"                               # the user's own name for their own statement
    assert statement == f"statement    {NAME} in module Challenge of the project in {tmp_path}, compared by vlean comparator"
    order = [c["argv"][0] for c in world.fake.calls()]
    assert order == ["hash", "comparator", "verify"]                           # hash first: a failed build must not read as a rejection
    comparator = world.fake.calls("comparator")[0]
    assert comparator["cwd"] == str(tmp_path)
    assert comparator["config"] == {"challenge_module": "Challenge", "solution_module": "Solution", "theorem_names": [NAME],
                                    "permitted_axioms": ["propext", "Classical.choice", "Quot.sound"]}
    verify = world.fake.calls("verify")[0]["argv"]
    assert "--allow-any-axioms" not in verify and SORRY not in verify           # the placeholder's axioms are never allowed


def test_with_an_export_nothing_is_built(world, tmp_path):
    world.accepts().fake.on("hash", stdout={"kind": "theorem", "address": A1, "info": "9" * 64}).on("comparator", stdout={"result": "accepted"})
    r = world.check(NAME, export="mine.ndjson")
    assert r.result == "accepted" and "in the export mine.ndjson, compared by vlean comparator" in r.statement
    assert world.fake.calls("hash")[0]["argv"] == ["hash", NAME, "--export", "mine.ndjson", "--json"]
    assert "--challenge-from-export" in world.fake.calls("comparator")[0]["argv"]


def test_a_statement_takes_axioms_by_name(world, tmp_path):
    with pytest.raises(Usage, match="by name"):
        world.check(NAME, Axioms.given([STANDARD[0]]), module="Challenge")
    with pytest.raises(Usage, match="name"):
        world.check(f"address={A1}", module="Challenge")
    assert world.fake.calls() == []


def test_a_failed_build_is_no_result(world, tmp_path):
    world.fake.on("hash", exit=1, stdout="", stderr="error: lake build failed\n")
    r = world.check(NAME, module="Challenge", project=str(tmp_path))
    assert r.result == "no result" and "vlean hash gave no address" in r.reason[0] and "lake build failed" in r.reason[0]
    assert world.fake.calls("comparator") == []


def test_the_comparator_compares_theorems_only(world, tmp_path):
    r = with_statement(world, tmp_path, kind="definition")
    assert r.result == "no result" and "is a definition" in r.reason[0] and A1 in r.reason[1]
    assert world.fake.calls("comparator") == []


COMPARATOR_REJECTS = {"exit": 1, "stdout": {"result": "rejected"}, "stderr": "error: uses axiom outside permitted_axioms"}


def test_a_rejection_needs_the_comparator_and_verify_to_agree(world, tmp_path):
    """The comparator says `rejected` for a bad claim and for a statement or a list of axioms it cannot use. Only the first is one."""
    world.probe_accepted()
    world.rejects(reason="error: axiom outside allowlist")
    r = with_statement(world, tmp_path, comparator=COMPARATOR_REJECTS)
    assert (r.result, r.exit_code) == ("rejected", 1)
    assert r.reason == ["by vlean verify: error: axiom outside allowlist",
                        "and by vlean comparator: error: uses axiom outside permitted_axioms", NOT_A_VERDICT]
    assert r.text().splitlines()[0] == f"rejected     {A1}   {NAME}"


def test_a_comparator_rejection_that_verify_does_not_share_is_no_result(world, tmp_path):
    world.probe_accepted().accepts()
    r = with_statement(world, tmp_path, comparator={"exit": 1, "stdout": {"result": "rejected"},
                                                    "stderr": 'error: permitted axiom "propext": unknown accepted axiom'})
    assert (r.result, r.exit_code) == ("no result", 2)
    assert r.reason[0] == 'vlean comparator did not take the claim for your statement (exit 1): error: permitted axiom "propext": unknown accepted axiom'
    assert "does not reject it" in r.reason[1] and "not reported as a rejection of the claim" in r.reason[1]
    assert r.reason[2] == f"`quoderat check address={A1}` reports on the claim by its address alone"
    assert not [line for line in r.text().splitlines() if line.startswith(("accepted", "rejected"))]


def test_a_comparator_rejection_and_a_verifier_that_gives_no_answer(world, tmp_path):
    world.fake.on("verify", {"claim_sha256": swarm.sha256(CLAIM)}, exit=3, stdout="", stderr="error: internal")
    r = with_statement(world, tmp_path, comparator=COMPARATOR_REJECTS)
    assert (r.result, r.exit_code) == ("no result", 2) and "gave no rejection of it either (exit 3)" in r.reason[1]


def test_a_comparator_rejection_under_other_keys_is_no_result(world, tmp_path):
    world.rejects(reason="error: proof does not verify").probe_accepted(False)
    r = with_statement(world, tmp_path, comparator=COMPARATOR_REJECTS)
    assert (r.result, r.exit_code) == ("no result", 2) and r.reason[0].startswith("verifier keys do not match")


def test_a_comparator_that_cannot_start_is_no_result(world, tmp_path):
    r = with_statement(world, tmp_path, comparator={"exit": 2, "stdout": "", "stderr": "error: missing lake-manifest.json"})
    assert r.result == "no result" and "neither an acceptance nor a rejection (exit 2)" in r.reason[0]


def test_comparator_and_verify_must_both_accept(world, tmp_path):
    world.rejects(reason="error: axiom outside allowlist")
    r = with_statement(world, tmp_path)
    assert r.result == "no result" and "accepted" not in r.text().splitlines()[0]
    assert r.reason[0].startswith("vlean comparator and vlean verify disagree") and "axiom outside allowlist" in r.reason[0]


# ---------------------------------------------------------------- T2: a conditional claim passed off as a proof

@pytest.mark.parametrize("changes, said", [
    ({"conditional": True}, "conditional: true"),
    ({"initial": {"basis": "trusted"}}, 'initial.basis: "trusted"'),
    ({"assumed_axioms_missing_self": [A2]}, "assumed_axioms_missing_self"),
    ({"proven": [{"address": A1, "axioms": STANDARD, "premise": True}]}, "premise"),
    ({"proven": [{"address": A2, "axioms": STANDARD, "premise": False}]}, "not among those proven"),
    ({"proven": [{"address": A1, "axioms": STANDARD + [SORRY], "premise": False}]}, "axioms outside those allowed"),
])
def test_T2_exit_0_that_is_not_unconditional_is_never_printed_as_accepted(world, changes, said):
    r = world.accepts(**changes).check(f"address={A1}")
    assert (r.result, r.exit_code) == ("no result", 2)
    assert r.reason[0].startswith("not an unconditional proof: ") and said in r.reason[0]      # said on the same line
    assert "accepted" not in r.text()


def test_T2_a_claim_from_another_root_never_reaches_the_verifier(tmp_path, fake):
    conditional = claim_bytes(A1, before=OTHER_ROOT)
    w = World(tmp_path, fake, claims={A1: (conditional, NAME)})
    r = w.accepts(conditional).check(f"address={A1}")
    assert r.result == "no result" and "accepted" not in r.text()
    assert f"does not start from the empty tree: its before root is {OTHER_ROOT}" in r.reason[0]
    assert fake.calls() == [] or all("--initial" not in c["argv"] for c in fake.calls())
    assert fake.calls("verify") == []


# ---------------------------------------------------------------- T3: substituted or damaged files

def test_T3_bytes_that_do_not_match_their_record(world):
    stored = world.dir / "objects" / world.recs[A1]["ref"]
    for damage in (CLAIM[:100] + b"X" + CLAIM[101:], CLAIM + b"\n", CLAIM[:-1]):
        stored.write_bytes(damage)
        r = world.accepts().check(f"address={A1}")
        assert r.result == "no result" and "accepted" not in r.text()
    stored.unlink()
    r = world.check(f"address={A1}")
    assert r.result == "no result" and "fetch failed" in r.reason[0]
    assert world.fake.calls() == []


def test_T3_a_file_that_is_not_a_claim(tmp_path, fake):
    w = World(tmp_path, fake, claims={A1: (b"<html>not found</html>\n", NAME)})
    r = w.check(f"address={A1}")
    assert r.result == "no result" and "could not be read" in r.reason[0] and fake.calls() == []


# ---------------------------------------------------------------- T4: rejections, and verifiers with other keys

def test_a_rejection_is_reported_when_the_probe_is_accepted(world):
    r = world.rejects().probe_accepted().check(f"address={A1}")
    assert (r.result, r.exit_code) == ("rejected", 1)
    lines = r.text().splitlines()
    assert lines[0] == f"rejected     {A1}"
    assert lines[1].strip() == "by vlean verify: error: opening path does not reach the root" and lines[2].strip() == NOT_A_VERDICT
    assert [("--allow-any-axioms" in c["argv"]) for c in world.fake.calls("verify")] == [False, True]


def test_T4_a_rejection_with_the_probe_rejected_is_a_mismatch_of_keys(world):
    r = world.rejects(reason="error: root key pair at 1").probe_accepted(False).check(f"address={A1}")
    assert (r.result, r.exit_code) == ("no result", 2) and "rejected     " not in r.text()
    assert r.reason[0] == f"verifier keys do not match: this verifier also rejects the probe claim recorded for keys {world.keys}"
    assert r.reason[1] == f"build vlean at commit {COMMIT} to check claims made under those keys"


def test_T4_a_rejection_without_a_probe_is_no_result(tmp_path, fake):
    r = World(tmp_path, fake, probe=False).rejects().check(f"address={A1}")
    assert r.result == "no result" and "no probe claim" in " ".join(r.reason)


def test_T4_keys_known_to_differ_stop_before_the_verifier(tmp_path, fake):
    w = World(tmp_path, fake, pub_keys=OTHER_KEYS)
    r = w.accepts().check(f"address={A1}")
    assert r.result == "no result"
    assert r.reason[0] == f"verifier keys do not match: a claim for {A1} is recorded under keys {OTHER_KEYS}"
    assert w.keys in r.reason[1] and COMMIT in r.reason[1]
    assert fake.calls() == []


def test_a_verifier_with_no_name_reports_the_indexs_keys_as_such(tmp_path, fake):
    w = World(tmp_path, fake, local_keys=False)
    r = w.accepts().check(f"address={A1}")
    assert r.result == "accepted"
    assert "not known on this machine" in r.verifier and f"the index records the claim under keys {w.pub_keys}" in r.verifier


def test_an_inductive_type_needs_the_users_export(world):
    r = world.rejects(reason="error: requested inductive member address requires --export").check(f"address={A1}")
    assert r.result == "no result" and "needs your export" in r.reason[0]


def test_a_verifier_that_is_missing_or_hangs(world, tmp_path):
    world.fake.on("verify", sleep=5, stdout=accepted(A1))
    world.vlean.timeout = 0.5
    r = world.check(f"address={A1}")
    assert r.result == "no result" and "did not finish" in r.reason[0]
    resolver = Resolver(Vlean(str(tmp_path / "gone")), lambda counted: open_index(str(world.dir)))
    r = resolver.check(Request(f"address={A1}", Axioms.standard()))
    assert r.result == "no result" and "missing" in r.reason[0]


def test_an_answer_that_is_neither(world):
    world.fake.on("verify", exit=101, stdout="", stderr="thread 'main' panicked")
    r = world.check(f"address={A1}")
    assert r.result == "no result" and "neither an acceptance nor a rejection (exit 101)" in r.reason[0]


# ---------------------------------------------------------------- a miss is not a verdict (T15)

def test_a_miss_by_address(world):
    r = world.check(f"address={A2}")
    assert (r.result, r.exit_code) == ("no result", 2)
    assert r.reason == [f"no claim for {A2} in the index", "a miss is not a verdict on any statement"]
    r = world.check("No.such.name")
    assert r.result == "no result" and "a miss is not a verdict" in r.reason[-1]


def test_T15_a_miss_with_a_statement_says_where_the_name_is_published(world, tmp_path):
    (tmp_path / "lean-toolchain").write_text("leanprover/lean4:v4.37.1\n")
    (tmp_path / "lake-manifest.json").write_text(json.dumps({"packages": [{"name": "mathlib", "inputRev": "v4.37.1", "rev": "58f6e1ab"}]}))
    r = with_statement(world, tmp_path, address=A2)                          # this build gives the statement another address
    assert r.result == "no result"
    assert r.reason == [
        f"no claim for {A2}, the address your build gives {NAME}",
        f"the name is published at {A1}, built from lean 4.36.0, mathlib v4.36.0",
        "your project pins lean 4.37.1, mathlib v4.37.1",
        "an address covers every definition under the statement; rebuild at the published revisions to compare",
        "a miss is not a verdict on the statement",
    ]
    assert world.fake.calls("comparator") == []                              # never run on a claim for another address


def test_no_index_named(fake):
    r = Resolver(Vlean(str(fake.binary))).check(Request(NAME, Axioms.standard()))
    assert r.result == "no result" and "no index named" in r.reason[0]


# ---------------------------------------------------------------- a claim given by the user

def test_a_claim_file_given_by_the_user(world, tmp_path):
    path = tmp_path / "mine.vclaim"
    path.write_bytes(CLAIM)
    r = world.accepts().check(f"address={A1}", claim=str(path))
    assert r.result == "accepted" and f"file {path}" in r.text() and "(given by you)" in r.text()
    assert world.check(f"address={A2}", claim=str(path)).reason == ["the claim does not open this address"]
    with pytest.raises(Usage, match="address=H or a statement"):
        world.check(NAME, claim=str(path))
    r = world.check(f"address={A1}", claim=str(tmp_path / "absent.vclaim"))
    assert r.result == "no result" and "could not be read" in r.reason[0]


def test_a_given_claim_that_is_rejected_cannot_be_sorted(world, tmp_path):
    path = tmp_path / "mine.vclaim"
    path.write_bytes(CLAIM)
    r = world.rejects().probe_accepted().check(f"address={A1}", claim=str(path))
    assert r.result == "no result" and "vlean verify rejected the claim file" in r.reason[0] and "no record" in r.reason[1]


def test_the_claim_command_resolves_without_verifying(world):
    loc, found = world.resolver.claim(Request(NAME))
    assert (loc.address, loc.provenance) == (A1, "index") and found.data == CLAIM and found.ref == world.recs[A1]["ref"]
    assert world.fake.calls() == []


def test_selectors(world):
    for bad in ("core=" + A1, "address=123", "address=" + "zz" * 32):
        with pytest.raises(Usage):
            world.check(bad)
    assert world.accepts().check("address=" + A1.upper()).result == "accepted"


# ---------------------------------------------------------------- a publication in the cache: open on demand

PUBLICATION = publication_bytes([(NAME, A1), ("Real.π_pos", A2), ("Twice", A2), ("Twice", A3)])


def cached(w, data=PUBLICATION, root=ROOT, **changes):
    """Put a publication in the local cache and make the index's record name its length and SHA-256."""
    path = pull.cached_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    pub = dict(w.writer.records.get(ix.PUB + root), plain={"bytes": len(PUBLICATION), "sha256": swarm.sha256(PUBLICATION)}, **changes)
    w.writer.records.put(ix.PUB + root, pub)
    w.writer.commit("cached")
    w.reopen()
    return path


def opens(w, tmp_path, data=OTHER):
    canned = tmp_path / "opened.canned"
    canned.write_bytes(data)
    w.fake.on("open", write=str(canned), stdout={"result": "ok"})


def test_a_claim_is_opened_from_a_cached_publication(world, tmp_path):
    path = cached(world)
    opens(world, tmp_path)
    r = world.accepts(OTHER, A2).check(f"address={A2}")
    assert r.result == "accepted" and r.after == ROOT
    assert f"claim        not stored anywhere   {len(OTHER):,} bytes   sha256 {swarm.sha256(OTHER)}   " \
           f"(opened on this machine from the cached publication {ROOT})" in r.text()
    call, = world.fake.calls("open")
    assert call["argv"][:3] == ["open", str(path), f"address={A2}"] and call["argv"][-1] == "--json" and "--base" not in call["argv"]
    assert [c["argv"][0] for c in world.fake.calls()] == ["open", "verify"]
    assert r.as_dict()["claim"]["ref"] is None


def test_a_stored_claim_is_used_before_the_cache(world, tmp_path):
    cached(world)
    opens(world, tmp_path)
    r = world.accepts().check(f"address={A1}")
    assert r.result == "accepted" and "stored claim" in r.text() and world.fake.calls("open") == []


def test_a_cached_publication_is_hashed_before_every_use(world, tmp_path):
    cached(world, PUBLICATION[:-2] + b"X\n")
    opens(world, tmp_path)
    r = world.accepts(OTHER, A2).check(f"address={A2}")
    assert r.result == "no result" and f"the cached publication {ROOT} does not match its record: pull it again" in r.reason
    assert world.fake.calls() == []


def test_an_address_the_cached_publication_does_not_have(world, tmp_path):
    cached(world)
    world.fake.on("open", exit=1, stdout="", stderr="error: no leaf matches address=…")
    r = world.check(f"address={A2}")
    assert r.result == "no result"
    assert r.reason == [f"vlean open made no claim for this address from the cached publication {ROOT}: error: no leaf matches address=…",
                        f"no claim for {A2} in the index", "a miss is not a verdict on any statement"]


def test_a_claim_opened_for_another_address_is_not_used(world, tmp_path):
    cached(world)
    opens(world, tmp_path, CLAIM)                                           # vlean open hands back a claim for A1
    r = world.accepts(CLAIM, A1).check(f"address={A2}")
    assert r.result == "no result" and "cannot be used: the claim does not open this address" in r.reason[0]
    assert world.fake.calls("verify") == []


def test_never_opened_from_a_conditional_publication_or_under_other_keys(tmp_path, fake):
    w = World(tmp_path, fake)
    cached(w, before=OTHER_ROOT)                                            # D14
    opens(w, tmp_path)
    assert w.check(f"address={A2}").result == "no result" and fake.calls() == []
    cached(w, before=EMPTY_ROOT, keys=OTHER_KEYS)
    r = w.check(f"address={A2}")
    assert r.result == "no result" and f"the cached publication {ROOT} is recorded under other verifier keys, {OTHER_KEYS}" in r.reason
    assert fake.calls() == []


def test_a_base_in_the_cache_is_named_to_vlean_open(world, tmp_path):
    cached(world, base=OTHER_ROOT)
    base = pull.cached_path(OTHER_ROOT)
    base.write_bytes(b"the base")
    opens(world, tmp_path)
    assert world.accepts(OTHER, A2).check(f"address={A2}").result == "accepted"
    argv = world.fake.calls("open")[0]["argv"]
    assert argv[argv.index("--base") + 1] == str(base)


def test_a_rejected_opened_claim_follows_the_probe_rule(world, tmp_path):
    cached(world)
    opens(world, tmp_path)
    r = world.rejects(OTHER).probe_accepted().check(f"address={A2}")
    assert r.result == "rejected" and r.reason[1] == NOT_A_VERDICT


def test_a_name_is_looked_for_in_the_cached_publication(world, tmp_path):
    cached(world)
    opens(world, tmp_path)
    r = world.accepts(OTHER, A2).check("Real.π_pos")
    assert r.result == "accepted" and r.address == A2 and r.provenance == "index"
    first, statement = r.text().splitlines()[:2]
    assert first == f"accepted     {A2}"                                    # the publisher's name is not on the first line
    assert statement == "statement    none: a publication in your cache gave this address for the name Real.π_pos; not checked against a statement"
    r = world.check("Twice")
    assert r.result == "no result" and r.reason[0].startswith("a publication in your cache has 2 declarations named Twice")
    assert world.check("Absent").reason[0] == ("the index names no claim for a declaration called Absent, "
                                               "and no declaration of that name is in the 1 publication in your cache")


def test_a_miss_says_which_publications_were_not_looked_in(tmp_path, fake):
    w = World(tmp_path, fake)
    pub = dict(w.writer.records.get(ix.PUB + ROOT),
               sources=[{"url": "https://example.org/Lib.vlean.gz", "bytes": 1, "sha256": "0" * 64, "encoding": "gzip"}])
    w.writer.records.put(ix.PUB + ROOT, pub)
    w.writer.commit("with a source")
    w.reopen()
    hint = f"not looked for among the 3 declarations of the publication {ROOT}: it is not in your cache, and `quoderat pull {ROOT}` fetches it"
    assert w.check(f"address={A2}").reason == [f"no claim for {A2} in the index", hint, "a miss is not a verdict on any statement"]
    assert w.check("Absent").reason == ["the index names no claim for a declaration called Absent", hint, "a miss is not a verdict on any statement"]
    cached(w)
    fake.on("open", exit=1, stdout="", stderr="error: no leaf")
    assert hint not in w.check(f"address={A2}").reason
