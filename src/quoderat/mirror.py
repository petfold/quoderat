"""The writer's side (docs/DESIGN.md §7): an index built in a directory, then pushed.

A mirror is built on local disk first: records for publications, claims made
with `vlean open` and checked with `vlean verify`, and the tables. Nothing
here touches a network until `push` is told to upload, and that spends
postage: ask the batch's owner first.

A claim is recorded only after the verifier on this machine accepted it
unconditionally. That check is the writer's care for its readers and not
something a reader relies on: a reader runs the verifier again.
"""

from __future__ import annotations

import datetime
import gzip
import hashlib
import pathlib
import tarfile
import tempfile
from dataclasses import dataclass, field

from . import swarm, wire
from .index import TOPIC, IndexWriter, claims_rows, shaped_publication
from .resolve import Axioms
from .vlean import EMPTY_ROOT, Verifier, Vlean


class MirrorProblem(Exception):
    """The writer cannot do what was asked."""


def today() -> str:
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def name_verifier(vlean: Vlean, keys_file=None, commit: str | None = None, keys_only: bool = False) -> Verifier:
    """The verifier every record written here names: the SHA-256 of its keys file and a commit that carries it (D6).

    `keys_only` is for a run that files claims under a record that exists: it needs the keys, to see that they
    are the record's, and writes no commit.
    """
    local = vlean.identity()
    given = hashlib.sha256(pathlib.Path(keys_file).read_bytes()).hexdigest() if keys_file else None
    if given and local.keys and given != local.keys:
        raise MirrorProblem(f"--keys-file has the keys {given}, and the checkout this vlean was built in has {local.keys}: "
                            "a verifier is named by its own keys")
    keys = given or local.keys
    commit = (commit or local.commit or "").strip().lower()
    if not keys or not (commit or keys_only):
        raise MirrorProblem("the verifier has no name: run a vlean built inside its checkout, or pass --keys-file"
                            + ("" if keys_only else " and --commit"))
    if len(commit) > 64 or any(c not in "0123456789abcdef" for c in commit):
        raise MirrorProblem("--commit is a commit's id in hexadecimal: a tag or a branch does not say which source, and a reader would drop it")
    return Verifier(local.binary, keys, commit, "given" if keys_file else local.source)


def same_keys(writer: IndexWriter, root: str, verifier: Verifier) -> None:
    """A claim is filed under its publication's record, which names one set of keys: those of the verifier that checked it (D6).

    A claim made under other keys and filed here would be rejected by every reader whose verifier has the
    recorded keys, and the probe would tell that reader that the keys match: a `rejected` for a claim that is
    only misfiled.
    """
    recorded = (writer.publication(root) or {}).get("keys")
    if recorded != verifier.keys:
        raise MirrorProblem(f"the publication with root {root} is recorded under the verifier keys {recorded}, and the verifier "
                            f"here has {verifier.keys}: a claim this one accepts does not belong in that record")


def _digest(path) -> tuple:
    sha, size = hashlib.sha256(), 0
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            sha.update(block)
            size += len(block)
    return size, sha.hexdigest()


def _unpacked_digest(packed: pathlib.Path, encoding: str, member: str | None) -> str | None:
    """The SHA-256 of what a packed source unpacks to, read as a stream. Nothing is written to disk."""
    sha = hashlib.sha256()
    if encoding == "gzip":
        with gzip.open(packed, "rb") as f:
            while block := f.read(1 << 20):
                sha.update(block)
        return sha.hexdigest()
    if encoding == "tar+gzip":
        with tarfile.open(packed, "r|gz") as tar:
            for entry in tar:
                if entry.isfile() and pathlib.PurePosixPath(entry.name).name == member:
                    f = tar.extractfile(entry)
                    while block := f.read(1 << 20):
                        sha.update(block)
                    return sha.hexdigest()
        return None
    return _digest(packed)[1]


