"""The index: a small head of records, and tables of rows (docs/DESIGN.md §5, D8).

All of it is untrusted. A record is a hint that some bytes exist. A wrong one
costs a wasted fetch, because every claim it leads to goes to the verifier and
every file is checked against its length and SHA-256 first.

The head is a recordstore store: `meta/schema`, a `vlean/keys/<keys>` record
for each set of verifier keys, and a `vlean/h6/pub/<after root>` record for
each publication. A publication's record names its tables:

  claims        76-byte rows, sorted: the first 8 bytes of a declaration's
                address, then the claim's Swarm reference (32), its SHA-256
                (32) and its length (4, big-endian)
  claim_names   text, one line for each stored claim that has a display name:
                the address, a space, the name. A lookup hint and nothing more.

An index lives in a directory (`HEAD`, `catalogue/`, `objects/`) or on Swarm,
where it is named by the owner and topic of a feed: `OWNER:TOPIC`.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import pathlib
import re
import time
from dataclasses import dataclass

from . import swarm
from .swarm import DEFAULT_CEILING, BeeBlobs, Counted, DirBlobs, FetchError, fetch, is_hex64

SCHEMA = 1
PUB = "vlean/h6/pub/"           # keys carry the hash version: an address means something else under another (DESIGN §5)
KEYS = "vlean/keys/"
CLAIM_ROW = 76
TABLES = ("claims", "claim_names", "addresses", "names")       # the tables of DESIGN §5, by the names their records have
TOPIC = "quoderat/index"        # the default topic of an index feed
FEED = re.compile(r"^(?:0x)?([0-9a-fA-F]{40}):(.+)$")
KEPT_FOR = 24 * 3600            # a reader uses the root it last resolved for this long before asking the feed again


class IndexProblem(Exception):
    """The index cannot be read, or what it holds is not in the expected shape. Never a verdict."""


# ---------------------------------------------------------------- the tables

def claims_table(rows) -> bytes:
    """The claims table from an iterable of (address, record). Rows are kept as a set and sorted."""
    out = set()
    for address, rec in rows:
        if not (is_hex64(address) and is_hex64(rec.get("ref")) and is_hex64(rec.get("sha256")) and 0 <= rec["bytes"] < 1 << 32):
            raise ValueError(f"not a claim row: {address!r} {rec!r}")
        out.add(bytes.fromhex(address)[:8] + bytes.fromhex(rec["ref"]) + bytes.fromhex(rec["sha256"]) + rec["bytes"].to_bytes(4, "big"))
    return b"".join(sorted(out))


def claims_rows(table: bytes, address: str | None = None) -> list:
    """The rows of a claims table, or those whose 8-byte key matches an address: (key, record).

    The key is a lookup key and proves nothing: a reader confirms the address from the claim itself.
    """
    if len(table) % CLAIM_ROW:
        raise IndexProblem("a claims table is not a whole number of 76-byte rows")
    key = bytes.fromhex(address)[:8] if address else None
    out = []
    for i in range(0, len(table), CLAIM_ROW):
        row = table[i:i + CLAIM_ROW]
        if key is None or row[:8] == key:
            out.append((row[:8].hex(), {"ref": row[8:40].hex(), "sha256": row[40:72].hex(), "bytes": int.from_bytes(row[72:76], "big")}))
    return out


def names_listing(pairs) -> bytes:
    """The listing of display names from an iterable of (address, name), sorted by name."""
    out = set()
    for address, name in pairs:
        if not is_hex64(address) or not name or any(c in name for c in "\n\r"):
            raise ValueError(f"not a line of the names listing: {address!r} {name!r}")
        out.add((name, address))
    return "".join(f"{address} {name}\n" for name, address in sorted(out)).encode()


def names_lines(listing: bytes) -> list:
    """(address, name) for each line of a names listing."""
    try:
        text = listing.decode("utf-8")
    except UnicodeDecodeError:
        raise IndexProblem("a names listing is not UTF-8") from None
    out = []
    for line in text.split("\n"):
        if not line:
            continue
        address, sep, name = line.partition(" ")
        if not sep or not is_hex64(address) or not name:
            raise IndexProblem("a names listing has a line that is not an address and a name")
        out.append((address, name))
    return out


# ---------------------------------------------------------------- records, as a reader takes them
#
# An index is anybody's, and a record in it can hold anything. Each record is brought to the shape PROTOCOL §3 gives
# it here, once: a field that is not of its type is absent, and the rest of the program never meets it.

ENCODING = re.compile(r"[a-z0-9][a-z0-9+._-]{0,31}")


def _count(value, top: int = 1 << 53):
    return value if type(value) is int and 0 <= value <= top else None


def _text(value, limit: int = 200):
    """A short piece of text, with its white space closed up and cut to a length."""
    if not isinstance(value, str):
        return None
    return " ".join(value.split())[:limit] or None


def _file(value, need_ref: bool = False):
    """The record of a file: its length and SHA-256, and its Swarm reference if it is stored there."""
    if not isinstance(value, dict):
        return None
    size = _count(value.get("bytes"))
    if size is None or not is_hex64(value.get("sha256")):
        return None
    out = {"bytes": size, "sha256": value["sha256"]}
    if is_hex64(value.get("ref")):
        out["ref"] = value["ref"]
    elif need_ref:
        return None
    for extra in ("rows", "chunks"):
        if _count(value.get(extra)) is not None:
            out[extra] = value[extra]
    return out


def _source(value):
    """Where a publication can be had: an address or a Swarm reference, and the file as it is served there."""
    out = _file(value)
    # An encoding this version does not read is kept, if it is a plain word: `pull` then says that it is not read.
    if out is None or not isinstance(value.get("encoding"), str) or not ENCODING.fullmatch(value["encoding"]):
        return None
    url = value.get("url")
    if isinstance(url, str) and 0 < len(url) <= 2048 and url.isascii() and url.isprintable() and " " not in url:
        out["url"] = url
    elif "ref" not in out:
        return None
    out["encoding"] = value["encoding"]
    member = value.get("member")
    if isinstance(member, str) and 0 < len(member) <= 255 and member.isprintable():
        out["member"] = member
    return out


def shaped_publication(pub: dict) -> dict:
    """A publication's record as a reader takes it. Every key is there; what the record did not give in its shape is None or empty."""
    def root(value):
        return value if is_hex64(value) else None

    origin = {}
    for key, value in list(pub["origin"].items())[:16] if isinstance(pub.get("origin"), dict) else []:
        if not isinstance(value, str):
            try:
                value = json.dumps(value, ensure_ascii=False) if isinstance(value, (int, float, list, dict)) else None
            except (ValueError, RecursionError):
                value = None
        key, value = _text(key, 64), _text(value)
        if key and value:
            origin[key] = value
    # A table's record is checked in full when the table is fetched. One that is not a record is kept as an empty one, so
    # that the fetch fails and says so: a table that cannot be read is never taken for a table that is not there.
    given = pub.get("tables")
    if given is None or isinstance(given, dict):
        # the tables this protocol names are taken whatever else the record holds, and then up to sixteen in all
        named = [n for n in TABLES if n in (given or {})] + [n for n in (given or {}) if isinstance(n, str) and n not in TABLES]
        tables = {name: _file(given[name], need_ref=True) or {} for name in named[:16]}
    else:
        tables = {"claims": {}, "claim_names": {}}
    sources = [s for s in map(_source, pub["sources"] if isinstance(pub.get("sources"), list) else []) if s][:8]
    return {"before": root(pub.get("before")), "base": root(pub.get("base")), "keys": root(pub.get("keys")),
            "wire": _count(pub.get("wire")), "hash": _count(pub.get("hash")), "decls": _count(pub.get("decls")),
            "plain": _file(pub.get("plain")), "sources": sources, "origin": origin, "tables": tables,
            "added": _text(pub.get("added"), 32)}


