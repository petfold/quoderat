# The read protocol

Version 1, 2026-12-31. What a reader fetches, what it checks before use, what it runs, and what it may then say. It is written so that a reader can be built in any language with an HTTP client, a JSON parser, SHA-256 and keccak-256, and without our code (D17). The Python package in `src/quoderat` is one implementation of it. The writer's side is in [DESIGN.md](DESIGN.md) §7.

The protocol moves bytes and finds them. It verifies nothing. The one check that counts is the `vlean` binary, run by the reader on the reader's machine (§7, §8).

## 1. What a reader has

- **A Bee node or a gateway**, as a base URL `B`. Reading needs no postage and no key.
- **The name of an index**: the 20-byte address of the feed's owner and a topic string. The default topic is `quoderat/index`.
- **A `vlean` binary** the reader built or trusts, and, to check a statement, a Lean project or export that states it.
- **The axioms the reader allows.** They are the reader's choice and are never taken from an index.

Everything below `B` is untrusted: the index, the tables, the claims, the publications and the node itself. A wrong record costs a wasted fetch. It cannot produce an acceptance, because every claim goes to the verifier.

## 2. The root of the index

An index is a Swarm sequence feed whose updates each carry one 32-byte reference, the root of the head (§3).

- The feed's topic is `keccak256` of the UTF-8 bytes of the topic string.
- Update `n` (0, 1, 2, …) is a single-owner chunk. Its identifier is `keccak256(topic ‖ n)`, with `n` as 8 bytes, big-endian. Its address is `keccak256(identifier ‖ owner)`.
- The chunk is read with `GET B/chunks/<address>`. After the identifier (32 bytes), the signature (65) and the span (8), its payload is a timestamp (8 bytes, big-endian) and the root reference (32 bytes).
- **Check the signature**: it is an Ethereum personal-message signature over `keccak256(identifier ‖ address of the wrapped chunk)`, and it must recover to the owner. A node can then withhold an update, and cannot forge one.
- The newest update is the one with the highest `n` that exists. `GET B/feeds/<owner>/<topic>` answers with its index, in hexadecimal, in the header `Swarm-Feed-Index`, and the reader then fetches that chunk itself: the body of that answer is the content the feed points at, not the reference.

Resolving a feed is slow, 3 to 6 s when measured (S4), and a node may answer with an older update. So a reader **keeps the last root it resolved** and uses it for a day. It asks the feed again when a lookup misses cleanly, once per run, and when told to. A node that serves an old root can hide new claims. It cannot make a false one pass.

## 3. The head