def add_publication(writer: IndexWriter, verifier: Verifier, path, *, url: str | None = None, packed=None,
                    origin: dict | None = None, lean: str | None = None) -> tuple:
    """Write the record of a publication from a local copy of it. The publication itself is listed, not stored.

    With `url`, the record names where the file can be had and the length and SHA-256 of the file as served
    there (`packed`). A reader can then recognise the right bytes wherever they come from (DESIGN §4).
    """
    path = pathlib.Path(path)
    pub = wire.scan_publication(path)
    root = pub.header.get("after")
    if not swarm.is_hex64(root):
        raise MirrorProblem(f"{path}: the header has no after root")
    old = writer.publication(root)
    if old and old["keys"] != verifier.keys and any(rec.get("rows") for rec in old["tables"].values()):
        raise MirrorProblem(f"the publication with root {root} is recorded under the verifier keys {old['keys']} and has claims "
                            f"that were checked under them. The verifier here has {verifier.keys}: its claims need an index of their own")
    sources = []
    if url:
        if not url.lower().startswith("https://"):
            raise MirrorProblem(f"--url {url}: a reader fetches only https addresses on an index's word")
        packed = pathlib.Path(packed) if packed else path
        name = packed.name
        encoding = "tar+gzip" if name.endswith((".tar.gz", ".tgz")) else "gzip" if name.endswith(".gz") else "identity"
        size, sha = _digest(packed)
        source = {"url": url, "bytes": size, "sha256": sha, "encoding": encoding}
        if encoding == "tar+gzip":
            source["member"] = path.name
        if _unpacked_digest(packed, encoding, path.name) != pub.sha256:
            raise MirrorProblem(f"{packed} does not unpack to the bytes of {path}")
        sources.append(source)
    record = {
        "before": pub.header.get("before"), "base": pub.base, "keys": verifier.keys,
        "wire": pub.header.get("version"), "hash": pub.header.get("hash_version"), "decls": pub.leaves,
        "plain": {"bytes": pub.bytes, "sha256": pub.sha256},
        "sources": sources, "origin": origin or {}, "added": today(),
    }
    if old:      # what an earlier run recorded is kept: its sources, unless this one names the same address, and its origin
        record["sources"] = [s for s in old["sources"] if s.get("url") != url] + sources
        record["origin"] = {**old["origin"], **record["origin"]}
        record["added"] = old["added"] or record["added"]
    # The writer writes nothing that its own reader would drop (PROTOCOL §3), and says so now and not to a reader later.
    taken = shaped_publication(record)
    for part, option in (("sources", "--url"), ("origin", "--origin")):
        if taken[part] != record[part]:
            raise MirrorProblem(f"a reader would not take the {part} of this record as they would stand, with what {option} adds: "
                                f"{len(record[part])} of them, read as {len(taken[part])} (PROTOCOL §3 gives the limits)"
                                if len(taken[part]) != len(record[part]) else
                                f"a reader would not take what {option} gives as it stands: {record[part]!r} would be read as {taken[part]!r}")
    writer.put_keys(verifier.keys, verifier.commit, lean)
    writer.put_publication(root, record)
    return root, record


@dataclass
class Made:
    """What became of the claims that were asked for."""

    root: str
    stored: list = field(default_factory=list)           # (name, address, record)
    refused: list = field(default_factory=list)          # (name, address, why the verifier did not accept)
    missing: list = field(default_factory=list)          # names the publication does not have
    ambiguous: list = field(default_factory=list)        # names with more than one address in the publication


def add_claims(writer: IndexWriter, vlean: Vlean, verifier: Verifier, publication, names, axioms: Axioms, bases=()) -> Made:
    """Make a padded claim for each named declaration of a publication, check each, and record those accepted.

    `vlean open` writes one claim with an opening for every address; it is split into one claim per opening,
    padded so that the proof starts on a chunk boundary (D9, form (a)). Each goes to `vlean verify` before it
    is recorded. A declaration the verifier does not accept on its own, such as an inductive type, is left out.
    """
    names = list(dict.fromkeys(names))
    pub = wire.scan_publication(publication, names)
    root = pub.header.get("after")
    if pub.header.get("before") != EMPTY_ROOT:
        raise MirrorProblem("this publication does not start from the empty tree: claims from it would be conditional (D14)")
    if writer.publication(root) is None:
        raise MirrorProblem(f"no record for the publication with root {root}: add it first with `quoderat mirror pub`")
    same_keys(writer, root, verifier)
    made = Made(root)
    wanted = {}                     # address -> every name asked for that stands for it
    for name in names:
        addresses = sorted(set(pub.found.get(name, [])))
        if not addresses:
            made.missing.append(name)
        elif len(addresses) > 1:
            made.ambiguous.append(name)
        else:
            wanted.setdefault(addresses[0], []).append(name)
    if not wanted:
        return made
    with tempfile.TemporaryDirectory(prefix="quoderat-") as scratch:
        tmp = pathlib.Path(scratch)
        out = tmp / "opened.vclaim"
        run = vlean.open(publication, [f"address={a}" for a in wanted], out, bases)
        if run.exit != 0 or not out.is_file():
            raise MirrorProblem(f"vlean open did not write a claim (exit {run.exit}): {run.reason}")
        claims = wire.split_claim(out.read_bytes())
        accepted = {}
        one = tmp / "one.vclaim"
        for address, called in wanted.items():
            name = ", ".join(called)
            data = claims.get(address)
            if data is None:
                made.refused.append((name, address, "vlean open wrote no opening for it"))
                continue
            one.write_bytes(data)
            v = vlean.verify(one, address, axioms.addresses)
            if not v.unconditional_for(address, axioms.addresses):
                made.refused.append((name, address, v.shortfall(address, axioms.addresses) if v.accepted else v.reason))
            elif v.after != root:
                made.refused.append((name, address, f"the verifier names the after root {v.after}, and the publication's header {root}"))
            else:
                accepted[address] = (data, called)
    recs = writer.add_claims(root, accepted)
    made.stored = [(", ".join(called), address, recs[address]) for address, (_, called) in accepted.items()]
    return made


