"""The only place that runs the `vlean` binary (docs/VLEAN.md §5 and §6).

quoderat verifies nothing. Every verdict here is what the binary printed and
the code it exited with, in this run. `Verdict.unconditional_for` is the one
definition of an unconditional acceptance (VLEAN.md §6), and nothing else in
the package may print `accepted`.

Command lines and JSON shapes are those of VLean at `47a8e7a`.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shlex
import shutil
import signal
import subprocess
import time
from dataclasses import dataclass, field

# The root of the empty tree under hash version 6 (VLEAN.md §3; S1 saw the verifier report it).
# Used to say early that a claim is conditional. The verdict itself is read from the verifier's JSON.
EMPTY_ROOT = "4eb417df5e6350e323b8fc7a1cdbe1f76c4be3d866b5e0a153ca947f2382ad07"

# Lean's three standard axioms as VLean addresses them: derived with `vlean hash` in S1 under
# Lean 4.36.0 and 4.37.1 (docs/axioms.md). Never taken from an index. `quoderat axioms` derives them again.
STANDARD_AXIOMS = {
    "060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc": "Classical.choice",
    "194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8": "Quot.sound",
    "76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4": "propext",
}
STANDARD_AXIOM_NAMES = ["propext", "Classical.choice", "Quot.sound"]

KEYS_FILE = "crates/vlean-join/src/verifying_keys.bin"      # in a VLean checkout (D6)


class VleanUnavailable(Exception):
    """The binary could not give an answer: it is missing, or it did not finish in time."""


def _hex64(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _end(p: subprocess.Popen, grace: float = 3.0) -> None:
    """End a run and every process it started: asked first, then killed. The run has a session of its own."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(p.pid, sig)
        except (ProcessLookupError, PermissionError):
            break
        until = time.monotonic() + grace
        while _alive(p.pid) and time.monotonic() < until:
            p.poll()                  # the run itself is taken off the table, so that its group can empty
            time.sleep(0.05)
        if not _alive(p.pid):
            break
    for stream in (p.stdout, p.stderr):
        try:
            stream.close()
        except (OSError, ValueError, AttributeError):
            pass
    try:
        p.wait(timeout=grace)
    except (subprocess.TimeoutExpired, OSError):
        pass


def _alive(group: int) -> bool:
    """Is any process of this group still there?"""
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _axioms(entry: dict) -> list | None:
    """The axiom addresses of one entry of `proven`, or None if it does not hold a list of them."""
    axioms = entry.get("axioms")
    return axioms if isinstance(axioms, list) and all(isinstance(a, str) for a in axioms) else None


@dataclass
class Run:
    """One finished run of the binary."""

    argv: list
    cwd: str | None
    exit: int
    stdout: str
    stderr: str

    @property
    def json(self) -> dict:
        try:
            out = json.loads(self.stdout)
        except (ValueError, RecursionError):
            return {}
        return out if isinstance(out, dict) else {}

    @property
    def reason(self) -> str:
        """The verifier gives its reason as free text on stderr; the last line is the reason itself."""
        lines = [ln.strip() for ln in self.stderr.splitlines() if ln.strip()]
        return lines[-1] if lines else "(no reason given)"


