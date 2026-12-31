# quoderat: design

Status: design draft, 2026-12-31. Nothing implemented, nothing measured. Open choices are in [DECISIONS.md](DECISIONS.md), and the experiments that close them in [SPIKES.md](SPIKES.md). The VLean facts used here are in [VLEAN.md](VLEAN.md).

## 1. Purpose and non-goals

VLean proves a whole Lean library once and lets anyone check one theorem from a short claim. Two things are missing around it:

- a place where publications live and can be found by root;
- a way to get the claim for one theorem without first downloading the library's publication.

quoderat supplies both, on content-addressed storage. It has three parts: files on Swarm, an index, and a resolver that fetches a claim and hands it to the `vlean` verifier.

Non-goals:

- **Proving.** quoderat never runs a prover.
- **Verifying.** The `vlean` binary verifies. quoderat calls it and reports what it said.
- **Deciding truth or meaning.** See §2.
- **Consensus.** Acceptance is a deterministic check anyone can repeat. Nothing here needs agreement between parties.
- **Changing VLean.** v0 needs no upstream change.
- **Other checkers.** That is Phase 3 (§9).

## 2. The trust statement

Someone who uses quoderat to conclude that a theorem holds relies on exactly these:

1. **The VLean verifier** they built, from a commit they chose, and its cryptographic assumptions (VLEAN §8).
2. **The address.** Either they computed it from their own statement, or they chose to accept an address someone gave them.
3. **The axioms** they allowed.
4. **Lean's elaborator and `lean4export`**, which turn their statement into kernel terms, and their own reading of the definitions the statement mentions.

They do not rely on anything else:

| Part | Trusted? | If it lies or fails |
|---|---|---|
| The index | no | a wrong address or claim is rejected by the verifier, or shows as an address mismatch; the worst case is a wasted fetch |
| Swarm nodes and gateways | no | content does not match its reference, length or SHA-256 and is discarded |
| The mirror operator | no | as above |
| A claim file | no | the verifier rejects it |
| Display names, filenames | no | never used as evidence |
| quoderat's own code | only to pass arguments and report faithfully | kept small; `--show-command` prints the exact `vlean` invocation so the user can run it by hand |

Three consequences shape the tool:

- **The address has a provenance, and the report states it.** `computed` means `vlean hash` derived it from the user's export or module in this run. `given` means the user supplied `address=H`. `index` means it was looked up by name, and nothing ties it to a statement.
- **Axiom addresses are never taken from the index.** An axiom's address commits to its name and type. A lying index could offer the address of a different, inconsistent axiom under a familiar name. Axiom addresses come from the user's own export, or from a table in this repository that S1 derives with `vlean hash` and anyone can re-derive.
- **The meaning limit.** A claim shows that a declaration with a given address has a derivation. It never shows that the statement says what its author intends. That depends on the definitions it mentions, down to the library's. quoderat reports acceptance and never the word "true". ontodag's contract states the same limit for its certificates: proofs attest structure, never truth.

## 3. Objects

- **Verifier build.** A VLean commit together with the keys embedded in the binary built from it. Claims verify only under matching keys, so every record names the build (D6).
- **Publication.** A file with a before root, an after root, a tree of declaration leaves, at most one reference to a base, and one proof.
- **Declaration.** An address, an info digest, a display name, and one or more axiom sets it has been proved under.
- **Claim.** A file with the same two roots, one or more openings and the proof. Self-contained when the before root is the empty tree.

In the terms of the general design (§9), a checked fact is a triple. Here the checker is a verifier build, the statement is an address with a set of allowed axioms and the empty before root, and the witness is a claim.

## 4. Bytes on Swarm

