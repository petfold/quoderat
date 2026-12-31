"""vlean.py: how the binary is run, and the one definition of an unconditional acceptance."""

import pytest

from conftest import A1, A2, STANDARD, accepted
from quoderat.vlean import EMPTY_ROOT, STANDARD_AXIOMS, Run, Verdict, Vlean, VleanUnavailable, comparator_config


def verdict(stdout, exit=0, stderr="") -> Verdict:
    import json
    return Verdict.of(Run(["vlean"], None, exit, stdout if isinstance(stdout, str) else json.dumps(stdout), stderr))


def test_an_unconditional_acceptance():
    v = verdict(accepted(A1))
    assert v.accepted and v.unconditional_for(A1, STANDARD) and v.unconditional_for(A1, STANDARD_AXIOMS)
    assert v.before == EMPTY_ROOT and v.shortfall(A1, STANDARD) == ""


@pytest.mark.parametrize("changes, said", [
    ({"conditional": True}, "conditional: true"),
    ({"conditional": None}, "conditional: null"),
    ({"initial": {"basis": "trusted"}}, 'initial.basis: "trusted"'),
    ({"initial": {}}, "initial.basis: null"),
    ({"initial": "empty"}, "initial.basis: null"),
    ({"assumed_axioms_missing_self": [A2]}, "assumed_axioms_missing_self"),
    ({"assumed_axioms_missing_self": None}, "assumed_axioms_missing_self"),
    ({"proven": []}, "not among those proven"),
    ({"proven": [{"address": A2, "axioms": [], "premise": False}]}, "not among those proven"),
    ({"proven": [{"address": A1, "axioms": STANDARD, "premise": True}]}, "premise"),
    ({"proven": [{"address": A1, "axioms": STANDARD}]}, "premise"),
    ({"proven": [{"address": A1, "axioms": STANDARD + [A2], "premise": False}]}, "axioms outside those allowed: " + A2),
    ({"proven": [{"address": A1, "premise": False}]}, "no axiom list"),
    ({"proven": "all of them"}, "not among those proven"),
])
def test_anything_less_is_not_one(changes, said):
    """THREATS T2: exit 0 and `"result":"accepted"` are not enough."""
    v = verdict(accepted(A1, **changes))
    assert v.accepted and not v.unconditional_for(A1, STANDARD)
    assert said in v.shortfall(A1, STANDARD)


def test_no_axioms_allowed_means_none_used():
    assert verdict(accepted(A1, axioms=[])).unconditional_for(A1, [])
    assert not verdict(accepted(A1)).unconditional_for(A1, [])


@pytest.mark.parametrize("stdout, exit", [
    (accepted(A1), 1), (accepted(A1), 2), ({"result": "rejected"}, 0), ("", 0), ("not json", 0), ("[]", 0), ('"accepted"', 0),
    ({"result": "ACCEPTED"}, 0),
])
def test_only_exit_0_with_result_accepted_counts(stdout, exit):
    v = verdict(stdout, exit)
    assert not v.accepted and not v.unconditional_for(A1, STANDARD)


def test_a_rejection_is_exit_1_with_result_rejected():
    v = verdict({"result": "rejected"}, 1, "warning: something\nerror: root key pair at 1\n\n")
    assert v.rejected and not v.accepted and v.reason == "error: root key pair at 1"
    assert not verdict({"result": "rejected"}, 2).rejected and not verdict("", 1).rejected
    assert verdict("", 1).reason == "(no reason given)"