@dataclass
class Verdict:
    """What `vlean verify --json` or `vlean comparator --json` said."""

    run: Run
    result: str | None = None
    conditional: object = None
    basis: object = None
    missing_self: object = None
    before: str | None = None
    after: str | None = None
    proven: list = field(default_factory=list)
    odd: str | None = None            # what in the JSON was not of the shape VLEAN.md §6 gives it

    @classmethod
    def of(cls, run: Run) -> "Verdict":
        """Read the JSON strictly. What is not of the expected shape is never read as support for an acceptance."""
        v = run.json
        initial = v.get("initial") if isinstance(v.get("initial"), dict) else {}
        listed = v.get("proven") if isinstance(v.get("proven"), list) else []
        proven = [p for p in listed if isinstance(p, dict) and _hex64(p.get("address"))]
        before, after = (v.get(k) if _hex64(v.get(k)) else None for k in ("before", "after"))
        odd = None
        if len(proven) != len(listed):
            odd = "an entry of `proven` has no address of 64 hexadecimal digits"
        elif v.get("result") == "accepted" and not (before and after):
            odd = "the before and after roots are not both 64 hexadecimal digits"
        return cls(run, v.get("result") if isinstance(v.get("result"), str) else None, v.get("conditional"), initial.get("basis"),
                   v.get("assumed_axioms_missing_self"), before, after, proven, odd)

    @property
    def exit(self) -> int:
        return self.run.exit

    @property
    def reason(self) -> str:
        return self.run.reason

    @property
    def accepted(self) -> bool:
        """Exit 0 with `"result":"accepted"`. Not yet unconditional: see `unconditional_for`."""
        return self.exit == 0 and self.result == "accepted"

    @property
    def rejected(self) -> bool:
        return self.exit == 1 and self.result == "rejected"

    def entries(self, address: str) -> list:
        """Every entry of `proven` for an address. The verifier writes one; nothing here relies on that."""
        return [p for p in self.proven if p.get("address") == address]

    def axioms_of(self, address: str) -> list:
        """The axioms the address rests on, as the verifier listed them."""
        return sorted({a for p in self.entries(address) for a in _axioms(p) or []})

    def unconditional_for(self, address: str, allowed) -> bool:
        """An unconditional acceptance of `address`, as VLEAN.md §6 defines it.

        Exit 0, result accepted, not conditional, from the empty tree, nothing
        assumed, the address proven and not a premise, its axioms within those
        allowed. Anything else is not one, whatever the result field says. If
        the address is listed more than once, every listing must pass.
        """
        mine = self.entries(address)
        return bool(
            self.accepted and self.odd is None and self.conditional is False and self.basis == "empty" and self.missing_self == []
            and mine and all(p.get("premise") is False and _axioms(p) is not None and set(_axioms(p)) <= set(allowed) for p in mine))

    def shortfall(self, address: str, allowed) -> str:
        """Why an accepted result is not an unconditional acceptance of `address`, in the verifier's own fields."""
        said = []
        if self.conditional is not False:
            said.append(f"conditional: {json.dumps(self.conditional)}")
        if self.basis != "empty":
            said.append(f"initial.basis: {json.dumps(self.basis)}")
        if self.missing_self != []:
            said.append(f"assumed_axioms_missing_self: {json.dumps(self.missing_self)}")
        if self.odd:
            said.append(self.odd)
        mine = self.entries(address)
        if not mine:
            said.append("the address is not among those proven")
        for p in mine:
            if p.get("premise") is not False:
                said.append("the address is a premise, not a conclusion")
            axioms = _axioms(p)
            if axioms is None:
                said.append("no axiom list for the address")
            elif not set(axioms) <= set(allowed):
                said.append("axioms outside those allowed: " + ", ".join(sorted(set(axioms) - set(allowed))))
        if len(mine) > 1:
            said.append(f"the address is listed {len(mine)} times")
        return "; ".join(dict.fromkeys(said))


@dataclass
class Verifier:
    """The name of a verifier build (D6): the SHA-256 of its keys file, and a commit that carries it."""

    binary: str
    keys: str | None = None           # None: not known on this machine
    commit: str | None = None
    source: str = "unknown"           # "checkout": read from the checkout the binary was built in

    def describe(self) -> str:
        if self.keys:
            return f"vlean {self.commit[:8] if self.commit else '(commit not known)'}, keys {self.keys}"
        return "vlean, keys not known on this machine"