def shaped_keys(rec: dict) -> dict:
    """The record of a set of verifier keys as a reader takes it."""
    def texts(value, limit):
        return [t for t in (_text(v, limit) for v in (value if isinstance(value, list) else [value])) if t][:16]

    commits = [c for c in texts(rec.get("commits"), 64) if all(ch in "0123456789abcdef" for ch in c)]
    probe, given = None, rec.get("probe")
    if isinstance(given, dict) and is_hex64(given.get("address")):
        file = _file(given, need_ref=True)
        probe = dict(file, address=given["address"]) if file else None
    return {"commits": commits, "lean": texts(rec.get("lean"), 64), "advisories": texts(rec.get("advisories"), 300), "probe": probe}


# ---------------------------------------------------------------- reading

@dataclass
class Candidate:
    """A claim the index names for an address: the publication it is recorded under, and the claim's record."""

    root: str
    pub: dict
    rec: dict


class _CountedStore:
    """recordstore's bytes store, with what is read through it counted."""

    def __init__(self, inner, counted: Counted):
        self.inner, self.counted = inner, counted

    def get(self, ref):
        data = self.inner.get(ref)
        self.counted.note(len(data))
        return data

    def get_many(self, refs):
        refs = list(refs)
        many = getattr(self.inner, "get_many", None)
        out = many(refs) if many else {r: self.inner.get(r) for r in refs}
        for data in out.values():
            self.counted.note(len(data))
        return out

    def put(self, data):
        return self.inner.put(data)

    def put_many(self, datas):
        return [self.inner.put(d) for d in datas]


