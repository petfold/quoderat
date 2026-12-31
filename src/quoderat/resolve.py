"""From a selector to a claim, to the verifier, to a report (docs/DESIGN.md §6).

Four steps: fix the address, find a claim, hand it to `vlean`, report what the
verifier said. quoderat verifies nothing. The word `accepted` is printed in
one place, `Resolver.check`, and only for an unconditional acceptance as
`vlean.Verdict.unconditional_for` defines it.

Three results, three exit codes: 0 accepted unconditionally, 1 rejected by the
verifier, 2 no result. A miss is a `no result`, never a verdict on a statement.
"""

from __future__ import annotations

import json
import pathlib
import tempfile
import time
from dataclasses import dataclass, field

from . import pull, swarm, wire
from .index import Index, IndexProblem
from .swarm import BeeBlobs, Counted, FetchError, fetch, is_hex64
from .vlean import EMPTY_ROOT, STANDARD_AXIOM_NAMES, STANDARD_AXIOMS, Verdict, Verifier, Vlean, VleanUnavailable, comparator_config

EXIT = {"accepted": 0, "rejected": 1, "no result": 2}
NOT_A_VERDICT = "this is the verifier's answer about this claim file, not about the statement"


PAD = " " * 13


def printable(text, pad: str = PAD) -> str:
    """One line of output for a terminal. Names, origins, addresses of sources and the verifier's messages come
    from an index or a claim, and those may be hostile: every character that is not printable is shown as an
    escape, so nothing in them can move the cursor or hide text, and a line break inside them continues the
    line, indented. Only this program starts a line in the first column (THREATS T18)."""
    def shown(c: str) -> str:
        return c if c.isprintable() else f"\\u{ord(c):04x}" if ord(c) < 0x10000 else f"\\U{ord(c):08x}"
    return ("\n" + pad).join("".join(shown(c) for c in line) for line in str(text).split("\n"))


class NoResult(Exception):
    """Everything that is neither an acceptance nor the verifier's rejection. Its lines are the cause."""

    def __init__(self, *lines: str):
        super().__init__("\n".join(lines))
        self.lines = [ln for line in lines for ln in line.split("\n")]


class Usage(Exception):
    """A request that cannot be carried out as given."""


@dataclass
class Axioms:
    """The axioms the user allows. Never taken from an index (DESIGN §2)."""

    addresses: dict                    # address -> name, or None where this tool has no name for it
    label: str                         # how the report describes them
    names: list | None = None          # the same by name, for `vlean comparator`; None if they were given by address

    @classmethod
    def standard(cls) -> "Axioms":
        return cls(dict(STANDARD_AXIOMS), "the standard three", list(STANDARD_AXIOM_NAMES))

    @classmethod
    def none(cls) -> "Axioms":
        return cls({}, "none", [])

    @classmethod
    def given(cls, addresses: list) -> "Axioms":
        for a in addresses:
            if not is_hex64(a):
                raise Usage(f"not an axiom address: {a}")
        return cls({a: STANDARD_AXIOMS.get(a) for a in addresses}, f"{len(addresses)} given by address", None)

    def flags(self) -> str:
        """The same choice as `vlean verify` flags, for a line the user can run."""
        return " ".join(f"--allow-axiom {a}" for a in sorted(self.addresses)) or "--no-axioms"


@dataclass
class Request:
    selector: str
    axioms: Axioms | None = None
    module: str | None = None
    project: str | None = None
    export: str | None = None
    claim: str | None = None           # a claim given by the user, in place of the index: a file, or a Swarm reference


@dataclass
class Located:
    """An address and where it came from: computed from a statement, given, or looked up by name."""

    address: str
    provenance: str                    # "computed" | "given" | "index"
    statement: str
    name: str | None = None            # the name the user typed, if any


@dataclass
class Found:
    """A claim's bytes and where they came from."""

    data: bytes
    ref: str | None
    how: str
    keys: str | None = None            # the verifier keys its record names, if it has a record
    path: str | None = None            # for a file the user named

    def describe(self) -> str:
        at = f"bzz://{self.ref}" if self.ref else f"file {self.path}" if self.path else "not stored anywhere"
        return f"{at}   {len(self.data):,} bytes   sha256 {swarm.sha256(self.data)}   ({self.how})"