def test_how_the_binary_is_called(fake, tmp_path):
    fake.on("verify", stdout=accepted(A1)).on("hash", stdout={"address": A1}).on("open")
    vlean = Vlean(str(fake.binary))
    vlean.verify("c.vclaim", A1, STANDARD_AXIOMS)
    vlean.verify("c.vclaim", A1, [])
    vlean.hash("T", "Challenge", "proj")
    vlean.hash("T", export="e.ndjson")
    vlean.open("p.vlean", ["address=" + A1, "address=" + A2], "out.vclaim", ["base.vlean"])
    calls = [c["argv"] for c in fake.calls()]
    assert calls[0] == ["verify", "c.vclaim", "--address", A1] + [x for a in STANDARD for x in ("--allow-axiom", a)] + ["--json"]
    assert calls[1] == ["verify", "c.vclaim", "--address", A1, "--no-axioms", "--json"]
    assert calls[2] == ["hash", "T", "--module", "Challenge", "--project", "proj", "--json"]
    assert calls[3] == ["hash", "T", "--export", "e.ndjson", "--json"]
    assert calls[4] == ["open", "p.vlean", "address=" + A1, "address=" + A2, "-o", "out.vclaim", "--base", "base.vlean", "--json"]
    assert all("--initial" not in c["argv"] for c in fake.calls())                 # D14: never
    assert len(vlean.commands) == len(fake.calls()) and vlean.commands[0].startswith(str(fake.binary) + " verify c.vclaim")


def test_the_comparator_runs_in_the_project_with_a_written_config(fake, tmp_path):
    fake.on("comparator", stdout={"result": "accepted"})
    config = tmp_path / "cfg.json"
    import json
    config.write_text(json.dumps(comparator_config("Challenge", "T", ["propext"])))
    claim = tmp_path / "c.vclaim"
    claim.write_bytes(b"x")
    project = tmp_path / "project"
    project.mkdir()
    vlean = Vlean(str(fake.binary))
    assert vlean.comparator(claim, config, project=project).accepted
    assert vlean.comparator(claim, config, project=project, export="e.ndjson").accepted
    first, second = fake.calls("comparator")
    assert first["argv"] == ["comparator", "--claim", str(claim), "--config", str(config), "--json"] and first["cwd"] == str(project)
    assert second["argv"][-3:] == ["--challenge-from-export", "e.ndjson", "--json"] and second["cwd"] != str(project)
    assert first["config"] == {"challenge_module": "Challenge", "solution_module": "Solution", "theorem_names": ["T"], "permitted_axioms": ["propext"]}
    assert vlean.commands[0].startswith(f"cd {project} && ")


def test_the_probe_allows_any_axioms_and_only_the_probe_does(fake):
    fake.on("verify", stdout=accepted(A1))
    vlean = Vlean(str(fake.binary))
    vlean.probe("p.vclaim", A1)
    vlean.verify("c.vclaim", A1, STANDARD)
    probe, check = fake.calls()
    assert "--allow-any-axioms" in probe["argv"] and "--allow-any-axioms" not in check["argv"]


def test_a_missing_or_slow_binary_gives_no_answer(fake, tmp_path):
    with pytest.raises(VleanUnavailable, match="missing"):
        Vlean(str(tmp_path / "no-such-vlean")).verify("c", A1, [])
    fake.on("verify", sleep=5, stdout=accepted(A1))
    with pytest.raises(VleanUnavailable, match="did not finish in 0.5 s"):
        Vlean(str(fake.binary), timeout=0.5).verify("c", A1, [])
    plain = tmp_path / "plain"
    plain.write_text("not a program")
    with pytest.raises(VleanUnavailable):
        Vlean(str(plain)).verify("c", A1, [])


def test_the_local_build_is_named_from_its_checkout(fake, tmp_path):
    assert Vlean(str(fake.binary)).identity().keys is None
    assert "not known" in Vlean(str(fake.binary)).identity().describe()
    keys = fake.checkout(b"some keys")
    me = Vlean(str(fake.binary)).identity()
    assert me.keys == keys and me.source == "checkout" and keys in me.describe()
    assert Vlean(str(tmp_path / "no-such-vlean")).identity().keys is None


def test_env_names_the_binary(fake, monkeypatch):
    monkeypatch.setenv("QUODERAT_VLEAN", str(fake.binary))
    assert Vlean().binary == str(fake.binary)
    monkeypatch.delenv("QUODERAT_VLEAN")
    assert Vlean().binary == "vlean"