class Index:
    """A head of records and the store its tables and claims are read from."""

    def __init__(self, records, blobs, where: str, cache: pathlib.Path | None = None, ceiling: int = DEFAULT_CEILING, follow=None):
        self.records = records
        self.blobs = blobs
        self.where = where
        self.cache = cache
        self.ceiling = ceiling
        self._follow = follow         # for an index on a feed: asks the feed again and returns the records at its newest root
        self._pubs = None

    @property
    def root(self):
        return self.records.root

    def refresh(self) -> bool:
        """Ask the feed for a newer root. True if there was one. A directory has nothing to ask."""
        if self._follow is None:
            return False
        fresh = self._follow()
        if fresh is None or fresh.root == self.records.root:
            return False
        self.records, self._pubs = fresh, None
        return True

    def _get(self, key: str):
        try:
            return self.records.get(key)
        except KeyError:
            return None
        except Exception as e:      # recordstore's RecordUnavailable, or the network under it
            raise IndexProblem(f"the head of the index could not be read: {e}") from None

    def publications(self) -> list:
        """(after root, record) for each publication the head names."""
        if self._pubs is None:
            schema = self._get("meta/schema")
            if schema is None:
                raise IndexProblem(f"the index at {self.where} has no meta/schema record: it is empty, or it is not a quoderat index")
            if schema != {"schema": SCHEMA}:
                raise IndexProblem(f"the index has schema {json.dumps(schema)}; this version reads schema {SCHEMA}")
            pubs = []
            try:
                items = list(self.records.items(PUB))
            except Exception as e:
                raise IndexProblem(f"the head of the index could not be read: {e}") from None
            for key, pub in items:
                root = key[len(PUB):]
                if not is_hex64(root) or not isinstance(pub, dict):
                    raise IndexProblem("a record filed among the publications is not a publication record")
                pubs.append((root, shaped_publication(pub)))
            self._pubs = pubs
        return self._pubs

    def publication(self, root: str) -> dict | None:
        return dict(self.publications()).get(root)

    def keys_record(self, keys) -> dict | None:
        rec = self._get(KEYS + keys) if is_hex64(keys) else None
        return shaped_keys(rec) if isinstance(rec, dict) else None

    def table(self, root: str, pub: dict, name: str) -> bytes | None:
        """One of a publication's tables, fetched whole and checked against its record. None if it has none."""
        tables = pub.get("tables")
        rec = tables.get(name) if isinstance(tables, dict) else None
        if rec is None:
            return None
        data, _ = fetch(self.blobs, rec, f"the {name} table of the publication {root[:8]}…", self.cache, self.ceiling)
        return data

    def claims_for(self, address: str) -> tuple:
        """The claims the index names for an address, across publications. Returns (candidates, what went wrong)."""
        found, notes = [], []
        for root, pub in self.publications():
            try:
                table = self.table(root, pub, "claims")
                rows = claims_rows(table, address) if table else []
            except (FetchError, IndexProblem) as e:
                notes.append(str(e))
                continue
            found += [Candidate(root, pub, rec) for _, rec in rows]
        return found, notes

    def named(self, name: str | None = None) -> tuple:
        """Every address the index lists under a display name, or every line if no name is given.

        Returns ([(address, name, root, pub)], what went wrong). Names are hints: one name can stand for
        several declarations, and nothing ties a name here to a statement (DESIGN §5).
        """
        found, notes = [], []
        for root, pub in self.publications():
            try:
                listing = self.table(root, pub, "claim_names")
                lines = names_lines(listing) if listing else []
            except (FetchError, IndexProblem) as e:
                notes.append(str(e))
                continue
            found += [(address, n, root, pub) for address, n in lines if name is None or n == name]
        return found, notes