@dataclass
class Report:
    """What is shown to the user: one shape, in text and in JSON."""

    result: str
    address: str | None = None
    name: str | None = None            # shown on the first line only when it is the user's own name for their own statement
    provenance: str | None = None
    statement: str | None = None
    axioms: list | None = None         # the axioms the claim rests on, as the verifier listed them
    allowed: str | None = None
    before: str | None = None
    after: str | None = None
    verifier: str | None = None
    keys: str | None = None            # of the verifier that ran, where this machine knows them; never the index's word
    keys_recorded: str | None = None   # the keys the index records the claim under: the index's word
    claim: Found | None = None
    error: object = None               # the exception, when the report is of a fault in this program
    reason: list = field(default_factory=list)
    fetched: Counted | None = None
    seconds: float | None = None
    commands: list = field(default_factory=list)

    @property
    def exit_code(self) -> int:
        return EXIT[self.result]

    def text(self) -> str:
        pad = PAD
        if self.result == "no result":
            lines = ["no result    " + self.reason[0]] + [pad + r for r in self.reason[1:]]
        else:
            lines = [f"{self.result:<13}{self.address}" + (f"   {self.name}" if self.name else "")]
            lines += [pad + r for r in self.reason]
            lines.append(f"statement    {self.statement}")
            if self.result == "accepted":
                used = ", ".join(f"{STANDARD_AXIOMS[a]} {a}" if a in STANDARD_AXIOMS else a for a in self.axioms) or "none"
                lines.append(f"axioms       {used}   (allowed: {self.allowed})")
                lines.append(f"root         {self.after}, from the empty tree {self.before}")
        if self.verifier and self.result != "no result":
            lines.append(f"verifier     {self.verifier}")
        if self.claim and self.result != "no result":
            lines.append(f"claim        {self.claim.describe()}")
        if self.fetched is not None and self.result != "no result":
            lines.append(f"fetched      {self.fetched.requests} request{'' if self.fetched.requests == 1 else 's'}, {self.fetched.bytes:,} bytes")
        return "\n".join(printable(line) for line in lines)

    def as_dict(self) -> dict:
        out = {"result": self.result, "address": self.address, "name": self.name, "provenance": self.provenance,
               "statement": self.statement, "reason": self.reason}
        if self.result == "accepted":
            out.update(axioms=[{"address": a, "name": STANDARD_AXIOMS.get(a)} for a in self.axioms], allowed=self.allowed,
                       before=self.before, after=self.after)
        out.update(verifier=self.verifier, keys=self.keys, keys_recorded=self.keys_recorded)
        if self.claim:
            out["claim"] = {"ref": self.claim.ref, "file": self.claim.path, "bytes": len(self.claim.data),
                            "sha256": swarm.sha256(self.claim.data), "how": self.claim.how}
        if self.fetched is not None:
            out["fetched"] = {"requests": self.fetched.requests, "bytes": self.fetched.bytes}
        out["seconds"] = None if self.seconds is None else round(self.seconds, 3)
        out["commands"] = self.commands
        return out


def _origin(pub: dict) -> str:
    origin = pub.get("origin")
    if not isinstance(origin, dict):
        return "an origin its record does not state"
    said = ", ".join(f"{k} {v}" for k, v in origin.items() if isinstance(v, str))
    return said or "an origin its record does not state"


def declarations(pub: dict) -> str:
    """How many declarations a publication's record says it has, for a sentence."""
    n = pub.get("decls")
    return f"{n:,} declarations" if type(n) is int else "declarations"