- **Whole files, byte for byte.** A publication is stored exactly as upstream published it, so its SHA-256 can be compared with one upstream states. Claims are stored as `vlean open` wrote them. Whether a publication is also stored uncompressed is D8, after S2 and S3.
- **Redundancy level 0** (D7, proposed). With no erasure coding, the Swarm reference is a pure function of the bytes, and `swarmfs.content_address` computes it without a node. Anyone holding a file can confirm that the Swarm copy is the same file. Any other level makes the reference depend on parity the node generates.
- **Every stored object has a record**: reference, byte length, SHA-256, encoding, redundancy level, verifier build, source URL, date.
- **Fetching.** Read the header line first by range, to confirm kind and roots before pulling a large file. Check length and SHA-256 after. Cap the size at the record's length.
- **The cache** is `QUODERAT_HOME/objects/<sha256>`. For `vlean`, materialise the needed files in a scratch directory and pass every base explicitly with `--base`. Do not rely on VLean's sibling-file search.
- **Availability is best effort.** A postage batch has a finite life. The index can say when a batch was due to expire, but only a fetch shows whether the bytes are still there (THREATS T7).

## 5. The index

A recordstore store, published through a Swarm feed, read by owner address and topic. Keys are namespaced by checker from the first version, so other checkers can be added beside VLean without a migration.

Proposed schema (D8; S4 measures it):

| Key | Value |
|---|---|
| `meta/schema` | schema version |
| `vlean/pub/<after>` | `before`, `base` (a root or null), `ref`, `bytes`, `sha256`, `encoding`, `redundancy`, `verifier`, `wire` (`version`, `hash_version`), `decls` (count), `source`, `added` |
| `vlean/decl/<address>` | `name`, and `entries`: a list of `info`, `axioms`, `axset`, `pub` (an after root) |
| `vlean/claim/<address>/<axset>` | `ref`, `bytes`, `sha256`, `before`, `after`, `verifier`, `added` |
| `vlean/name/<display name>` | a list of addresses |

`axset` is our own key for an axiom set: the SHA-256 of its addresses, sorted, joined by newlines. It is not VLean's set digest, which we do not compute.

Properties this gives:

- **One root names a version of the whole index**, and recordstore proves inclusion and absence against it. "This index version has no claim for address H" is a checkable statement.
- **Entries only accumulate.** A record is a hint that some bytes exist. Two indexes merge by union, and a conflict costs nothing, because every hint is checked downstream.
- **Anyone can run one.** An index is a feed with an owner. A reader may follow several. Replacing the operator changes nothing about what is trusted.

The size is the open question: about 740,000 declaration records and as many name records for Mathlib alone.

## 6. Resolution and the report

`quoderat check SELECTOR` does four things.

1. **Fix the address.** From `--export FILE` or `--module MOD --project DIR` through `vlean hash` (provenance `computed`); from `address=H` (`given`); or from the index by name (`index`).
2. **Find a claim.** Look up `vlean/claim/<address>/…`. If there is one, fetch it and check length and SHA-256. If not, find the declaration's publication, pull it and its bases, and run `vlean open`.
3. **Verify.** Run `vlean verify CLAIM --address H` with the axiom flags, `--json`, and a timeout.
4. **Report** what the verifier returned.

```
  name or statement
        │  vlean hash (yours)  or  index (hint)
        ▼
     address ──► index: claim? ──yes──► fetch claim ─────────────┐
                    │ no                                         ▼
                    └──► pull publication + bases ─► vlean open ─► vlean verify ─► report
```

The report is the product. It has one shape, in text and in `--json`:

```
accepted     3ce705e0…fb3891d   riemannHypothesis   (address computed from Challenge.lean)
axioms       Classical.choice, Quot.sound, propext   (allowed: the standard three)
root         <after>, from the empty tree
verifier     vlean <commit>
claim        bzz://<ref>   446,898 bytes   sha256 <…>
```

Rules for it:

- The first word is `accepted` only for an unconditional acceptance as VLEAN §6 defines it.
- A before root other than the empty tree prints `accepted conditionally on <root>`. Trusted premises are listed.
- Provenance `index` prints `address taken from the index, not checked against a statement`.
- A rejection prints `rejected` and the verifier's reason from stderr. A timeout, a missing file or a hash mismatch prints `no result` with the cause. Neither is ever shown as a failure of the theorem.
- Exit codes follow `vlean`: 0 accepted unconditionally, 1 rejected or conditional without `--allow-conditional`, 2 could not run.

## 7. The writer side

A writer holds the index feed's key and a postage batch.