def add_claim_file(writer: IndexWriter, vlean: Vlean, verifier: Verifier, path, axioms: Axioms, name: str | None = None,
                   probe: bool = False) -> tuple:
    """Record a claim that already exists as a file, byte for byte, after the verifier accepted it.

    With `probe`, it also becomes the probe claim for this verifier's keys: the claim a reader runs to tell
    a bad claim from a verifier built with other keys (D6).
    """
    data = pathlib.Path(path).read_bytes()
    claim = wire.read_claim(data)
    if claim.kind != "claim" or claim.before != EMPTY_ROOT:
        raise MirrorProblem("only claims from the empty tree are recorded (D14)")
    if len(claim.openings) != 1:
        raise MirrorProblem(f"{path} has {len(claim.openings)} openings: record one claim for each")
    address, root = claim.openings[0]["address"], claim.after
    if writer.publication(root) is None:
        raise MirrorProblem(f"no record for the publication with root {root}: add it first with `quoderat mirror pub`")
    same_keys(writer, root, verifier)
    v = vlean.verify(path, address, axioms.addresses)
    if not v.unconditional_for(address, axioms.addresses):
        raise MirrorProblem(f"the verifier did not accept {path} unconditionally: "
                            + (v.shortfall(address, axioms.addresses) if v.accepted else v.reason))
    if v.after != root:
        raise MirrorProblem(f"the verifier names the after root {v.after} for {path}, and the file's header {root}: it is not recorded")
    rec = writer.add_claims(root, {address: (data, name)})[address]
    if probe:
        writer.set_probe(verifier.keys, address, rec)
    return address, root, rec


# ---------------------------------------------------------------- pushing a directory to Swarm

@dataclass
class Plan:
    """What pushing an index would put on Swarm, counted offline."""

    root: str
    objects: dict                 # reference -> (what it is, bytes)
    chunks: set                   # the address of every chunk of every object, shared ones once
    head: list                    # (reference, bytes) of each blob of the head
    head_stamps: int

    @property
    def bytes(self) -> int:
        return sum(n for _, n in self.objects.values())

    @property
    def stamps(self) -> int:
        return len(self.chunks) + self.head_stamps + 1          # and one for the feed's update


