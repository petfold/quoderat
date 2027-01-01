"""The command line (docs/DESIGN.md §10).

    quoderat check SELECTOR (--standard-axioms | --no-axioms | --allow-axiom H…) [--module MOD [--project DIR] | --export FILE]
    quoderat claim SELECTOR -o FILE
    quoderat pull ROOT [--from FILE_OR_URL]
    quoderat index show | names | root | prove KEY
    quoderat axioms (--module MOD [--project DIR] | --export FILE)
    quoderat mirror pub | claims | claim | push

A selector is a display name or address=H. Exit codes of `check`: 0 accepted
unconditionally, 1 rejected by the verifier, 2 no result. A command that is
stopped by a signal ends with 128 plus the signal's number, as a shell counts it.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import pathlib
import re
import signal
import sys
import traceback
import unicodedata

from . import __version__, mirror, pull, swarm
from .index import TOPIC, IndexProblem, open_index
from .resolve import PAD, Axioms, NoResult, Request, Resolver, Usage, declarations, printable
from .vlean import STANDARD_AXIOM_NAMES, STANDARD_AXIOMS, Vlean, VleanUnavailable
from .wire import WireError


def _axioms(args) -> Axioms | None:
    chosen = [bool(args.standard_axioms), bool(args.no_axioms), bool(args.allow_axiom)]
    if sum(chosen) > 1:
        raise Usage("give one of --standard-axioms, --no-axioms and --allow-axiom")
    if args.standard_axioms:
        return Axioms.standard()
    if args.no_axioms:
        return Axioms.none()
    if args.allow_axiom:
        return Axioms.given([a.lower() for a in args.allow_axiom])
    return None


def _vlean(args) -> Vlean:
    return Vlean(args.vlean, timeout=args.timeout, build_timeout=args.build_timeout)


def _resolver(args, vlean: Vlean) -> Resolver:
    url = (args.bee or swarm.bee_url()).rstrip("/")
    opener = lambda counted: open_index(args.index, url=url, refresh=args.refresh, ceiling=_ceiling(args), counted=counted)     # noqa: E731
    return Resolver(vlean, opener, url, _ceiling(args))


def _request(args, axioms: Axioms | None) -> Request:
    if args.export and args.module:
        raise Usage("give --module or --export, not both")
    if args.project and not args.module:
        raise Usage("--project goes with --module")
    return Request(args.selector, axioms, args.module, args.project, args.export, getattr(args, "claim", None))



def rows(text: str, stream) -> str:
    """Text as it goes to a terminal: long lines are broken here and continued with an indent.

    Left to the terminal, a long line wraps wherever the width falls, and quoted text padded out to that width
    would begin a row in the first column, where only this program's own words belong (THREATS T18). Output
    that is not going to a terminal is left as it is, one line a line, for whatever reads it next.
    """
    wide = terminal_columns(stream)
    if wide is None:
        return text
    width = max(len(PAD) + 8, wide - 1)
    return "\n".join(row for line in text.split("\n") for row in broken(line, width))


def terminal_columns(stream) -> int | None:
    """The width of the terminal this stream writes to, or None if it is not one.

    It is asked of the stream itself: standard output may be a file while the errors go to a terminal of
    another width. COLUMNS in the environment can narrow it and cannot widen it, since a width that is
    believed and is too large leaves the wrapping to the terminal again.
    """
    try:
        if not stream.isatty():
            return None
    except (AttributeError, ValueError):
        return None
    try:
        wide = os.get_terminal_size(stream.fileno()).columns
    except (AttributeError, ValueError, OSError):
        wide = 0
    wide = wide if wide > 0 else 80
    try:
        asked = int(os.environ.get("COLUMNS", ""))
    except ValueError:
        asked = 0
    return min(wide, asked) if asked > 0 else wide


# A value a reader copies: an address, a root, a digest or a Swarm reference, as this program writes them.
VALUE = re.compile(r"[`(]?(?:bzz://|address=)?[0-9a-f]{64}[`),.;:]{0,3}")


def columns(ch: str) -> int:
    """The columns a character takes on a terminal, never fewer than it does: a wide or ambiguous one counts as two."""
    return 2 if unicodedata.east_asian_width(ch) in "WFA" else 1


def broken(line: str, width: int) -> list:
    """One line as rows of at most `width` columns: broken at a space where there is one, and indented after the first.

    Width is counted in columns and not in characters. Counted in characters, a run of wide characters
    would fill a row at half its length, and the terminal would do the wrapping after all.
    """
    out, start, indent = [], 0, ""
    while True:
        room, used, end, space = width - len(indent), 0, start, None
        lead = len(line[start:]) - len(line[start:].lstrip(" "))       # a first row can begin with the line's own indent
        stop = line.find(" ", start + lead)
        token = line[start + lead:stop if stop >= 0 else len(line)]
        have = len(indent) + lead
        if have + len(token) > width and VALUE.fullmatch(token):
            # A value of 64 digits is never cut, or it could not be copied. It gets a row of its own, moved left as far
            # as it needs, and runs over the width if it must: what then falls into the first column is hexadecimal
            # digits and at most the punctuation after them, which spell none of this program's words.
            out.append((" " * max(1, min(have, width - len(token))) if have else "") + token)
            start += lead + len(token)
            start += len(line[start:]) - len(line[start:].lstrip(" "))
            if start == len(line):
                return out
            indent = PAD
            continue
        while end < len(line) and used + columns(line[end]) <= room:
            if line[end] == " " and line[start:end].strip():
                space = end                                  # a place to break: a space with words before it in this row
            used += columns(line[end])
            end += 1
        if end == len(line):
            out.append(indent + line[start:])
            return out
        if end == start:
            end += 1                                         # one character that is wider than the room: it goes alone
        cut = end if line[end:end + 1] == " " or space is None else space
        out.append(indent + line[start:cut].rstrip(" "))
        start = cut + len(line[cut:]) - len(line[cut:].lstrip(" "))      # the spaces at a break are dropped
        if start == len(line):
            return out
        indent = PAD


_OUT = object()         # "standard output, whatever it is now": not None, which is what a closed stream is


def say(line="", file=_OUT, whole: bool = False) -> None:
    """A line of text for the terminal, with whatever came from an index, a claim or the verifier made harmless.

    `whole` keeps a line of this program's own unbroken, for a command that is meant to be copied.
    """
    report = file is _OUT
    stream = sys.stdout if report else file
    if stream is None:                      # closed by whoever started us. A note for the error stream never goes to the other
        return
    text = printable(line)
    try:
        print(text if whole else rows(text, stream), file=stream)
    except (OSError, ValueError):
        if report:                          # a note that cannot be written is lost; a report that cannot be written is a fault
            raise


def trace(error) -> None:
    """Where a fault happened, for -v, on the error stream if there is one. Left to itself, a closed one sends it to the other."""
    if sys.stderr is not None:
        with contextlib.suppress(OSError, ValueError):
            traceback.print_exception(error, file=sys.stderr)


def _ceiling(args) -> int:
    return swarm.DEFAULT_CEILING if args.max_bytes is None else args.max_bytes


def _show_commands(args, vlean: Vlean) -> None:
    if args.show_command:
        for line in vlean.commands:
            say(f"+ {line}", file=sys.stderr)


def cmd_check(args) -> int:
    vlean = _vlean(args)
    report = _resolver(args, vlean).check(_request(args, _axioms(args)))
    print(json.dumps(report.as_dict(), indent=1) if args.json else rows(report.text(), sys.stdout))       # text() has made its lines printable
    if args.verbose and report.error is not None:
        trace(report.error)
    _show_commands(args, vlean)
    if args.verbose and report.seconds is not None:
        say(f"{report.seconds:.2f} s", file=sys.stderr)
    return report.exit_code


def cmd_claim(args) -> int:
    vlean = _vlean(args)
    try:
        loc, found = _resolver(args, vlean).claim(_request(args, None))
    except NoResult as e:
        say("no result    " + "\n".join(e.lines))
        return 2
    finally:
        _show_commands(args, vlean)
    out = pathlib.Path(args.output)
    out.write_bytes(found.data)
    if args.json:
        print(json.dumps({"address": loc.address, "provenance": loc.provenance, "statement": loc.statement, "file": str(out),
                          "ref": found.ref, "bytes": len(found.data), "sha256": swarm.sha256(found.data), "how": found.how,
                          "verified": False}, indent=1))
    else:
        say(f"claim        {loc.address}   written to {out}")
        say(f"statement    {loc.statement}")
        say(f"claim        {found.describe()}")
        say(f"not verified. To check it: vlean verify {out} --address {loc.address} {Axioms.standard().flags()}", whole=True)
    return 0


def cmd_pull(args) -> int:
    """Fetch a publication into the local cache, so that claims for its declarations can be opened on this machine."""
    index = open_index(args.index, url=args.bee, refresh=args.refresh)
    if args.source is not None and not args.source.strip():
        raise Usage("--from needs a file or an address")
    ceiling = pull.DEFAULT_CEILING if args.max_bytes is None else args.max_bytes
    pull.pull(index, args.root.lower(), source_given=args.source, ceiling=ceiling, say=say)
    return 0


def cmd_index(args) -> int:
    index = open_index(args.index, url=args.bee, refresh=args.refresh, ceiling=_ceiling(args))
    if args.what == "root":
        say(index.root)
        return 0
    if args.what == "prove":
        if not args.key:
            raise Usage("index prove needs a key, such as meta/schema")
        print(json.dumps(index.records.prove(args.key, addressing="swarm"), indent=1))
        return 0
    pubs = index.publications()
    if args.what == "names":
        hits, notes = index.named()
        for address, name, _, _ in hits:
            say(f"{address} {name}")
        for note in notes:
            say(f"quoderat: {note}", file=sys.stderr)
        return 0
    shown = {"index": index.where, "root": index.root, "keys": {}, "publications": {}}
    for root, pub in pubs:
        keys = pub.get("keys")
        if swarm.is_hex64(keys) and keys not in shown["keys"]:
            shown["keys"][keys] = index.keys_record(keys)
        shown["publications"][root] = pub
    if args.json:
        print(json.dumps(shown, indent=1))
        return 0
    say(f"index        {index.where}")
    say(f"root         {index.root}")
    for keys, rec in shown["keys"].items():
        rec = rec or {}
        probe = rec.get("probe") or {}
        say(f"keys         {keys}   commits {', '.join(c[:8] for c in rec.get('commits') or []) or 'none recorded'}"
              + (f"   probe {probe.get('address')}" if probe else "   no probe"))
    for root, pub in pubs:
        start = "from the empty tree" if pub.get("base") is None else f"on the base {pub.get('base')}"
        tables = pub.get("tables") or {}
        origin = ", ".join(f"{k} {v}" for k, v in (pub.get("origin") or {}).items())
        say(f"publication  {root}   {start}   {declarations(pub)}" + (f"   built from {origin}" if origin else ""))
        for source in pub.get("sources") or []:
            say(f"             source {source.get('url') or 'bzz://' + source['ref']}   {source['encoding']}   "
                  f"{source['bytes']:,} bytes   sha256 {source['sha256']}")
        say(f"             claims stored: {(tables.get('claims') or {}).get('rows', 0)}, "
              f"with a name: {(tables.get('claim_names') or {}).get('rows', 0)}")
        if pull.cached_path(root).is_file():
            say(f"             in your cache: {pull.cached_path(root)}")
    return 0


def cmd_axioms(args) -> int:
    """Derive the standard axioms' addresses from the user's own project or export, with `vlean hash`."""
    vlean = _vlean(args)
    out, status = {}, 0
    for name in STANDARD_AXIOM_NAMES:
        run = vlean.hash(name, args.module, args.project, args.export)
        address = run.json.get("address")
        if run.exit != 0 or not swarm.is_hex64(address):
            say(f"quoderat: vlean hash gave no address for {name} (exit {run.exit}): {run.reason}", file=sys.stderr)
            status = 2
            continue
        out[name] = address
        if not args.json:
            same = "as this tool's table has it" if STANDARD_AXIOMS.get(address) == name else "NOT what this tool's table has"
            say(f"{address} {name}   ({same})")
    if args.json:
        print(json.dumps(out, indent=1))
    _show_commands(args, vlean)
    return status


def _writer(args):
    if not args.index:
        raise Usage("name the directory the index is built in with --index DIR")
    return open_index(args.index, writable=True, ceiling=_ceiling(args))


def cmd_mirror_pub(args) -> int:
    vlean = _vlean(args)
    writer = _writer(args)
    verifier = mirror.name_verifier(vlean, args.keys_file, args.commit)
    origin = dict(pair.split("=", 1) for pair in args.origin)
    root, record = mirror.add_publication(writer, verifier, args.file, url=args.url, packed=args.packed, origin=origin,
                                          lean=origin.get("lean"))
    head = writer.commit(f"publication {root[:12]}")
    say(f"publication  {root}   {record['decls']:,} declarations   keys {verifier.keys}")
    say(f"head         {head}")
    return 0


def cmd_mirror_claims(args) -> int:
    vlean = _vlean(args)
    writer = _writer(args)
    axioms = _axioms(args)
    if axioms is None:
        raise Usage("say which axioms the claims may rest on: --standard-axioms, --no-axioms or --allow-axiom H")
    names = list(args.name)
    if args.names_from:
        names += [ln.strip() for ln in pathlib.Path(args.names_from).read_text().splitlines() if ln.strip() and not ln.startswith("#")]
    if not names:
        raise Usage("name the declarations, or give --names-from FILE")
    verifier = mirror.name_verifier(vlean, args.keys_file, args.commit, keys_only=True)
    made = mirror.add_claims(writer, vlean, verifier, args.publication, names, axioms, args.base)
    head = writer.commit(f"{len(made.stored)} claims of {made.root[:12]}")
    chunks = set()
    for _, _, rec in made.stored:
        chunks |= swarm.split(writer.blobs.read(rec["ref"], cap=rec["bytes"]))[1]
    say(f"asked for {len(dict.fromkeys(names))}; stored {len(made.stored)} claims, {sum(r['bytes'] for *_, r in made.stored):,} bytes, "
          f"{len(chunks):,} distinct chunks")
    for name in made.missing:
        say(f"not in the publication: {name}")
    for name in made.ambiguous:
        say(f"more than one declaration of that name in the publication: {name}")
    for name, address, why in made.refused:
        say(f"not accepted by the verifier, so not stored: {name} {address}: {why}")
    say(f"head         {head}")
    _show_commands(args, vlean)
    return 0


def cmd_mirror_claim(args) -> int:
    vlean = _vlean(args)
    writer = _writer(args)
    axioms = _axioms(args)
    if axioms is None:
        raise Usage("say which axioms the claim may rest on: --standard-axioms, --no-axioms or --allow-axiom H")
    verifier = mirror.name_verifier(vlean, args.keys_file, args.commit)
    address, root, rec = mirror.add_claim_file(writer, vlean, verifier, args.file, axioms, args.name, args.probe)
    head = writer.commit(f"claim for {address[:12]}")
    say(f"claim        {address}   bzz://{rec['ref']}   {rec['bytes']:,} bytes   {rec['chunks']} chunks   sha256 {rec['sha256']}"
          + ("   (the probe for these keys)" if args.probe else ""))
    say(f"head         {head}")
    return 0


def cmd_mirror_push(args) -> int:
    index = open_index(args.index, ceiling=_ceiling(args))
    plan = mirror.plan_push(index)
    from swarmfs.stamps import depth_for_addresses
    claims = [n for what, n in plan.objects.values() if what == "claim"]
    say(f"index        {index.where}")
    say(f"head         {plan.root}   {len(plan.head)} blobs, {sum(n for _, n in plan.head):,} bytes, {plan.head_stamps} stamps as recordstore sends them")
    say(f"objects      {len(plan.objects)} files ({len(claims)} claim{'' if len(claims) == 1 else 's'}), {plan.bytes:,} bytes, {len(plan.chunks):,} distinct chunks")
    say(f"stamps       about {plan.stamps:,}: the chunks, the head, and one for the feed's update")
    say(f"depth        the chunks alone fit a batch of depth {max(17, depth_for_addresses({bytes.fromhex(a) for a in plan.chunks}))}, by their addresses")
    url = (args.bee or swarm.bee_url()).rstrip("/")
    given = (args.batch or os.environ.get("QUODERAT_BATCH") or "auto").strip().lower()
    named = given if given == "auto" else given.removeprefix("0x")
    if given != "auto" and not swarm.is_hex64(named):      # said without showing it: a batch's id is not printed
        raise Usage("--batch or QUODERAT_BATCH does not name a postage batch: an id is 64 hexadecimal digits")
    if args.batch_check or args.upload:
        import swarmfs
        client = swarmfs.SyncSwarmClient(url)
        usable = [s for s in client.stamps_list() if s.get("usable")]
        if len(usable) != 1 and named == "auto":
            raise Usage(f"the node at {url} has {len(usable)} usable batches: name one with --batch or QUODERAT_BATCH")
        batch = usable[0]["batchID"] if named == "auto" else named
        try:
            buckets = client.stamp_buckets(batch)
        except Exception as e:              # the message would carry the batch's id, which is not printed
            raise mirror.MirrorProblem(f"the node at {url} gave no buckets for the batch that was named: "
                                       + mirror.hidden(f"{type(e).__name__}: {e}", {batch: "<the batch>"})) from None
        fullest, slots = mirror.bucket_fit(plan.chunks, buckets)
        fits = fullest <= slots
        say(f"batch        on the node at {url}: its fullest bucket would hold {fullest} of {slots} after the chunks whose addresses are known"
              + ("" if fits else ": THEY DO NOT FIT"))
        if not fits:
            return 2
    if not args.upload:
        say("nothing uploaded. --upload sends it, which spends postage: ask the batch's owner first.")
        return 0
    signer = os.environ.get("QUODERAT_SIGNER")
    if not signer:
        raise Usage("set QUODERAT_SIGNER to the private key of the index feed")
    owner = mirror.push(index, plan, url, signer, args.topic, named, say=say)
    say(f"readers follow it with QUODERAT_INDEX={owner}:{args.topic}")
    return 0


class Parser(argparse.ArgumentParser):
    """argparse, except that a help text or a version that cannot be written is not passed over in silence."""

    def _print_message(self, message, file=None):
        file = file or sys.stderr
        if message and file is not None:
            file.write(message)


def build() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--index", help="the index: OWNER:TOPIC of a feed, or a directory (default: $QUODERAT_INDEX)")
    common.add_argument("--bee", help="Bee API or gateway to read from (default: $QUODERAT_BEE_URL, then $BEE_API_URL, then localhost:1633)")
    common.add_argument("--vlean", help="the vlean binary (default: $QUODERAT_VLEAN, then vlean on PATH)")
    common.add_argument("--json", action="store_true")
    common.add_argument("--show-command", action="store_true", help="print every vlean command that was run")
    common.add_argument("--timeout", type=float, default=120.0, help="seconds allowed for one run of the verifier")
    common.add_argument("--build-timeout", type=float, default=1800.0, help="seconds allowed for a run that builds a Lean project")
    common.add_argument("--max-bytes", type=int, default=None,
                        help="the largest object fetched (default: 16 MiB for a claim or a table, 2 GiB for a publication)")
    common.add_argument("--refresh", action="store_true", help="ask the index feed for its newest root first")
    common.add_argument("-v", "--verbose", action="store_true")

    axioms = argparse.ArgumentParser(add_help=False)
    axioms.add_argument("--standard-axioms", action="store_true", help="allow propext, Classical.choice and Quot.sound")
    axioms.add_argument("--no-axioms", action="store_true")
    axioms.add_argument("--allow-axiom", action="append", default=[], metavar="H", help="allow the axiom with this address")

    statement = argparse.ArgumentParser(add_help=False)
    statement.add_argument("selector", help="a display name, or address=H")
    statement.add_argument("--module", help="the module of your project that states the theorem; building it runs its code")
    statement.add_argument("--project", help="your Lean project (default: the current directory)")
    statement.add_argument("--export", help="a Lean export that holds your statement, in place of a project")
    statement.add_argument("--claim", help="a claim to use in place of the index: a file, or a Swarm reference")

    ap = Parser(prog="quoderat", description="VLean claims by address, on Ethereum Swarm. It verifies nothing itself: "
                                 "an acceptance is the vlean binary's, on this machine, in this run.")
    ap.add_argument("--version", action="version", version=f"quoderat {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", parents=[common, axioms, statement], help="resolve a claim, hand it to vlean, report what it said")
    p.set_defaults(func=cmd_check)
    p = sub.add_parser("claim", parents=[common, statement], help="write the claim for a declaration to a file, without verifying it")
    p.add_argument("-o", "--output", required=True)
    p.set_defaults(func=cmd_claim)
    p = sub.add_parser("pull", parents=[common], help="fetch a publication into the local cache, checked against its record")
    p.add_argument("root", help="the publication's after root, as `quoderat index show` lists it")
    p.add_argument("--from", dest="source", metavar="FILE_OR_URL", help="your own copy of the file, in place of the address the index names")
    p.set_defaults(func=cmd_pull)
    p = sub.add_parser("index", parents=[common], help="look at the index")
    p.add_argument("what", choices=["show", "names", "root", "prove"])
    p.add_argument("key", nargs="?")
    p.set_defaults(func=cmd_index)
    p = sub.add_parser("axioms", parents=[common], help="derive the standard axioms' addresses with vlean hash")
    p.add_argument("--module")
    p.add_argument("--project")
    p.add_argument("--export")
    p.set_defaults(func=cmd_axioms)

    m = sub.add_parser("mirror", help="the writer's side: build an index in a directory, then push it").add_subparsers(dest="mirror", required=True)
    named = argparse.ArgumentParser(add_help=False)
    named.add_argument("--keys-file", help="verifying_keys.bin of the verifier, if it does not sit in its checkout")
    named.add_argument("--commit", help="a VLean commit that carries those keys")
    p = m.add_parser("pub", parents=[common, named], help="record a publication from a local copy; the file itself is listed, not stored")
    p.add_argument("file")
    p.add_argument("--url", help="where the publication can be had")
    p.add_argument("--packed", help="the file as that address serves it, if it is packed")
    p.add_argument("--origin", action="append", default=[], metavar="K=V", help="what it was built from, as its publisher says: lean=4.36.0")
    p.set_defaults(func=cmd_mirror_pub)
    p = m.add_parser("claims", parents=[common, axioms, named], help="make, check and record a padded claim for each named declaration")
    p.add_argument("publication")
    p.add_argument("name", nargs="*")
    p.add_argument("--names-from", help="a file with one display name on each line")
    p.add_argument("--base", action="append", default=[], help="a base the publication rests on")
    p.set_defaults(func=cmd_mirror_claims)
    p = m.add_parser("claim", parents=[common, axioms, named], help="record a claim that exists as a file, byte for byte")
    p.add_argument("file")
    p.add_argument("--name", help="its display name, a lookup hint")
    p.add_argument("--probe", action="store_true", help="also make it the probe claim for these verifier keys")
    p.set_defaults(func=cmd_mirror_claim)
    p = m.add_parser("push", parents=[common], help="count what an index would put on Swarm; with --upload, put it there")
    p.add_argument("--topic", default=TOPIC)
    p.add_argument("--batch", help="the postage batch (default: $QUODERAT_BATCH, then the node's one usable batch)")
    p.add_argument("--batch-check", action="store_true", help="read the batch's buckets from the node and say whether the chunks fit")
    p.add_argument("--upload", action="store_true", help="upload. This spends postage")
    p.set_defaults(func=cmd_mirror_push)
    return ap


class Stopped(BaseException):
    """A signal asked the command to end. Like an interrupt from the keyboard, it is nobody's fault to report."""

    def __init__(self, signum: int):
        super().__init__(signum)
        self.signum = signum