def project_pins(project) -> str | None:
    """What a Lean project pins, for the report of a miss: its toolchain and its Mathlib revision. Best effort."""
    said = []
    root = pathlib.Path(project)
    try:
        said.append("lean " + (root / "lean-toolchain").read_text()[:200].strip().split(":")[-1].lstrip("v"))
    except (OSError, ValueError):
        pass
    try:
        for package in json.loads((root / "lake-manifest.json").read_text()).get("packages", []):
            if package.get("name") == "mathlib":
                said.append(f"mathlib {str(package.get('inputRev') or package.get('rev'))[:80]}")
    except (OSError, ValueError, AttributeError, TypeError, RecursionError):
        pass
    return ", ".join(said) or None


class Resolver:
    def __init__(self, vlean: Vlean, open_index=None, url: str | None = None, ceiling: int = swarm.DEFAULT_CEILING,
                 counted: Counted | None = None):
        self.vlean = vlean
        self._open_index = open_index       # called at most once, with the counter, and only when an index is needed
        self._index = None
        self.url = url or swarm.bee_url()
        self.ceiling = ceiling
        self.counted = counted or Counted()

    @property
    def index(self) -> Index:
        if self._index is None:
            if self._open_index is None:
                raise IndexProblem("no index named: set QUODERAT_INDEX, or pass --index, to OWNER:TOPIC of an index feed or to a directory")
            self._index = self._open_index(self.counted)
        return self._index

    # -- 1. the address -----------------------------------------------------------

    def locate(self, req: Request) -> Located:
        sel = req.selector
        if sel.startswith("core="):
            raise Usage("selecting by core is not in this version: give a display name or address=H")
        if sel.startswith("address="):
            address = sel[len("address="):].lower()
            if not is_hex64(address):
                raise Usage("an address is 64 hexadecimal digits")
            if req.module or req.export:
                raise Usage("with a statement, give the declaration's name: the address is computed from it")
            return Located(address, "given", "none: address given by you")
        if req.module or req.export:
            return self._computed(req)
        if req.claim:
            raise Usage("with --claim, give address=H or a statement: a name alone is looked up in an index")
        try:
            hits, notes = self.index.named(sel)
            unread = bool(notes)                  # a listing could not be read: the search was not complete
            if not hits and not unread and self._newer(notes):
                hits, notes = self.index.named(sel)
                unread = bool(notes)
        except IndexProblem as e:
            raise NoResult(str(e)) from None
        said_by, looked = "the index", 0
        if not hits:
            hits, more, looked = self._named_in_cache(sel)
            notes += more
            said_by = "a publication in your cache"
        addresses = sorted({address for address, *_ in hits})
        if not addresses:
            also = f", and no declaration of that name is in the {looked} publication{'' if looked == 1 else 's'} in your cache" if looked else ""
            first = (f"no claim was found for a declaration called {sel}, and part of the index could not be read" if unread
                     else f"the index names no claim for a declaration called {sel}")
            raise NoResult(*notes, first + also, *self._not_pulled(), "a miss is not a verdict on any statement")
        if len(addresses) > 1:
            listed = [f"{address}   in the publication with root {root}" for address, _, root, _ in sorted(hits, key=lambda h: h[:3])]
            raise NoResult(f"{said_by} has {len(addresses)} declarations named {sel}; choose one by address=H:", *listed)
        return Located(addresses[0], "index",
                       f"none: {said_by} gave this address for the name {sel}; not checked against a statement", sel)

    def _newer(self, notes: list) -> bool:
        """On a miss, ask the feed once for a newer index. A feed that cannot be asked is a note, not a failure."""
        try:
            return self.index.refresh()
        except IndexProblem as e:
            notes.append(f"the feed could not be asked for a newer index: {e}")
            return False

    def _cached(self) -> list:
        """(root, record) of each publication the index lists that is in the local cache and starts from the empty tree (D14)."""
        try:
            return [(root, pub) for root, pub in self.index.publications()
                    if pub.get("before") == EMPTY_ROOT and pull.cached_path(root).is_file()]
        except IndexProblem:
            return []

    def _not_pulled(self) -> list:
        """Lines for the report of a miss: the publications that were not looked in, because they are not in the cache."""
        try:
            pubs = [(root, pub) for root, pub in self.index.publications()
                    if pub.get("before") == EMPTY_ROOT and not pull.cached_path(root).is_file()
                    and any(isinstance(s, dict) and s.get("url") for s in pub.get("sources") or [])]
        except IndexProblem:
            return []
        lines = [f"not looked for among the {declarations(pub)} of the publication {root}: it is not in your cache, "
                 f"and `quoderat pull {root}` fetches it" for root, pub in pubs[:4]]
        if len(pubs) > 4:
            lines.append(f"nor in {len(pubs) - 4} more publications the index lists (`quoderat index show`)")
        return lines

    def _named_in_cache(self, name: str) -> tuple:
        """The leaves with this display name in the cached publications: ([(address, name, root, pub)], notes, how many were read).

        One pass over each file, which also checks it against its record. A name here is the publisher's
        word and a lookup hint, as in the index.
        """
        hits, notes, looked = [], [], 0
        for root, pub in self._cached():
            path = pull.cached_path(root)
            try:
                scanned = wire.scan_publication(path, [name])
            except (OSError, wire.WireError) as e:
                notes.append(f"the cached publication {root} could not be read: {e}")
                continue
            plain = pub.get("plain") if isinstance(pub.get("plain"), dict) else {}
            if (scanned.bytes, scanned.sha256) != (plain.get("bytes"), plain.get("sha256")):
                notes.append(f"the cached publication {root} does not match its record: pull it again")
                continue
            looked += 1
            hits += [(address, name, root, pub) for address in sorted(set(scanned.found.get(name, [])))]
        return hits, notes, looked

    def _computed(self, req: Request) -> Located:
        """The address of the user's own statement, from `vlean hash`. Only `address` and `kind` are taken (D15)."""
        if req.axioms is not None and req.axioms.names is None:
            raise Usage("with a statement, say --standard-axioms or --no-axioms: vlean comparator takes axioms by name")
        try:
            run = self.vlean.hash(req.selector, req.module, req.project, req.export)
        except VleanUnavailable as e:
            raise NoResult(str(e)) from None
        hashed = run.json
        if run.exit != 0 or not is_hex64(hashed.get("address")):
            where = f"the export {req.export}" if req.export else f"module {req.module} of the project in {req.project or '.'}"
            raise NoResult(f"vlean hash gave no address for {req.selector} in {where} (exit {run.exit}): {run.reason}")
        if req.export:
            statement = f"{req.selector} in the export {req.export}, compared by vlean comparator"
        else:
            statement = f"{req.selector} in module {req.module} of the project in {req.project or '.'}, compared by vlean comparator"
        if hashed.get("kind") != "theorem":
            raise NoResult(f"{req.selector} is a {hashed.get('kind')} in your statement, and vlean comparator compares theorems only",
                           f"vlean hash gives it the address {hashed['address']}: a claim for it can be checked with address=H")
        return Located(hashed["address"], "computed", statement, req.selector)

    # -- 2. the claim -------------------------------------------------------------

    def _usable(self, data: bytes, address: str) -> str | None:
        """Why these bytes cannot go to the verifier as a claim for `address`, or None. Routing, not verification."""
        try:
            claim = wire.read_claim(data)
        except wire.WireError as e:
            return f"the claim file could not be read: {e}"
        if claim.kind != "claim":
            return "the file is not a claim"
        if claim.before != EMPTY_ROOT:
            return f"the claim does not start from the empty tree: its before root is {claim.before}"       # D14
        if address not in claim.addresses():
            return "the claim does not open this address"
        return None

    def find(self, loc: Located, req: Request) -> Found:
        if req.claim:
            return self._given_claim(loc, req.claim)
        local = self.vlean.identity()
        try:
            candidates, notes = self.index.claims_for(loc.address)
            unread = bool(notes)                  # a table could not be read: the search was not complete
            if not candidates and not unread and self._newer(notes):
                candidates, notes = self.index.claims_for(loc.address)
                unread = bool(notes)
        except IndexProblem as e:
            raise NoResult(str(e)) from None
        other_keys = []
        for c in candidates:
            keys = c.pub.get("keys") if is_hex64(c.pub.get("keys")) else None
            if local.keys and keys and keys != local.keys:
                other_keys.append(keys)
                continue
            try:
                data, source = fetch(self.index.blobs, c.rec, "the claim", self.index.cache, self.index.ceiling)
            except FetchError as e:
                notes.append(str(e))
                continue
            problem = self._usable(data, loc.address)
            if problem:
                notes.append(f"the index names a claim for this address that cannot be used: {problem}")
                continue
            how = "stored claim, " + ("from the local cache" if source == "the local cache" else f"fetched from {source}")
            return Found(data, c.rec["ref"], how, keys)
        opened = self._open_cached(loc, local, notes)
        if opened:
            return opened
        if other_keys:
            keys = other_keys[0]
            entry = self.index.keys_record(keys) or {}
            commits = [c for c in entry.get("commits", []) if isinstance(c, str)]
            raise NoResult(*notes, f"verifier keys do not match: a claim for {loc.address} is recorded under keys {keys}",
                           f"this verifier has keys {local.keys}" + (f"; build vlean at commit {commits[0]} to check it" if commits else ""))
        if candidates:
            raise NoResult(*notes, f"no usable claim for {loc.address} among the {len(candidates)} the index names")
        raise NoResult(*notes, *self._miss(loc, req, unread))

    def _open_cached(self, loc: Located, local: Verifier, notes: list) -> Found | None:
        """A claim opened by `vlean open` from a publication in the local cache (DESIGN §6, step 4), or None.

        The cached file is hashed against its record first. The claim it yields is new on this machine and
        stored nowhere; the verifier decides about it as about any other.
        """
        for root, pub in self._cached():
            keys = pub.get("keys") if is_hex64(pub.get("keys")) else None
            if local.keys and keys and keys != local.keys:
                notes.append(f"the cached publication {root} is recorded under other verifier keys, {keys}")
                continue
            problem = pull.check_cached(root, pub)
            if problem:
                notes.append(problem)
                continue
            base = pub.get("base")
            bases = [pull.cached_path(base)] if is_hex64(base) and pull.cached_path(base).is_file() else []
            with tempfile.TemporaryDirectory(prefix="quoderat-") as scratch:
                out = pathlib.Path(scratch) / "opened.vclaim"
                try:
                    run = self.vlean.open(pull.cached_path(root), [f"address={loc.address}"], out, bases)
                except VleanUnavailable as e:
                    notes.append(str(e))
                    continue
                if run.exit != 0 or not out.is_file():
                    notes.append(f"vlean open made no claim for this address from the cached publication {root}: {run.reason}")
                    continue
                if out.stat().st_size > self.ceiling:
                    notes.append(f"the claim opened from the cached publication {root} is larger than the ceiling of {self.ceiling:,} bytes")
                    continue
                data = out.read_bytes()
            problem = self._usable(data, loc.address)
            if problem:
                notes.append(f"the claim opened from the cached publication {root} cannot be used: {problem}")
                continue
            return Found(data, None, f"opened on this machine from the cached publication {root}", keys)
        return None

    def _miss(self, loc: Located, req: Request, unread: bool = False) -> list:
        """The report of a miss (THREATS T15): what was not found, and where the name is published, if anywhere.

        With `unread`, part of the index could not be read, and the report says so in place of "not in the index".
        """
        if loc.provenance != "computed":
            first = (f"no claim for {loc.address} was found, and part of the index could not be read" if unread
                     else f"no claim for {loc.address} in the index")
            return [first, *self._not_pulled(), "a miss is not a verdict on any statement"]
        lines = [f"no claim for {loc.address}, the address your build gives {loc.name}"
                 + (", was found, and part of the index could not be read" if unread else "")]
        try:
            elsewhere = [(a, pub) for a, _, _, pub in self.index.named(loc.name)[0] if a != loc.address]
        except IndexProblem:
            elsewhere = []
        for address, pub in elsewhere:
            lines.append(f"the name is published at {address}, built from {_origin(pub)}")
        if elsewhere:
            pins = project_pins(req.project or ".") if not req.export else None
            if pins:
                lines.append(f"your project pins {pins}")
            lines.append("an address covers every definition under the statement; rebuild at the published revisions to compare")
        lines += self._not_pulled()
        lines.append("a miss is not a verdict on the statement")
        return lines

    def _given_claim(self, loc: Located, source: str) -> Found:
        ref = source[len("bzz://"):] if source.startswith("bzz://") else source
        if is_hex64(ref) and not pathlib.Path(source).exists():
            try:
                data = BeeBlobs(self.url, self.counted).read(ref, cap=self.ceiling)
            except FetchError as e:
                raise NoResult(str(e)) from None
            found = Found(data, ref, f"fetched from {self.url} by the reference you gave")
        else:
            path = pathlib.Path(source)
            try:
                if path.stat().st_size > self.ceiling:
                    raise NoResult(f"{path} is larger than the ceiling of {self.ceiling:,} bytes (--max-bytes raises it)")
                data = path.read_bytes()
            except OSError as e:
                raise NoResult(f"the claim file could not be read: {e}") from None
            found = Found(data, None, "given by you", path=str(path))
        problem = self._usable(found.data, loc.address)
        if problem:
            raise NoResult(problem)
        return found

    # -- 3 and 4. the verifier, and what it said -------------------------------------

    def _probe(self, keys: str | None, tmp: pathlib.Path) -> tuple:
        """Does this verifier accept the probe claim recorded for `keys` (D6)?

        Returns (True, False or None; why None; the commits recorded for the keys).
        """
        if not keys:
            return None, "the claim has no record that names its verifier keys", []
        try:
            entry = self.index.keys_record(keys) or {}
            commits = [c for c in entry.get("commits", []) if isinstance(c, str)] if isinstance(entry.get("commits"), list) else []
            probe = entry.get("probe")
            if not isinstance(probe, dict) or not is_hex64(probe.get("address")):
                return None, f"the index records no probe claim for keys {keys}", commits
            data, _ = fetch(self.index.blobs, probe, "the probe claim", self.index.cache, self.index.ceiling)
            path = tmp / "probe.vclaim"
            path.write_bytes(data)
            return self.vlean.probe(path, probe["address"]).accepted, "", commits
        except (IndexProblem, FetchError, VleanUnavailable) as e:
            return None, str(e), []

    def _rejection(self, by: str, verdict: Verdict, loc: Located, found: Found, tmp: pathlib.Path, base: dict, also=()) -> Report:
        """A rejection is reported as one only if this verifier accepts the probe for the claim's keys (D6, THREATS T4)."""
        has_keys, why, commits = self._probe(found.keys, tmp)
        if has_keys:
            return Report("rejected", reason=[f"by {by}: {verdict.reason}", *also, NOT_A_VERDICT], **base)
        if has_keys is False:
            raise NoResult(f"verifier keys do not match: this verifier also rejects the probe claim recorded for keys {found.keys}",
                           *([f"build vlean at commit {commits[0]} to check claims made under those keys"] if commits else []),
                           f"of the claim itself, {by} said: {verdict.reason}")
        raise NoResult(f"{by} rejected the claim file: {verdict.reason}",
                       f"that is not reported as a rejection, because no probe claim could tell a bad claim from a verifier with other keys: {why}")

    def check(self, req: Request) -> Report:
        """Resolve, verify, report. Never raises for an ordinary failure: the report says what happened."""
        started = time.perf_counter()
        try:
            report = self._check(req)
        except NoResult as e:
            report = Report("no result", reason=e.lines)
        except (VleanUnavailable, IndexProblem, FetchError, wire.WireError, pull.PullProblem) as e:
            report = Report("no result", reason=str(e).split("\n"))
        except Usage:
            raise
        except Exception as e:      # a fault here, or input in a shape nobody foresaw. Never a verdict, and never exit status 1
            report = Report("no result", error=e, reason=[
                f"quoderat failed and has no answer ({type(e).__name__}: {e})",
                "this is a fault in quoderat or in what it was given, and not a verdict on any statement; -v shows where"])
        report.fetched, report.seconds, report.commands = self.counted, time.perf_counter() - started, list(self.vlean.commands)
        return report

    def _check(self, req: Request) -> Report:
        if req.axioms is None:
            raise Usage("say which axioms you allow: --standard-axioms, --no-axioms or --allow-axiom H")
        loc = self.locate(req)
        found = self.find(loc, req)
        local = self.vlean.identity()
        if local.keys:
            verifier = local.describe()
        elif found.keys:
            verifier = f"vlean (commit and keys not known on this machine); the index records the claim under keys {found.keys}"
        else:
            verifier = Verifier(local.binary).describe()
        allowed = req.axioms.addresses
        base = dict(address=loc.address, name=loc.name if loc.provenance == "computed" else None, provenance=loc.provenance,
                    statement=loc.statement, verifier=verifier, keys=local.keys, keys_recorded=found.keys, claim=found)
        with tempfile.TemporaryDirectory(prefix="quoderat-") as scratch:
            tmp = pathlib.Path(scratch)
            path = tmp / "claim.vclaim"
            path.write_bytes(found.data)
            compared, c = False, None
            if loc.provenance == "computed":
                # The claim opens the address `vlean hash` gave (checked in find), so the comparator is never
                # handed a claim for another address: it would answer `rejected` for what is a miss (D15, T15).
                config = tmp / "comparator.json"
                config.write_text(json.dumps(comparator_config(req.module or "Challenge", loc.name, req.axioms.names)))
                c = self.vlean.comparator(path, config, req.project or ".", req.export)
                if not c.accepted and not c.rejected:
                    raise NoResult(f"vlean comparator gave neither an acceptance nor a rejection (exit {c.exit}): {c.reason}")
                compared = c.accepted
            v = self.vlean.verify(path, loc.address, allowed)
            if c is not None and c.rejected:
                # The comparator answers `rejected` for a claim it will not take, and also for a statement, a project or
                # a list of axioms it cannot use, and does not say which. `vlean verify` looks at the claim file alone,
                # so a rejection is reported only when it rejects too (PROTOCOL §8).
                said = f"vlean comparator did not take the claim for your statement (exit {c.exit}): {c.reason}"
                if v.rejected and "requires --export" not in v.reason:
                    return self._rejection("vlean verify", v, loc, found, tmp, base, also=[f"and by vlean comparator: {c.reason}"])
                if v.accepted:
                    raise NoResult(said, "vlean verify, which looks at the claim file alone, does not reject it: the comparator's objection is to "
                                         "the statement, the project or the permitted axioms, or to how the claim matches them. "
                                         "It is not reported as a rejection of the claim",
                                   f"`quoderat check address={loc.address}` reports on the claim by its address alone")
                raise NoResult(said, f"vlean verify, which looks at the claim file alone, gave no rejection of it either (exit {v.exit}): {v.reason}")
            if v.unconditional_for(loc.address, allowed):
                return Report("accepted", axioms=v.axioms_of(loc.address), allowed=req.axioms.label,
                              before=v.before, after=v.after, **base)
            if v.accepted:
                raise NoResult(f"not an unconditional proof: {v.shortfall(loc.address, allowed)}",
                               f"vlean verify exited 0 for the claim {found.describe()}")
            if compared:
                raise NoResult("vlean comparator and vlean verify disagree: the comparator took the claim for your statement, "
                               f"and vlean verify did not under the axiom addresses of this tool's table (exit {v.exit}): {v.reason}")
            if v.rejected:
                if "requires --export" in v.reason:
                    raise NoResult("this kind of declaration needs your export: the verifier does not confirm an inductive type, "
                                   "a constructor or a recursor by address alone")
                return self._rejection("vlean verify", v, loc, found, tmp, base)
            raise NoResult(f"vlean verify gave neither an acceptance nor a rejection (exit {v.exit}): {v.reason}")

    def claim(self, req: Request) -> tuple:
        """Resolve a selector to a claim's bytes, without verifying. Returns (located, found)."""
        loc = self.locate(req)
        return loc, self.find(loc, req)
