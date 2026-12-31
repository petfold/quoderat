"""A publication in the local cache (docs/DESIGN.md §6, step 4).

The index stores claims for some declarations of a publication and lists the
publication itself by where it can be had (D8, D9). `pull` fetches it, checks
it against the record and keeps it under `QUODERAT_HOME/publications`. With it
there, `vlean open` can make a claim for any declaration in it on this
machine, and the verifier decides as it does for a stored claim.

The record is untrusted and so is the place it names. What is fetched is
capped at the length the record gives, unpacked as a stream to no more than
the length it gives for the plain file, and kept only if both SHA-256 values
match (THREATS T3, T13). Nothing is ever extracted from an archive by name.
"""

from __future__ import annotations

import gzip
import hashlib
import http.client
import os
import pathlib
import tarfile
import urllib.error
import urllib.parse
import urllib.request
import zlib

from . import swarm, wire
from .swarm import is_hex64

DEFAULT_CEILING = 2 << 30         # the largest publication fetched or unpacked without being asked. Mathlib's is 0.4 GB.
BLOCK = 1 << 20


class PullProblem(Exception):
    """A publication could not be fetched, or what came is not what its record names."""


def cached_path(root: str) -> pathlib.Path:
    return swarm.home() / "publications" / f"{root}.vlean"


def _plain(pub: dict) -> tuple:
    plain = pub.get("plain") if isinstance(pub, dict) else None
    if not isinstance(plain, dict) or type(plain.get("bytes")) is not int or plain["bytes"] < 0 or not is_hex64(plain.get("sha256")):
        raise PullProblem("the publication's record does not give the length and SHA-256 of the file")
    return plain["bytes"], plain["sha256"]


def digest(path) -> tuple:
    sha, size = hashlib.sha256(), 0
    with open(path, "rb") as f:
        while block := f.read(BLOCK):
            sha.update(block)
            size += len(block)
    return size, sha.hexdigest()


def check_cached(root: str, pub: dict) -> str | None:
    """Why the cached copy of a publication cannot be used, or None. It is hashed on every use: being there proves nothing."""
    path = cached_path(root)
    try:
        size, sha = _plain(pub)
        if path.stat().st_size != size or digest(path)[1] != sha:
            return f"the cached publication {root} does not match its record: pull it again"
    except PullProblem as e:
        return str(e)
    except OSError as e:
        return f"the cached publication {root} could not be read: {e}"
    return None