@contextlib.contextmanager
def stoppable():
    """While a command runs, a signal that asks it to end is raised inside it.

    The verifier runs in a session of its own, so that a timeout can end the build it starts (vlean.py). A
    signal sent to this program, or a terminal that closes, therefore no longer reaches that build: the run
    in progress has to end it, and it does when the signal arrives here as an exception.
    """
    told = []

    def stop(signum, frame):
        if told:                    # told once is enough: being told again must not interrupt the ending itself, or the
            return                  # build that was asked to stop would be left running
        told.append(signum)
        raise Stopped(signum)

    old = {}
    for name in ("SIGINT", "SIGTERM", "SIGHUP", "SIGQUIT"):
        if hasattr(signal, name):
            try:
                # A signal that whoever started us had ignored stays ignored: nohup does that with a hang-up, and a
                # shell with the interrupt for a command it puts in the background.
                if signal.getsignal(getattr(signal, name)) is not signal.SIG_IGN:
                    old[getattr(signal, name)] = signal.signal(getattr(signal, name), stop)
            except (ValueError, OSError):       # not the main thread: whoever called us looks after signals
                pass
    try:
        yield
    finally:
        for signum, handler in old.items():
            signal.signal(signum, handler)


def main(argv=None) -> int:
    """Run a command, and end with its status once what it printed has left this program."""
    leaving = False
    try:
        code = _run(argv)
    except SystemExit as e:                 # argparse, for --help, --version and a command line it cannot read
        leaving, code = True, e.code if isinstance(e.code, int) else 0 if e.code is None else 2
    except Exception:                       # a fault while a fault was being reported: still no verdict, so still not 1
        code = 2
    code = delivered(code)
    if leaving:
        raise SystemExit(code)
    return code