def plan_push(index) -> Plan:
    """Everything the head leads to: tables, claims and the head's own blobs, with every chunk address computed."""
    from swarmfs.splitter import redundancy_for
    from swarmfs.stamps import stamped_chunks

    objects, chunks = {}, set()

    def take(rec, what):
        if not swarm.is_hex64(rec.get("ref")) or type(rec.get("bytes")) is not int:
            raise MirrorProblem(f"the record of {what} does not give a reference and a length: the directory is damaged")
        if rec["ref"] in objects:
            return
        data = index.blobs.read(rec["ref"], cap=rec["bytes"])
        ref, addresses = swarm.split(data)
        if ref != rec["ref"] or len(data) != rec["bytes"]:
            raise MirrorProblem(f"{what} {rec['ref']} is not what its record says: the directory is damaged")
        objects[ref] = (what, len(data))
        chunks.update(addresses)

    for root, pub in index.publications():
        for name, rec in sorted(pub.get("tables", {}).items()):
            take(rec, f"the {name} table")
        table = index.table(root, pub, "claims") or b""
        for _, rec in claims_rows(table):
            take(rec, "claim")
    head, head_stamps = [], 0
    store = index.records.blobs
    for _, ref in index.records.refs_under(""):
        if ref in {r for r, _ in head}:
            continue
        size = len(store.get(ref))
        head.append((ref, size))
        # recordstore sends a blob of one chunk at level 1: the chunk and two copies (DESIGN §5)
        head_stamps += stamped_chunks(max(1, -(-size // wire.CHUNK)), redundancy=redundancy_for(size))
    return Plan(index.root, objects, chunks, head, head_stamps)


def bucket_fit(chunks: set, buckets: dict) -> tuple:
    """Would these chunks fit a batch as it is now? (fullest bucket after, slots a bucket has).

    `buckets` is a node's answer to GET /stamps/<batch>/buckets. A chunk goes to the bucket its address
    starts with, and a batch is full when any one bucket is (DESIGN §4).
    """
    depth, bucket_depth = buckets["depth"], buckets["bucketDepth"]
    load = {b["bucketID"]: b["collisions"] for b in buckets["buckets"]}
    for address in chunks:
        bucket = int(address[:8], 16) >> (32 - bucket_depth)
        load[bucket] = load.get(bucket, 0) + 1
    return max(load.values(), default=0), 1 << (depth - bucket_depth)


def push(index, plan: Plan, url: str, signer: str, topic: str = TOPIC, batch: str = "auto", say=print) -> str:
    """Upload what the plan lists and point the feed at the head. Spends postage on the node at `url`.

    Files go up as bare blobs at redundancy level 0, and each must come back under the reference computed
    from its bytes (D7). The head's blobs go as recordstore sends them. The feed is moved last, so a reader
    sees the old index or the whole new one. Everything that can fail without spending is tried first: the
    key, the signing library and the batch. Returns the feed's owner address.
    """
    from recordstore import BeeBytesStore, SwarmFeedPointer

    key = signer.lower().removeprefix("0x")
    if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
        raise MirrorProblem("the feed's key is not 32 bytes in hex")
    batch = batch.strip()
    sent, stage, secrets, owner = 0, "the files", {signer: "<the key>", key: "<the key>", batch: "<the batch>"}, None
    secrets.pop("auto", None)
    try:
        bee = BeeBytesStore(url, batch)
        secrets[str(bee.batch)] = "<the batch>"
        pointer = SwarmFeedPointer(url, topic, signer=key, postage_batch_id=bee.batch)
        owner = pointer.owner
        for ref, (what, size) in plan.objects.items():
            data = index.blobs.read(ref, cap=size)
            if len(data) != size or swarm.split(data)[0] != ref:       # before it is sent: postage is spent on what was counted
                raise MirrorProblem(f"{what} {ref} is not the file that was counted: it changed on disk, and was not sent")
            got = swarm.upload(data, url, bee.batch)
            if got != ref:
                raise MirrorProblem(f"{what} went up as {got}, not {ref}")
            sent += 1
        say(f"uploaded {len(plan.objects)} objects")
        stage, store = "the head", index.records.blobs
        for ref, size in plan.head:
            data = store.get(ref)
            if len(data) != size or swarm.split(data)[0] != ref:
                raise MirrorProblem(f"a blob of the head, {ref}, is not the one that was counted: it changed on disk, and was not sent")
            got = bee.put(data)
            if got != ref:
                raise MirrorProblem(f"a blob of the head went up as {got}, not {ref}")
        stage = "the feed"
        pointer.set(plan.root)
    except Exception as e:
        why = hidden(str(e), secrets)
        if stage != "the feed":
            raise MirrorProblem(f"the push stopped at {stage}, after {sent} of {len(plan.objects)} files, and the feed was not moved: {why}") from None
        # The update was sent. A node can store it and still answer with an error, so "not moved" would be a guess.
        try:
            now = SwarmFeedPointer(url, topic, owner=owner).get()
            seen = f"the feed gives {now}" + (", which is the new head" if now == plan.root else ", which is not the new head")
        except Exception as again:
            seen = f"the feed could not be read back ({type(again).__name__})"
        raise MirrorProblem(f"every file and the head went up, and the node answered the feed's update with an error: {why}. "
                            f"Whether the feed moved is not known from that answer. Asked through the same node, {seen}. "
                            "Pushing again sends the update again") from None
    say(f"head {plan.root} published")
    return owner


def hidden(text: str, secrets: dict) -> str:
    """A message from a library or a node, with the feed's key and the batch's id taken out: neither is printed (CLAUDE.md)."""
    forms = {}
    for secret, word in secrets.items():
        for form in (secret, secret.strip(), secret.lower(), secret.strip().lower(), secret.strip().lower().removeprefix("0x")):
            if len(form) >= 16:
                forms[form] = forms[form.upper()] = word
    for form in sorted(forms, key=lambda f: (-len(f), f)):      # the longest first, or the 0x before a key would be left standing
        text = text.replace(form, forms[form])
    return text