def _copy(src, dst, cap: int, what: str) -> tuple:
    """Copy a stream to a file, refusing more than `cap` bytes. Returns (length, SHA-256)."""
    sha, size = hashlib.sha256(), 0
    while block := src.read(BLOCK):
        size += len(block)
        if size > cap:
            raise PullProblem(f"{what} is longer than the {cap:,} bytes its record names")
        sha.update(block)
        dst.write(block)
    return size, sha.hexdigest()


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    """An address an index named is https, and stays https when the server sends the reader elsewhere (THREATS T17)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme.lower() != "https":
            raise PullProblem("the server sent the reader on to an address that is not https, which is not followed on an index's word")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(where: str, https_only: bool):
    """Ask the network for an address. The one place that does, so that a test can stand in for it."""
    opener = urllib.request.build_opener(_HttpsOnly) if https_only else urllib.request.build_opener()
    return opener.open(where, timeout=120)


def _open_source(where: str, by_user: bool):
    """A readable stream for a place a publication can be had: an https address, or a file or address the user gave."""
    scheme = urllib.parse.urlsplit(where).scheme.lower()
    if scheme in ("http", "https") and (by_user or scheme == "https"):
        try:
            return _get(where, https_only=not by_user)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise PullProblem(f"{where} could not be fetched: {e or type(e).__name__}") from None
    if by_user and scheme in ("", "file"):
        try:
            return open(urllib.parse.urlsplit(where).path if scheme == "file" else where, "rb")
        except OSError as e:
            raise PullProblem(f"{where} could not be read: {e}") from None
    raise PullProblem(f"{where}: only https addresses are fetched on an index's word (give your own copy with --from)")


def _unpack(packed: pathlib.Path, source: dict, out: pathlib.Path, cap: int) -> tuple:
    """Unpack a fetched file to `out` as a stream, to no more than `cap` bytes. Returns (length, SHA-256)."""
    encoding = source.get("encoding", "identity")
    what = "what the file unpacks to"
    try:
        with open(out, "wb") as dst:
            if encoding == "identity":
                with open(packed, "rb") as src:
                    return _copy(src, dst, cap, "the file")
            if encoding == "gzip":
                with gzip.open(packed, "rb") as src:
                    return _copy(src, dst, cap, what)
            if encoding == "tar+gzip":
                member = source.get("member")
                with tarfile.open(packed, "r|gz") as tar:
                    for entry in tar:
                        # The member is found by its file name and read as bytes. Nothing is extracted to a path
                        # the archive names.
                        if entry.isfile() and isinstance(member, str) and pathlib.PurePosixPath(entry.name).name == member:
                            return _copy(tar.extractfile(entry), dst, cap, what)
                raise PullProblem(f"the archive has no file named {member!r}")
    except (OSError, EOFError, ValueError, zlib.error, tarfile.TarError, gzip.BadGzipFile) as e:
        raise PullProblem(f"the fetched file could not be unpacked as {encoding}: {e or type(e).__name__}") from None
    raise PullProblem(f"a source with the encoding {encoding!r} is not read by this version")


def pull(index, root: str, *, source_given: str | None = None, ceiling: int = DEFAULT_CEILING, say=print) -> pathlib.Path:
    """Fetch the publication with after root `root` into the cache, checked against its record. Returns its path."""
    if not is_hex64(root):
        raise PullProblem("a publication is named by its after root, 64 hexadecimal digits: `quoderat index show` lists them")
    pub = index.publication(root)
    if pub is None:
        raise PullProblem(f"the index lists no publication with root {root}")
    size, sha = _plain(pub)
    if size > ceiling:
        raise PullProblem(f"the publication is {size:,} bytes, above the ceiling of {ceiling:,} (--max-bytes raises it)")
    target = cached_path(root)
    if target.is_file() and check_cached(root, pub) is None:
        say(f"publication  {root}   {size:,} bytes   sha256 {sha}   already in {target}")
        return target
    sources = [s for s in pub.get("sources") or [] if isinstance(s, dict) and isinstance(s.get("url"), str)]
    if source_given is not None and not source_given.strip():
        raise PullProblem("--from needs a file or an address")
    if source_given is not None:
        # The user's own copy may be the file as a recorded source serves it, or the plain file itself.
        sources = sources + [{"url": source_given, "bytes": size, "sha256": sha, "encoding": "identity"}]
        try:
            length = os.stat(source_given).st_size
            sources.sort(key=lambda s: s.get("bytes") != length)        # the shape with the file's length is tried first
        except OSError:
            pass
    if not sources:
        raise PullProblem("the index names no place where this publication can be had (give your own copy with --from)")
    target.parent.mkdir(parents=True, exist_ok=True)
    packed = target.with_name(target.name + f".fetched{os.getpid()}")
    plain = target.with_name(target.name + f".tmp{os.getpid()}")
    problems = []
    try:
        for source in sources:
            where = source["url"] if source_given is None else source_given
            try:
                if type(source.get("bytes")) is not int or not is_hex64(source.get("sha256")):
                    raise PullProblem("the record of this source does not give its length and SHA-256")
                if source["bytes"] > ceiling:
                    raise PullProblem(f"the file is {source['bytes']:,} bytes, above the ceiling of {ceiling:,} (--max-bytes raises it)")
                say(f"fetching     {where}   {source['bytes']:,} bytes, {source.get('encoding', 'identity')}")
                with _open_source(where, by_user=source_given is not None) as src, open(packed, "wb") as dst:
                    try:
                        got = _copy(src, dst, source["bytes"], "the file")
                    except (OSError, urllib.error.URLError, http.client.HTTPException) as e:
                        raise PullProblem(f"the fetch broke off: {e}") from None
                if got != (source["bytes"], source["sha256"]):
                    raise PullProblem(f"{got[0]:,} bytes with SHA-256 {got[1]} came, and the record names "
                                      f"{source['bytes']:,} bytes with SHA-256 {source['sha256']}")
                if _unpack(packed, source, plain, size) != (size, sha):
                    raise PullProblem("the fetched file does not unpack to the publication its record names")
                header = wire.scan_header(plain)
                if header.get("kind") != "publication" or header.get("after") != root:
                    raise PullProblem(f"the file is not a publication with the after root {root}")
                os.replace(plain, target)
                say(f"publication  {root}   {size:,} bytes   sha256 {sha}   in {target}")
                return target
            except (PullProblem, wire.WireError) as e:
                problems.append(f"{where}: {e}")
    finally:
        for leftover in (packed, plain):
            leftover.unlink(missing_ok=True)
    raise PullProblem("the publication was not fetched\n" + "\n".join(problems))
