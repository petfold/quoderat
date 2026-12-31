"""Bytes by Swarm reference: where they are read from, how they are checked, where they are kept.

Every fetched file is hostile input until it has the length and the SHA-256
its record names (THREATS T3, T13). A Swarm reference is not evidence either:
a gateway is not trusted to return the bytes it names.

Two places serve bytes by reference: a Bee node or gateway over HTTP, and a
directory in which each file is named by the reference its bytes have. The
directory is an offline mirror of what a node would serve. It is what the
tests read and what a mirror is built in before any of it is uploaded.
"""

from __future__ import annotations

import hashlib
import http.client
import os
import pathlib
import re
import urllib.error
import urllib.request

DEFAULT_CEILING = 16 << 20       # the largest object fetched without being asked (THREATS T13). A claim is 0.6 MB.
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class FetchError(Exception):
    """A fetch that did not yield the recorded bytes. Never a verdict on a claim."""


def home() -> pathlib.Path:
    return pathlib.Path(os.environ.get("QUODERAT_HOME") or pathlib.Path.home() / ".local/share/quoderat")


def bee_url() -> str:
    return (os.environ.get("QUODERAT_BEE_URL") or os.environ.get("BEE_API_URL") or "http://localhost:1633").rstrip("/")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_hex64(value) -> bool:
    return isinstance(value, str) and bool(HEX64.match(value))


def split(data: bytes) -> tuple:
    """The Swarm reference of `data` as a bare blob at redundancy level 0, and the addresses of its chunks. Offline."""
    import swarmfs
    root, chunks = swarmfs.split(data)
    return root.hex(), {a.hex() for a in chunks}


def record_of(data: bytes) -> dict:
    """What is recorded for a stored object: reference, length, chunk count and SHA-256 (CLAUDE.md, hard rules)."""
    ref, chunks = split(data)
    return {"ref": ref, "bytes": len(data), "chunks": len(chunks), "sha256": sha256(data)}


class Counted:
    """What a reader asked for, so a report can say how much was fetched."""

    def __init__(self):
        self.requests = 0
        self.bytes = 0

    def note(self, nbytes: int) -> None:
        self.requests += 1
        self.bytes += nbytes


class DirBlobs:
    """Files named by the Swarm reference of their bytes."""

    def __init__(self, path, counted: Counted | None = None):
        self.path = pathlib.Path(path)
        self.counted = counted or Counted()
        self.where = f"the directory {self.path}"

    def _file(self, ref: str) -> pathlib.Path:
        if not is_hex64(ref):
            raise FetchError(f"not a Swarm reference: {ref!r}")
        return self.path / ref

    def has(self, ref: str) -> bool:
        return self._file(ref).is_file()

    def read(self, ref: str, cap: int, offset: int = 0, length: int | None = None) -> bytes:
        """The bytes behind `ref`, or `length` of them from `offset`. More than `cap` bytes is refused."""
        try:
            with open(self._file(ref), "rb") as f:
                f.seek(offset)
                data = f.read(cap + 1 if length is None else min(length, cap + 1))
        except OSError:
            raise FetchError(f"fetch failed: {ref} is not in {self.where}") from None
        if len(data) > cap:
            raise FetchError(f"fetch refused: {ref} is larger than the {cap:,} bytes allowed for it")
        self.counted.note(len(data))
        return data

    def put(self, data: bytes) -> dict:
        """Store bytes under the reference they would have on Swarm. Returns their record."""
        rec = record_of(data)
        self.path.mkdir(parents=True, exist_ok=True)
        target = self.path / rec["ref"]
        if not target.exists():
            tmp = target.with_name(target.name + f".tmp{os.getpid()}")
            tmp.write_bytes(data)
            os.replace(tmp, target)
        return rec


class BeeBlobs:
    """A Bee node or a gateway: `GET /bytes/<reference>`, whole or by range. Readers need no postage."""

    def __init__(self, url: str, counted: Counted | None = None, timeout: float = 120.0):
        self.url = url.rstrip("/")
        self.counted = counted or Counted()
        self.timeout = timeout
        self.where = self.url

    def read(self, ref: str, cap: int, offset: int = 0, length: int | None = None) -> bytes:
        if not is_hex64(ref):
            raise FetchError(f"not a Swarm reference: {ref!r}")
        headers = {}
        if offset or length is not None:
            last = "" if length is None else str(offset + length - 1)
            # Without the second header Bee fetches 256 KiB for any range and waits for it (S4 §8).
            headers = {"Range": f"bytes={offset}-{last}", "Swarm-Lookahead-Buffer-Size": "0"}
        want = cap + 1 if length is None else min(length, cap + 1)
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{self.url}/bytes/{ref}", headers=headers), timeout=self.timeout) as r:
                data = r.read(want)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise FetchError(f"fetch failed: {ref} from {self.url}: {e or type(e).__name__}") from None
        if len(data) > cap:
            raise FetchError(f"fetch refused: {ref} is larger than the {cap:,} bytes allowed for it")
        self.counted.note(len(data))
        return data


def fetch(blobs, rec, what: str, cache: pathlib.Path | None = None, ceiling: int = DEFAULT_CEILING) -> tuple:
    """A whole object, checked against its record. Returns (bytes, where they came from).

    The record gives a reference, a length and a SHA-256. The fetch is capped
    at the length, and the bytes are used only if both match. A file in the
    cache is checked the same way: it is named by SHA-256 and proves nothing
    by being there.
    """
    if not isinstance(rec, dict) or not is_hex64(rec.get("ref")) or not is_hex64(rec.get("sha256")) \
            or type(rec.get("bytes")) is not int or rec["bytes"] < 0:
        raise FetchError(f"{what}: its record does not give a reference, a length and a SHA-256")
    if rec["bytes"] > ceiling:
        raise FetchError(f"{what}: its record names {rec['bytes']:,} bytes, above the ceiling of {ceiling:,} (--max-bytes raises it)")
    cached = cache / rec["sha256"] if cache else None
    if cached and cached.is_file() and cached.stat().st_size == rec["bytes"]:
        data = cached.read_bytes()
        if sha256(data) == rec["sha256"]:
            return data, "the local cache"
    data = blobs.read(rec["ref"], cap=rec["bytes"])
    if len(data) != rec["bytes"]:
        raise FetchError(f"{what}: {len(data):,} bytes fetched, its record says {rec['bytes']:,}")
    if sha256(data) != rec["sha256"]:
        raise FetchError(f"{what}: the SHA-256 of the fetched bytes does not match its record")
    if cached:
        try:                            # the cache saves a fetch next time; a home that cannot be written costs only that
            cache.mkdir(parents=True, exist_ok=True)
            tmp = cached.with_name(cached.name + f".tmp{os.getpid()}")
            tmp.write_bytes(data)
            os.replace(tmp, cached)
        except OSError:
            pass
    return data, blobs.where


def upload(data: bytes, url: str, batch: str = "auto") -> str:
    """One file to Swarm as a bare blob at redundancy level 0 (D7). This spends postage: ask first.

    The level is named in the call, since swarmfs defaults to 2. The node must
    return the reference computed offline, or the upload is reported as failed
    (THREATS T12).
    """
    import fsspec
    expected, _ = split(data)
    fs = fsspec.filesystem("bzz", api_url=url, stamp=batch, redundancy=0)
    got = fs.put_blob(data)
    got = got.hex() if isinstance(got, bytes) else got
    if got != expected:
        raise RuntimeError(f"the node returned reference {got}, not {expected} as computed from the bytes")
    return got