# ---------------------------------------------------------------- writing

class IndexWriter(Index):
    """The writer's side of an index in a directory. Nothing here uploads: `quoderat mirror push` does, when asked."""

    def start(self) -> None:
        if self.records.root is None and self._get("meta/schema") is None:
            self.records.put("meta/schema", {"schema": SCHEMA})

    def put_keys(self, keys: str, commit: str | None = None, lean: str | None = None) -> dict:
        """Name a set of verifier keys: the SHA-256 of the keys file, and a commit that carries it (D6)."""
        rec = self._get(KEYS + keys) or {"commits": [], "lean": [], "advisories": []}
        for field_, value in (("commits", commit), ("lean", lean)):
            if value and value not in rec[field_]:
                rec[field_].append(value)
        self.records.put(KEYS + keys, rec)
        return rec

    def set_probe(self, keys: str, address: str, rec: dict) -> None:
        """Name one stored claim as the probe for a set of keys: a claim known to verify under them (D6)."""
        entry = self._get(KEYS + keys)
        if entry is None:
            raise IndexProblem(f"no record for the keys {keys}")
        entry["probe"] = {"address": address, "ref": rec["ref"], "bytes": rec["bytes"], "sha256": rec["sha256"]}
        self.records.put(KEYS + keys, entry)

    def put_publication(self, root: str, record: dict) -> None:
        old = self._get(PUB + root) or {}
        record = dict(record, tables=old.get("tables", {}))       # tables are kept: they are written by add_claims
        self.records.put(PUB + root, record)
        self._pubs = None

    def add_claims(self, root: str, entries: dict) -> dict:
        """Store claims and add them to a publication's tables. `entries` is {address: (bytes, display name or None)}.

        Rows only accumulate: the new tables hold the old rows and the new ones. Returns {address: record}.
        """
        pub = self._get(PUB + root)
        if pub is None:
            raise IndexProblem(f"no record for the publication with root {root}: add it first")
        tables = pub.setdefault("tables", {})
        old_claims = self.table(root, pub, "claims") or b""
        old_names = self.table(root, pub, "claim_names") or b""
        if len(old_claims) % CLAIM_ROW:
            raise IndexProblem("the claims table is not a whole number of 76-byte rows")
        rows = {old_claims[i:i + CLAIM_ROW] for i in range(0, len(old_claims), CLAIM_ROW)}
        names = set(names_lines(old_names))
        recs = {}
        for address, (data, name) in entries.items():
            recs[address] = self.blobs.put(data)
            for one in [name] if isinstance(name, str) else name or []:     # a declaration can be asked for under two names
                if one:
                    names.add((address, one))
        table = b"".join(sorted(rows | {claims_table([(a, r)]) for a, r in recs.items()}))
        tables["claims"] = dict(self.blobs.put(table), rows=len(table) // CLAIM_ROW)
        if names:
            listing = names_listing(names)
            tables["claim_names"] = dict(self.blobs.put(listing), rows=len(names))
        self.records.put(PUB + root, pub)
        self._pubs = None
        return recs

    def commit(self, message: str) -> str:
        """Write the new head, unless the directory's head moved since this writer read it.

        Two runs that each read the head and later wrote it would lose the rows of whichever wrote first, with
        nothing said. So the head is read again under a lock, and a writer that finds another root there
        writes nothing: rows only accumulate.
        """
        pointer = getattr(self, "pointer", None)
        if pointer is None:
            return self.records.commit(message=message)
        with _locked(self.lock):
            if pointer.get() != self.base:
                raise IndexProblem(f"{self.where} was written to by another run after this one read it, so nothing was written "
                                   "here: its rows would have replaced the other run's. Run the command again")
            root = self.records.commit(message=message)
            self.base = self.records.root
            return root


@contextlib.contextmanager
def _locked(path: pathlib.Path):
    """One writer at a time through the moment the head is read again and written. Without fcntl, only the reading again."""
    try:
        import fcntl
    except ImportError:
        yield
        return
    try:
        f = open(path, "a")
    except OSError as e:
        raise IndexProblem(f"the index's directory cannot be written to: {e.strerror or e}: {path}") from None
    with f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


# ---------------------------------------------------------------- opening

def _kept_file(owner: str, topic: str) -> pathlib.Path:
    return swarm.home() / "index" / (hashlib.sha256(f"{owner}:{topic}".encode()).hexdigest()[:32] + ".json")


def _feed_root(owner: str, topic: str, url: str) -> str:
    """The newest root of an index feed. Slow: finding the newest update means asking for the one after it (S4)."""
    from recordstore import SwarmFeedPointer
    try:
        root = SwarmFeedPointer(url, topic, owner=owner).get()
    except Exception as e:
        raise IndexProblem(f"the index feed of {owner}, topic {topic!r}, could not be resolved through {url}: {e}") from None
    if root is None:
        raise IndexProblem(f"the index feed of {owner}, topic {topic!r}, has no update that {url} can find")
    kept = _kept_file(owner, topic)
    try:                                # keeping the root saves the next run a few seconds; a home that cannot be written costs only that
        kept.parent.mkdir(parents=True, exist_ok=True)
        tmp = kept.with_name(kept.name + f".tmp{os.getpid()}")
        tmp.write_text(json.dumps({"owner": owner, "topic": topic, "root": root, "at": time.time()}))
        os.replace(tmp, kept)
    except OSError:
        pass
    return root


def open_index(spec: str | None = None, *, url: str | None = None, writable: bool = False, refresh: bool = False,
               ceiling: int = DEFAULT_CEILING, counted: Counted | None = None) -> Index:
    """Open the index named by `spec`, or by QUODERAT_INDEX: `OWNER:TOPIC` of a feed, or a directory."""
    from recordstore import BeeBytesStore, DirBytesStore, FilePointer, RecordStore

    spec = spec or os.environ.get("QUODERAT_INDEX")
    if not spec:
        raise IndexProblem("no index named: set QUODERAT_INDEX, or pass --index, to OWNER:TOPIC of an index feed or to a directory")
    counted = counted or Counted()
    cache = swarm.home() / "objects"
    feed = FEED.match(spec)
    if feed:
        if writable:
            raise IndexProblem("an index is built in a directory and then pushed: name a directory")
        owner, topic = feed.group(1).lower(), feed.group(2)
        url = (url or swarm.bee_url()).rstrip("/")
        head = _CountedStore(BeeBytesStore(url), counted)
        kept = _kept_file(owner, topic)
        root = None
        if not refresh and kept.is_file():
            try:
                saved = json.loads(kept.read_text())
                if time.time() - saved["at"] < KEPT_FOR and is_hex64(saved["root"]):
                    root = saved["root"]
            except (ValueError, KeyError, TypeError, OSError):
                root = None
        asked = root is None
        if root is None:
            root = _feed_root(owner, topic, url)

        def follow():
            nonlocal asked
            if asked:                       # the feed was asked in this run already
                return None
            asked = True
            return RecordStore.at(_feed_root(owner, topic, url), head)

        return Index(RecordStore.at(root, head), BeeBlobs(url, counted), f"the feed of {owner}, topic {topic!r}, through {url}",
                     cache, ceiling, follow)

    path = pathlib.Path(spec).expanduser()
    if not writable and not (path / "HEAD").is_file():
        raise IndexProblem(f"no index at {path}: it has no HEAD file")
    path.mkdir(parents=True, exist_ok=True)
    blobs = DirBlobs(path / "objects", counted)
    head = _CountedStore(DirBytesStore(str(path / "catalogue"), addressing="swarm"), counted)
    pointer = FilePointer(str(path / "HEAD"))
    where = f"the directory {path}"
    if writable:
        writer = IndexWriter(RecordStore(head, pointer=pointer), blobs, where, None, ceiling)
        # the head this writer builds on is the one its records were read at: read once, so nothing can come between
        writer.pointer, writer.lock, writer.base = pointer, path / "HEAD.lock", writer.records.root
        writer.start()
        return writer
    try:
        root = pointer.get()
    except Exception as e:              # a HEAD file that is not text, or cannot be read
        raise IndexProblem(f"the HEAD file of the index at {path} could not be read: {type(e).__name__}") from None
    if root is not None and not is_hex64(root):
        raise IndexProblem(f"the HEAD file of the index at {path} does not hold a root")
    return Index(RecordStore.at(root, head), blobs, where, None, ceiling)