The head is a small trie of JSON blobs, written by [recordstore](https://github.com/petfold/recordstore). Each blob is fetched with `GET B/bytes/<reference>`. What follows describes the blobs as recordstore 0.26 writes them (node format 1, value format 1). recordstore's own documentation is the authority if they differ.

A **node** is a JSON object:

| Field | Meaning |
|---|---|
| `p` | the bytes of the key this node covers after its parent's branch, in hex |
| `c` | the children: a map from the next byte of the key, as two hex digits, to the reference of the child node |
| `v` | the reference of the value stored at this key, or `null` |
| `tn` | the node format, `1` |

To read the record at a key, start at the root with the whole key as UTF-8 bytes. At each node, the remaining bytes must begin with `p`: drop them. If nothing remains, the record is behind `v`. Otherwise take the child named by the next byte, drop that byte, and go on. A missing child, a `p` that does not match, or a `v` of `null` at the end mean that the key is absent. To list the keys under a prefix, walk every child below the node where the prefix ends.

A **value** is a JSON object `{"rsv": 1, "val": RECORD}`.

The head holds a handful of records, so a read is about five small fetches. Three kinds of key exist in schema 1:

| Key | Record |
|---|---|
| `meta/schema` | `{"schema": 1}`. A reader that finds another number stops: it does not know this index |
| `vlean/keys/<keys>` | `commits`: VLean commits that carry these verifier keys. `lean`: the Lean versions they serve. `advisories`: a list, empty so far. `probe`: one stored claim known to verify under these keys, as `address`, `ref`, `bytes`, `sha256` (§8) |
| `vlean/h6/pub/<after root>` | one publication (below) |

`<keys>` is the SHA-256 of the verifier's keys file, `crates/vlean-join/src/verifying_keys.bin` in a VLean checkout, as 64 hex digits. `h6` is VLean's hash version 6: an address means something else under another hash version, so another version gets keys of its own.

A **publication record** has:

| Field | Meaning |
|---|---|
| `before` | the publication's before root. Only publications from the empty tree are used (§6) |
| `base` | the after root of the base it rests on, or `null` |
| `keys` | the verifier keys its proof was made under |
| `wire`, `hash` | VLean's wire version and hash version, `1` and `6` |
| `decls` | how many declarations it has |
| `plain` | `bytes` and `sha256` of the publication file, unpacked |
| `sources` | where the file can be had: a list of `url`, `bytes`, `sha256` and `encoding` (`identity`, `gzip` or `tar+gzip`, the last with `member`, the file's name inside the archive). The length and SHA-256 are of the file as that place serves it |
| `origin` | what its publisher says it was built from, such as `lean` and `mathlib`. A hint for rebuilding addresses. It proves nothing |
| `tables` | the tables of §4: for each, `ref`, `bytes`, `chunks`, `sha256` and `rows` |
| `added` | the date the record was written |

A reader ignores fields it does not know.

**A field that is not of its type is absent.** A record can hold anything. A reader takes a root, a set of keys and an address only as 64 lowercase hexadecimal digits, a count only as a whole number that is not negative, and text only as text. Anything else is treated as if the field were not there. A source needs its length, its SHA-256, an `encoding` that is one plain word, and a `url` in printable ASCII without spaces; a source with an `encoding` the reader does not know is listed and not fetched. A table whose record is not of the shape above is a table that could not be read (§10). It is not a table that is absent. Text from a record is shown with its white space closed up and cut to a fixed length, 200 characters for a value of `origin` (§9).

**A reader takes only so much of one record.** Ours takes the tables this document names, whatever else the record holds, and up to sixteen tables in all; eight sources; sixteen entries of `origin`; sixteen commits, each in lowercase hexadecimal digits, and as many advisories; the address of a source up to 2,048 characters. A writer stays within these, and ours refuses to write what its own reader would drop.

## 4. The tables

A publication's tables are bare files on Swarm, each named in the publication record with its reference, length and SHA-256. A reader fetches a table whole and checks it as in §5 before reading it.

**`claims`** lists the stored claims of the publication. It is a sequence of 76-byte rows, sorted as bytes:

| Bytes | Content |
|---|---|
| 0–7 | the first 8 bytes of the declaration's address |
| 8–39 | the Swarm reference of the claim file |
| 40–71 | the SHA-256 of the claim file |
| 72–75 | its length in bytes, big-endian |

To find the claims for an address, take every row whose first 8 bytes match, in every publication. The 8 bytes are a lookup key and prove nothing: the reader confirms the address from the claim itself (§6). More than one row may match.

**`claim_names`** lists display names, as UTF-8 text: one line for each stored claim that has a name, `<address> <name>` and a line feed, sorted by name. The name runs to the end of the line. One name can appear with several addresses. **A name is a lookup hint.** Nothing ties a name here to a statement, and an address that came from this table must be reported as such (§9).

A file whose length is not a multiple of 76, or a line that is not an address and a name, means that the table cannot be read. That is a failed read and not a miss (§10).

Later versions add tables that reach every declaration of a publication without a stored claim (DESIGN §5, §8). They are not part of version 1.

## 5. Fetching a file

Every file is hostile input until it has been checked.

1. The record must give a reference of 64 hex digits, a non-negative length and a SHA-256 of 64 hex digits. Otherwise do not fetch.
2. Refuse a length above the reader's ceiling. Ours is 16 MiB for claims and tables. A padded claim is about 0.6 MB.
3. `GET B/bytes/<reference>`, and stop reading at the recorded length plus one byte.
4. Use the bytes only if their length and their SHA-256 are those of the record.

A cache may hold files by their SHA-256. A cached file is checked in the same way on every use: being in the cache proves nothing.

For a range of a file, send `Range` and also `Swarm-Lookahead-Buffer-Size: 0`. Without the second header Bee fetches 256 KiB for any range and waits for it (S4).

A Swarm reference is not evidence either. Files are stored as bare blobs at redundancy level 0, so a reader that wants to can recompute the reference from the bytes. Version 1 does not ask it to: the SHA-256 and the verifier are the checks.

## 6. Before the verifier

A claim file is lines of JSON, each with a kind in `k`: a `header`, one or more `set` and `opening` lines, and a `proof` line last ([VLEAN.md](VLEAN.md) §4). Before a claim goes to the verifier the reader looks at three things, to route it and to say something useful if it is the wrong file:

- the header's `kind` is `claim`;
- the header's `before` is the root of the empty tree, `4eb417df5e6350e323b8fc7a1cdbe1f76c4be3d866b5e0a153ca947f2382ad07` under hash version 6. Any other before root makes the claim conditional, and a conditional claim is never used (D14);
- one of the openings has the address that was asked for.

A claim that fails any of these is not used, and the report says why. None of this is verification. A claim that passes all three may still be worthless, and only the verifier can say.

The reader also compares the `keys` of the claim's publication record with the keys of its own `vlean` build, if it knows them. If both are known and differ, it does not run the verifier: the answer would be a rejection that says nothing about the claim (§8).

## 7. The address, and the run

An address reaches the reader in one of three ways, and the report says which.

| Provenance | How |
|---|---|
| `computed` | from the reader's own statement: `vlean hash NAME --module MOD --project DIR --json`, or `--export FILE`. Only `address` and `kind` are taken from the answer. For a theorem stated with `sorry`, the `axioms` and `core` it prints belong to the placeholder |
| `given` | the reader typed it |
| `index` | the `claim_names` table, or the leaves of a publication, gave it for a name |

Then:

- **Address alone** (`given` or `index`): `vlean verify CLAIM --address H --json` with `--allow-axiom A` for each axiom address the reader allows, or `--no-axioms`.
- **With a statement** (`computed`): first `vlean comparator --claim CLAIM --config FILE --json`, run in the reader's project, or with `--challenge-from-export FILE`. The configuration is `{"challenge_module": MOD, "solution_module": "Solution", "theorem_names": [NAME], "permitted_axioms": [names]}`. Then `vlean verify` as above, for the details of the report. It is run after a `rejected` from the comparator as well, because §8 needs its answer then. Both must accept. The comparator compares theorems only, so for another kind of declaration the reader stops after `vlean hash` and says so.

Rules for the run:

- Run `vlean hash` before the comparator. The comparator answers `rejected` for a project that does not build, and for a claim that opens another address. Neither is a rejection of anything, so the reader makes sure of both first: the build by `vlean hash`, the address by §6.
- The comparator answers `rejected` for more than a bad claim. At `47a8e7a` it gives that answer, with exit code 1, for every error but a failure to start: a permitted axiom that the export does not hold is one (`permitted axiom "propext": unknown accepted axiom`), and there the claim was never read. So its `rejected` alone is not reported as a rejection (§8).
- Never pass `--allow-any-axioms` for a check. Never pass `--initial`.
- Every run has a timeout. Building a Lean project runs that project's code (THREATS T16).

## 8. What the reader may say

There are three results.

**`accepted`** only if all of this holds for the `vlean verify` run: exit code 0; `result` is `accepted`; `conditional` is `false`; `initial.basis` is `empty`; `assumed_axioms_missing_self` is an empty list; `before` and `after` are roots; every entry of `proven` has an address; `proven` lists the address asked for; each entry that lists it has `premise` `false` and `axioms` that are a list of addresses, all among those the reader allowed. The verifier lists an address once. A reader does not rely on that: if the address is listed twice, both entries must pass. With a statement, the comparator must also have exited 0 with `result` `accepted`. If the verifier exits 0 and any of the rest fails, the result is `no result`, the report says which condition failed on its first line, and the word `accepted` does not appear.

**`rejected`** only if `vlean verify` exited 1 with `result` `rejected`, and the same binary then **accepts the probe claim** recorded for the claim's keys: `vlean verify PROBE --address A --allow-any-axioms --json`. A binary built with other keys rejects every claim made under these keys, with the same exit code as for a damaged claim. The probe is what tells the two apart. If the probe is rejected too, the result is `no result: verifier keys do not match`. If there is no probe, or it cannot be fetched, the result is `no result` as well. The probe run is the one place where any axioms are allowed, and it is never reported as an acceptance of anything.

With a statement, a rejection needs both runs to say so: the comparator's `rejected` and `vlean verify`'s. `vlean verify` looks at the claim file alone, so its rejection is about the claim. If the comparator rejects and `vlean verify` does not, the comparator's objection is to the statement, the project or the permitted axioms, or to how the claim matches them: the result is `no result`, and the report gives what the comparator said. If the comparator accepts and `vlean verify` rejects, the two disagree, and that is `no result` as well.

A rejection is the verifier's answer about one claim file. It is never a statement about the theorem.

**`no result`** is everything else, with the cause: no claim found, a fetch that failed, a file that did not match its record, a claim that is conditional or opens another address, keys that do not match, a verifier that is missing or did not finish, an answer that is neither of the two above. An inductive type, a constructor or a recursor is confirmed only against the reader's export; asked by address alone the verifier exits 1 with a reason that names `--export`, and that is a `no result` too.

Exit codes of our command: 0, 1 and 2, in that order. A command that a signal stops has no answer, and ends as a shell counts it: 128 plus the signal's number.

**A reader that fails ends with 2.** A fault of the reader's own, or input in a shape it did not foresee, is `no result`. Many runtimes end with status 1 for an error nobody caught, and 1 is the verifier's rejection: so a reader catches what it did not foresee, says that it failed and that this is no verdict, and ends with 2. A script that needs the verdict reads `result` in the JSON form: a fault prints `no result` there, or nothing. A report that could not be written, to a full disk or a closed pipe, is no report: the reader ends with 2 then as well. Notes that could not be written change nothing.

## 9. The report

A report of an acceptance states, in full and not shortened:

- the address, and the name only if the name is the reader's own name for their own statement (provenance `computed`);
- the provenance: which statement it was compared with, or that the address was given, or that an index or a publication gave it for a name and that it was not checked against a statement;
- the axioms the claim rests on, by address, as the verifier listed them, and which axioms the reader allowed;
- the after root, and that the claim starts from the empty tree;
- the verifier: its commit and the SHA-256 of its keys file, or that they are not known on this machine. Keys that only the index names are given as the index's word, apart from the verifier's own (`keys` and `keys_recorded` in the JSON form);
- the claim: its reference, length and SHA-256, and where it came from;
- how much was fetched.

It never says "true" or "proved". What the statement means is the reader's to establish.

**Text that is not the reader's own.** A report quotes text that an index, a claim or the verifier supplied: names, a publication's origin, the address of a source, the verifier's message. A reader that prints for a person shows every character of such text that is not printable as an escape: control characters, the escape character, characters that change the direction of text, and line separators. A line break inside it continues the line, indented. So only the reader's own words start a line in the first column, and nothing quoted can move the cursor, hide a line or write one that looks like the report's. A terminal wraps a long line at its width, and whatever text falls there starts a row: so a reader that prints to a terminal breaks long lines itself and indents what follows. It asks the width of the terminal the text goes to, which need not be the one standard output has. It does not cut a value of 64 hexadecimal digits, which could not be copied in two pieces: such a value gets a row of its own, moved left as far as it needs, and runs over the width if it must, since a row that begins with hexadecimal digits, or with the comma after them, reads as none of the reader's words. A reader that prints for a program encodes such text as JSON strings.

## 10. A miss

An address belongs to a build. The same Lean source has another address under another Lean version, toolchain or library revision. So when no claim is found the result is `no result`, never "not proved", and the report says that a miss is not a verdict.

If the address was computed from a statement and the same name is listed at another address, the report gives that address and the `origin` of its publication beside what the reader's project pins.

A miss and a failed read are different things. If a table could not be fetched or did not match its record, the reader says that part of the index could not be read, and does not say that the claim is not there.

## 11. A publication, when no claim is stored

The index stores claims for some declarations and lists whole publications by where they can be had. A reader who wants a claim for another declaration fetches the publication and opens the claim itself.

1. Take a source from the publication record. On the index's word, fetch only `https` addresses, and follow a server that sends the reader elsewhere only to another `https` address.
2. Stop at the recorded length plus one byte. Keep the file only if its length and SHA-256 match the source's.
3. Unpack as a stream, to no more than the length `plain` gives. From an archive, read the one member by its file name. Extract nothing to a path the archive names.
4. Keep the result only if its length and SHA-256 are those of `plain`, and its header is a publication header whose `after` is the root asked for.
5. To make a claim: `vlean open PUBLICATION address=H -o CLAIM --json`, with `--base FILE` for the base if the reader has it. Check the file's SHA-256 against the record again before each use.

The claim that comes out is treated like a stored one: §6, §7 and §8 apply, with the publication record's `keys`. Display names in a publication are its publisher's word, as in §4.

## 12. Versions

| What | Now | If it changes |
|---|---|---|
| Schema of the head | `1`, in `meta/schema` | a reader that does not know the number stops |
| VLean hash version | `6`, in the keys `vlean/h6/…` | new keys beside the old; addresses are not comparable across versions |
| VLean wire version | `1`, in each file's header and in `wire` | a reader hands the file to a verifier that reads that version |
| Verifier keys | named in every publication record | claims verify only under their own keys; the probe tests a binary |
| recordstore's node and value formats | `tn` 1, `rsv` 1 | as recordstore documents |

VLean's formats, keys and addresses are all expected to change (VLEAN.md §10). The protocol treats VLean's bytes as opaque for that reason: it reads a header and the addresses of the openings, and nothing deeper.