def delivered(code: int) -> int:
    """The status once the output has left: a report that could not be written is no report."""
    for stream in (sys.stdout, sys.stderr):
        if stream is None:                  # closed by whoever started us: their choice, as /dev/null would be
            continue
        try:
            stream.flush()
        except (OSError, ValueError) as e:
            # The interpreter would try again as it ends and give status 120, which is none of ours. A report that
            # could not be written is no report, so a 0 or a 1 becomes 2; a note lost on the way to stderr changes nothing.
            if stream is sys.stdout and code in (0, 1):
                code = 2
                if not isinstance(e, BrokenPipeError):      # `quoderat … | head`: whoever was reading has gone, and needs no telling
                    say("quoderat: the report could not be written, so there is no result", file=sys.stderr)
            try:
                os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())
                stream.flush()
            except (OSError, ValueError, AttributeError):
                pass
    return code


def _reader_gone() -> bool:
    """After a broken pipe: was it the reader of our own output that left, as after `| head`? A terminal does not do that."""
    try:
        return not sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def _run(argv=None) -> int:
    args = build().parse_args(argv)
    try:
        with stoppable():
            return args.func(args)
    except (KeyboardInterrupt, Stopped) as e:
        say("quoderat: stopped before it had an answer", file=sys.stderr)
        return 128 + getattr(e, "signum", signal.SIGINT)
    except Usage as e:
        say(f"quoderat: {e}", file=sys.stderr)
        return 2
    except (IndexProblem, VleanUnavailable, WireError, mirror.MirrorProblem, pull.PullProblem, swarm.FetchError) as e:
        say(f"quoderat: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        if isinstance(e, BrokenPipeError) and _reader_gone():
            return 2                        # the output was being read by something that stopped reading: no fault to describe
        # A fault in this program, or input in a shape nobody foresaw. Python would end with status 1, which here
        # means the verifier rejected a claim (PROTOCOL §8): so it is caught, said plainly, and ends with 2.
        say(f"quoderat: failed and has no answer ({type(e).__name__}: {e})", file=sys.stderr)
        say("          this is a fault in quoderat or in what it was given, and not a verdict on anything; -v shows where", file=sys.stderr)
        if getattr(args, "verbose", False):
            trace(e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
