"""Reader and writer for VLean's line format (docs/VLEAN.md §4). None of VLean's hashing.

A publication, a claim and a list are text: one JSON object per line, each with
a kind in `k`. This module reads those lines and writes claims out of parts
that `vlean` produced. It computes none of VLean's digests and checks no proof
(the SHA-256 it takes of a publication is a checksum of the file). Whether a
file is valid is the verifier's to say; a file this module cannot read is
reported as such and never as rejected.

Wire version 1, hash version 6, as read at VLean `47a8e7a`.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Iterable, Iterator

CHUNK = 4096          # a Swarm chunk; a padded claim's proof line starts on a multiple of it


class WireError(ValueError):
    """The bytes are not in the shape this module reads."""


def _hex64(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def dumps(record: dict) -> bytes:
    """One line as `vlean` writes it: compact, keys in the order given, UTF-8, LF."""
    return json.dumps(record, separators=(",", ":"), ensure_ascii=False).encode() + b"\n"


def _record(line: bytes, what: str) -> dict:
    try:
        rec = json.loads(line)
    except (ValueError, RecursionError):
        raise WireError(f"{what} is not JSON") from None
    if not isinstance(rec, dict) or not isinstance(rec.get("k"), str):
        raise WireError(f"{what} is not a record with a kind")
    return rec


# ---------------------------------------------------------------- claims

@dataclass
class Claim:
    """A claim file, taken apart. The header and proof lines are kept as bytes."""

    header: dict
    header_line: bytes
    sets: dict                # set id -> list of axiom addresses
    openings: list            # the opening records, in order
    proof_line: bytes

    @property
    def kind(self) -> str | None:
        return self.header.get("kind")

    @property
    def before(self) -> str | None:
        return self.header.get("before")

    @property
    def after(self) -> str | None:
        return self.header.get("after")

    def addresses(self) -> list:
        return [o.get("address") for o in self.openings]

    def axioms_of(self, opening: dict) -> list:
        try:
            return self.sets[opening["set"]]
        except (KeyError, TypeError):
            raise WireError("an opening names a set the file does not define") from None


def read_claim(data: bytes) -> Claim:
    """Take a claim file apart. Raises WireError for anything unexpected."""
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    if len(lines) < 3:
        raise WireError("a claim has a header, at least one opening and a proof")
    header = _record(lines[0], "the first line")
    if header["k"] != "header":
        raise WireError("the first line is not a header")
    if not isinstance(header.get("kind"), str):
        raise WireError("the header names no kind")
    for root in ("before", "after"):
        if not _hex64(header.get(root)):
            raise WireError(f"the header's {root} root is not 64 hexadecimal digits")
    sets, openings = {}, []
    for n, line in enumerate(lines[1:-1], start=2):
        rec = _record(line, f"line {n}")
        if rec["k"] == "set":
            if type(rec.get("id")) is not int or not isinstance(rec.get("axioms"), list) or not all(isinstance(a, str) for a in rec["axioms"]):
                raise WireError(f"line {n}: a set without a number and a list of axioms")
            sets[rec["id"]] = rec["axioms"]
        elif rec["k"] == "opening":
            if not _hex64(rec.get("address")):
                raise WireError(f"line {n}: an opening without an address of 64 hexadecimal digits")
            openings.append(rec)
        else:
            raise WireError(f"line {n}: a {rec['k']} record in a claim")
    if _record(lines[-1], "the last line")["k"] != "proof":
        raise WireError("the last line is not the proof")
    if not openings:
        raise WireError("a claim with no opening")
    return Claim(header, lines[0] + b"\n", sets, openings, lines[-1] + b"\n")


def single_claim(header_line: bytes, axioms: list, opening: dict, proof_line: bytes, pad_to: int | None = CHUNK) -> bytes:
    """A claim with one opening, written from parts that `vlean` made.

    The opening's set becomes set 0, as in the file `vlean open` writes for one
    address. With `pad_to`, spaces go before the opening's last brace so that
    the proof line starts on a multiple of `pad_to`: Swarm then stores the
    proof's chunks once for every claim of a publication (DESIGN §8, form (a)).
    VLean's format allows that whitespace, and the verifier accepts it (S6).
    """
    head = header_line + dumps({"k": "set", "id": 0, "axioms": axioms})
    line = dumps(dict(opening, set=0))
    if pad_to:
        size = len(head) + len(line)
        line = line[:-2] + b" " * (-size % pad_to) + b"}\n"
    return head + line + proof_line


def split_claim(data: bytes, pad_to: int | None = CHUNK) -> dict:
    """One claim for each opening of a claim of many: {address: bytes}."""
    claim = read_claim(data)
    out = {}
    for opening in claim.openings:
        out[opening["address"]] = single_claim(claim.header_line, claim.axioms_of(opening), opening, claim.proof_line, pad_to)
    return out


# ---------------------------------------------------------------- publications

@dataclass
class Publication:
    """What one pass over a publication file found. Nothing here is checked against the proof."""

    header: dict
    base: str | None                    # the after root of the base it names, if any
    leaves: int
    bytes: int
    sha256: str
    found: dict = field(default_factory=dict)      # display name -> addresses, for the names asked for


def scan_header(path, cap: int = 1 << 16) -> dict:
    """The header of a publication, claim or list file: its first line, and nothing after it."""
    with open(path, "rb") as f:
        line = f.readline(cap)
    header = _record(line, "the first line")
    if header["k"] != "header":
        raise WireError("the first line is not a header")
    return header


def lines_of(path) -> Iterator[bytes]:
    with open(path, "rb") as f:
        yield from f


def scan_publication(path, names: Iterable[str] = ()) -> Publication:
    """Read a publication once, line by line: its header, its base, its size and SHA-256, and the leaves named."""
    want = set(names)
    sha = hashlib.sha256()
    header, base, leaves, size = None, None, 0, 0
    found = {}

    def take(rec: dict, n: int) -> None:
        """A leaf that was asked for by name. Its address goes to the verifier, so it has to be one."""
        name = rec.get("name")
        if isinstance(name, str) and name in want:
            if not _hex64(rec.get("address")):
                raise WireError(f"line {n}: a leaf without an address of 64 hexadecimal digits")
            found.setdefault(name, []).append(rec["address"])
    for n, line in enumerate(lines_of(path), start=1):
        sha.update(line)
        size += len(line)
        if n == 1:
            header = _record(line, "the first line")
            if header["k"] != "header" or header.get("kind") != "publication":
                raise WireError("not a publication: the first line is not a publication header")
            continue
        # A leaf line starts with its kind and its name; the long lines are not parsed unless they are wanted.
        if line.startswith(b'{"k":"leaf"'):
            leaves += 1
            if want:
                take(_record(line, f"line {n}"), n)
        elif line.startswith(b'{"k":"node"') or line.startswith(b'{"k":"proof"') or line.startswith(b'{"k":"set"'):
            continue
        else:
            rec = _record(line, f"line {n}")
            if rec["k"] == "leaf":                       # a leaf written with other spacing
                leaves += 1
                take(rec, n)
            elif rec["k"] == "base":
                base = rec.get("root")
                if not _hex64(base):
                    raise WireError(f"line {n}: a base without a root of 64 hexadecimal digits")
    if header is None:
        raise WireError("an empty file")
    return Publication(header, base, leaves, size, sha.hexdigest(), found)