- `quoderat mirror FILE...` uploads publications and their bases, writes the `pub` records, and lists every leaf into `decl` and `name` records by reading the file line by line.
- **The claim cache.** When a writer resolves a claim that was not cached, it uploads the claim and records it. A cached claim needs no trust, since it is checked on every use, so a bad entry only wastes a fetch.
- **Pre-opening.** `vlean open` takes many selectors in one call, so a chosen set of claims can be prepared in batches.
- **One writer per feed.** Several operators means several feeds, not shared keys.

## 8. Opening without the library (Phase 2)

For a declaration with no cached claim, the reader must today pull the publication, 142 MB compressed for Mathlib, and open it. Two ways to avoid that, chosen after S6 (D9):

- **An opening table.** Open every declaration in batches with the stock tool. Store each `opening` line with its axiom set under `vlean/open/<after>/<address>`, and the publication's proof once. A reader fetches one record and the proof, assembles a claim file in the documented line format, and gives it to the stock verifier. This writes VLean's format but computes none of its hashes. S6 checks that such a claim is accepted and what the table costs.
- **An upstream hook.** VLean resolves a base, or reads a layout, through an external command. Cleaner, and it needs their agreement.

Either way the transfer for one theorem falls to the proof, a few hundred kilobytes, plus a record.

## 9. What generalises (Phase 3)

v0 is one instance of a wider pattern, set out in [PROPOSAL.md](PROPOSAL.md). A checked fact is a triple:

- a **checker**, a deterministic program pinned by hash;
- a **statement**;
- a **witness** that the checker accepts for that statement.

A fact is identified by its checker and statement. Witnesses attach to it, so two witnesses for one statement meet at one entry. Only acceptances are recorded, so the set only grows and merges by union.

Instances beside VLean:

| Checker | Statement | Witness |
|---|---|---|
| recordstore `verify_proof` | a key is, or is not, under a root | a trie proof envelope |
| ontodag `is_below` verifier at a registry version | X is below Y at root R | an `is_below` certificate |
| a build toolchain | these sources build to this binary | nothing; the run is the check |
| Lean's kernel, by replay | a declaration type-checks | the exported proof term |

What to reuse when that time comes:

- **ontodag's certificate envelope**, `{format, version, root, subject, evidence}`, with formats versioned by name. A VLean claim would be one more format.
- **factbond**, for what no checker settles: whether a statement means what its author intends, and whether a checker is sound. Bonds also fit checks that are too costly to repeat and have no succinct proof. They do not fit a claim that verifies in milliseconds, which is evidence and needs no one's word.

Nothing in v0 depends on this section. The checker namespace in the index keys (§5) is the only provision made for it.

## 10. The command line

| Command | Does |
|---|---|
| `quoderat check SELECTOR [axiom flags] [--export FILE \| --module MOD --project DIR]` | resolve, verify, report (§6) |
| `quoderat claim SELECTOR -o FILE` | resolve to a claim file without verifying |
| `quoderat pull ROOT` | fetch a publication and its bases into the cache |
| `quoderat mirror FILE...` | writer: upload and index (§7) |
| `quoderat index show \| root \| prove KEY` | inspect the index; inclusion or absence proof for a key |
| `quoderat axioms --export FILE` | derive axiom addresses with `vlean hash` |

A selector is a display name, `address=H` or `core=H`, as in `vlean open`. Axiom flags mirror `vlean verify`: `--no-axioms`, `--allow-axiom H`, `--allow-any-axioms`, plus `--standard-axioms` for the three standard axioms from the table of §2. Every command takes `--json` and `--show-command`.

## 11. Open questions

| Question | Answered by | Decision |
|---|---|---|
| Does the published claim verify on an ordinary CPU, and how is a verifier build named? | S1 | D6 |
| What does opening one theorem cost today? | S2 | D8, D9 |
| Do the files survive a Swarm round trip with a predictable reference, and at what price? | S3 | D7, D10 |
| Can recordstore hold the index with fast cold lookups? | S4 | D8 |
| How long from a name to an accepted claim? | S5 | Phase 0 gate |
| Is a claim assembled from an opening table accepted? | S6 | D9 |
| May VLean's files be mirrored publicly? | the VLean issue | D4 |
| Is VLean planning its own registry? | the VLean issue | D13 |