class Vlean:
    """Runs the binary named by QUODERAT_VLEAN, or `vlean` on PATH. Every call passes --json and has a timeout."""

    def __init__(self, binary: str | None = None, timeout: float = 120.0, build_timeout: float = 1800.0):
        given = binary or os.environ.get("QUODERAT_VLEAN") or "vlean"
        # A path is made absolute once: the comparator runs in the user's project, where a relative path would point elsewhere.
        self.binary = os.path.abspath(given) if os.sep in given or (os.altsep and os.altsep in given) else given
        self.timeout = timeout
        self.build_timeout = build_timeout
        self.commands = []            # every command line run, for --show-command

    def run(self, argv: list, timeout: float | None = None, cwd=None) -> Run:
        full = [self.binary] + [str(a) for a in argv]
        self.commands.append(("cd " + shlex.quote(str(cwd)) + " && " if cwd else "") + shlex.join(full))
        limit = self.timeout if timeout is None else timeout
        try:
            # A session of its own: `vlean hash` starts a Lake build, which is a tree of processes, and a timeout
            # has to end the tree. Killing `vlean` alone leaves the build running for hours.
            p = subprocess.Popen(full, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, cwd=cwd,
                                 start_new_session=True)
        except FileNotFoundError:
            raise VleanUnavailable(f"the vlean binary is missing: {self.binary}") from None
        except OSError as e:          # not permitted, not a program for this machine, a directory that is gone
            raise VleanUnavailable(f"the vlean binary cannot be run: {self.binary}: {e.strerror or e}") from None
        try:
            out, err = p.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            _end(p)
            raise VleanUnavailable(f"vlean {argv[0]} did not finish in {limit:g} s, and was stopped with everything it had started") from None
        except BaseException:         # Ctrl-C, or anything else: nothing the run started is left behind
            try:
                _end(p)
            except BaseException:     # told again while ending: no more grace, and still nothing left behind
                _end(p, grace=0)
                raise
            raise
        # What the binary prints is text for a report at most: bytes that are not UTF-8 are shown as such, not died on.
        return Run(full, str(cwd) if cwd else None, p.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace"))

    # -- the commands quoderat uses ---------------------------------------------

    def verify(self, claim, address: str, allowed) -> Verdict:
        """`vlean verify` for one address. `allowed` is a list of axiom addresses; an empty one means no axioms."""
        flags = [x for a in sorted(allowed) for x in ("--allow-axiom", a)] if allowed else ["--no-axioms"]
        return Verdict.of(self.run(["verify", claim, "--address", address] + flags + ["--json"]))

    def probe(self, claim, address: str) -> Verdict:
        """Does this binary accept a claim known to verify under some keys (D6)?

        The axioms are beside the point here, so any are allowed. A probe run
        can turn a `rejected` into a `no result` and is never reported as an
        acceptance of anything.
        """
        return Verdict.of(self.run(["verify", claim, "--address", address, "--allow-any-axioms", "--json"]))

    def hash(self, name: str, module: str | None = None, project=None, export=None) -> Run:
        """`vlean hash`: the address of a statement. With a module it builds the project, which runs its code (THREATS T16)."""
        if export:
            return self.run(["hash", name, "--export", export, "--json"], self.build_timeout)
        argv = ["hash", name, "--module", module] + (["--project", project] if project else []) + ["--json"]
        return self.run(argv, self.build_timeout)

    def comparator(self, claim, config, project=None, export=None) -> Verdict:
        """`vlean comparator` with a configuration file written for this check (D15).

        Run in the project, which it builds. With an export it builds nothing and reads the statement from that file.
        """
        argv = ["comparator", "--claim", claim, "--config", config] + (["--challenge-from-export", export] if export else []) + ["--json"]
        return Verdict.of(self.run(argv, self.build_timeout, cwd=None if export else project))

    def open(self, publication, selectors: list, out, bases=()) -> Run:
        """`vlean open`: one claim with an opening for each selector."""
        argv = ["open", publication] + list(selectors) + ["-o", out] + [x for b in bases for x in ("--base", b)] + ["--json"]
        return self.run(argv, self.build_timeout)

    # -- the name of this build -------------------------------------------------

    def identity(self) -> Verifier:
        """The keys of the local binary, if the checkout it was built in can be found.

        The binary prints neither its keys nor its commit (`vlean --version`
        says 0.0.0), so they are read from the source tree around it:
        `…/target/release/vlean` sits in a checkout whose keys file was built
        into it. A binary installed elsewhere has no name here, and the probe
        claim is then the only test of its keys.
        """
        found = shutil.which(self.binary)
        if not found:
            return Verifier(self.binary)
        real = pathlib.Path(found).resolve()
        for parent in real.parents:
            keys_file = parent / KEYS_FILE
            if keys_file.is_file():
                try:
                    keys = hashlib.sha256(keys_file.read_bytes()).hexdigest()
                except OSError:
                    break
                commit = None
                try:
                    p = subprocess.run(["git", "-C", str(parent), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
                    commit = p.stdout.strip() if p.returncode == 0 and p.stdout.strip() else None
                except (OSError, subprocess.TimeoutExpired):
                    pass
                return Verifier(str(real), keys, commit, "checkout")
        return Verifier(str(real))


def comparator_config(module: str, name: str, permitted: list) -> dict:
    """The configuration `vlean comparator` reads, for one theorem (the shape of the Lean FRO's Comparator).

    `solution_module` must be there and be a module name. VLean never reads or builds it: the claim stands in its place.
    """
    return {"challenge_module": module, "solution_module": "Solution", "theorem_names": [name], "permitted_axioms": list(permitted)}
