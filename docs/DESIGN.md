# quoderat: design

Status: design draft, revised 2026-12-31 after a second reading of VLean, of its open pull requests and of Leap's. Nothing implemented. Phase 0's spikes have since measured much of it with VLean's tools and on Swarm, and the text says where (S1, S2, S6, S3, S4, S5). Open choices are in [DECISIONS.md](DECISIONS.md), and the experiments that close them in [SPIKES.md](SPIKES.md). The VLean facts used here are in [VLEAN.md](VLEAN.md). Where the project sits among other work is in [CONTEXT.md](CONTEXT.md).

## 1. Purpose and non-goals

VLean proves a whole Lean library once and lets anyone check one theorem from a short claim. Its authors want a library of reusable proofs to grow from this, and describe a claim as something a server may hand to a light client. Three things are missing around it:

- **a place where publications live** and can be found by root. Upstream says so itself: Leap's notes call it open where users download VLean and Mathlib's proof, and both are put in place by hand today (VLEAN §9);
- **the claim for one theorem without the library**. Today that takes the publication, 142 MB compressed for Mathlib, and a pass over all of it;
- **a way to ask whether a claim for an address already exists**, across publications, publishers and Lean versions.

quoderat supplies these on content-addressed storage. It has three parts: files on Swarm, an index, and a resolver that fetches a claim and hands it to the `vlean` verifier.

The first user it should serve is the one upstream is building for: a Lean project that names a claim file in place of a proof (VLEAN §10). `quoderat claim` writes that file.

Non-goals:

- **Proving.** quoderat never runs a prover.
- **Verifying.** The `vlean` binary verifies. quoderat calls it and reports what it said.
- **Deciding truth or meaning.** See §2.
- **Consensus.** Acceptance is a deterministic check anyone can repeat. Nothing here needs agreement between parties.
- **Changing VLean.** v0 needs no upstream change.
- **Conditional claims.** v0 checks claims that start from the empty tree and no others (D14).
- **Other checkers.** That is Phase 3 (§9).

## 2. The trust statement

Someone who uses quoderat to conclude that a theorem holds relies on exactly these:

1. **The VLean verifier** they built, from a commit they chose, and its cryptographic assumptions (VLEAN §8).
2. **The address.** Either it was computed from their own statement, or they chose to accept an address someone gave them.
3. **The axioms** they allowed.
4. **Their toolchain**: the elaborator and `lean4export`, at the versions they ran, which turn their statement into kernel terms. And their own reading of the definitions the statement mentions.

They do not rely on anything else:

| Part | Trusted? | If it lies or fails |
|---|---|---|
| The index | no | a wrong address or claim is rejected by the verifier, or shows as an address mismatch; the worst case is a wasted fetch |
| Swarm nodes and gateways | no | content does not match its reference, length or SHA-256 and is discarded |
| The mirror operator | no | as above |
| A claim file | no | the verifier rejects it |
| Display names, filenames | no | never used as evidence |
| What a record says about where a publication came from | no | it is a hint for rebuilding addresses; a wrong hint costs a wasted build |
| quoderat's own code | only to pass arguments and report faithfully | kept small; `--show-command` prints the exact `vlean` invocations so the user can run them by hand |

Four consequences shape the tool:

- **The address has a provenance, and the report states it.** `computed` means `vlean` derived it from the user's project or export in this run. `given` means the user supplied `address=H`. `index` means it was looked up by name, and nothing ties it to a statement.
- **With a statement, VLean does the comparing.** For provenance `computed` the verdict comes from `vlean comparator`, which builds the user's statement, derives its address, its info digest and the addresses of the permitted axioms, and requires the claim to open exactly those (D15). quoderat fetches the claim and does no comparing of its own.
- **Axiom addresses are never taken from the index.** An axiom's address commits to its name and type. A lying index could offer the address of a different, inconsistent axiom under a familiar name. On the `computed` path the comparator derives them from the user's project by name. For a given address they come from the user's own flags, or from a table in this repository that S1 derives with `vlean hash` and anyone can re-derive.
- **The meaning limit.** A claim shows that a declaration with a given address has a derivation. It never shows that the statement says what its author intends. That depends on the definitions it mentions, down to the library's. quoderat reports acceptance and never the word "true". ontodag's contract states the same limit for its certificates: proofs attest structure, never truth.

One more fact follows from how addresses are made:

- **An address belongs to a build.** The same Lean source gives another address under another Lean version, another toolchain or another Mathlib commit, because the address covers every definition under the statement as it was elaborated (VLEAN §2). So a miss in the index is weak evidence. It can mean that nobody has proved the statement, or that the user's build differs from the publisher's in one definition far below. The resolver says which it looks like (§6), and every publication record carries what its publisher says it was built from.

## 3. Objects

- **Verifier keys.** The verifying keys embedded in a `vlean` binary. A claim verifies only under the keys it was made with. Many commits share one set of keys; a new Lean version or a change of rules makes a new one. Every record names its keys and a commit that carries them (D6).
- **Publication.** A file with a before root, an after root, a tree of declaration leaves, at most one reference to a base, and one proof.
- **Declaration.** An address, an info digest, a display name, and one or more axiom sets it has been proved under.
- **Claim.** A file with the same two roots, one or more openings and the proof. Self-contained when the before root is the empty tree. The proof is nearly all of it, and is the same for every claim of one publication (VLEAN §7).

In the terms of the general design (§9), a checked fact is a triple. Here the checker is a verifier with its keys, the statement is an address with a set of allowed axioms and the empty before root, and the witness is a claim.

## 4. Bytes on Swarm

- **Whole files, byte for byte.** A publication is stored exactly as upstream published it, so its SHA-256 can be compared with one upstream states. For Phase 2 Mathlib's publication is also stored uncompressed, which range reads need. For the first set neither form has to be on Swarm: the head lists upstream's URL with the SHA-256 (D8, closed by Peter on 2026-12-31).
- **Bare data references.** A file is stored with swarmfs's `put_blob` and read with `read_reference`. Its reference is then the Swarm hash of the bytes and of nothing else. A manifest reference, which is what `fs.upload` returns, also covers a path and metadata, and is not used to name a file.
- **Redundancy level 0** (D7, closed by Peter on 2026-12-31). With no erasure coding, `swarmfs.content_address` computes the reference without a node. Anyone holding a file can confirm that the Swarm copy is the same file, and can put it back under the same reference if the network loses it. swarmfs cannot do that for any other level, because the node generates the parity. The rule Peter gave with the decision: what can be reproduced is stored without redundancy. A coded copy, under a reference of its own beside the plain one, is for a file that could not be made again.
- **Count chunks, not bytes.** Postage is paid per 4 KB chunk slot. A batch doubles in price with each step of depth, and it is full when any one of its 65,536 buckets is. A record stored as its own blob costs a whole chunk however small it is. So the design prefers a few large files read by range to many small blobs (§5, §8).
- **Every stored object has a record**: reference, byte length, chunk count, SHA-256, encoding, redundancy level, verifier keys, date, and where else the same bytes can be had.
- **A second source.** A record may name another place for the same bytes, such as upstream's own URL. SHA-256 makes one source as good as another. So a large file need not be on Swarm for the index to be useful, and Mathlib's publication can be listed with upstream's URL until the postage for it is approved (D10).
- **Fetching.** Read the header line first by range, to confirm kind and roots before pulling a large file. Check length and SHA-256 after. Cap the size at the record's length. Through a gateway, swarmfs can check every chunk against its address, so a gateway need not be trusted. That check costs 0.22 s a chunk today, one round trip each in turn, half a minute for a claim (S3). A claim does not need it: read it plain, compare the SHA-256 with the record, and let `vlean verify` decide. Keep the chunk check for what nothing else checks.
- **The cache** is `QUODERAT_HOME/objects/<sha256>` for claims and tables, and `QUODERAT_HOME/publications/<after root>.vlean` for a publication fetched with `quoderat pull`. A cached file is checked against its record on every use, like any other source: S5 caught a damaged cache file being used unchecked. For `vlean`, materialise the needed files in a scratch directory and pass every base explicitly with `--base`. Do not rely on VLean's sibling-file search.
- **Availability is best effort.** A postage batch has a finite life. The index can say when a batch was due to expire, but only a fetch shows whether the bytes are still there (THREATS T7).

## 5. The index

The index has two parts, because its contents are of two kinds.

**The catalogue** is small and changes: which publications exist, which claims are ready, which verifier keys there are. It is a recordstore store, published through a Swarm feed and read by owner address and topic. Keys are namespaced by checker and by hash version from the first version, so other checkers and a later VLean hash can sit beside this one without a migration.

| Key | Value |
|---|---|
| `meta/schema` | schema version |
| `vlean/keys/<keys>` | commits that carry these keys, the Lean versions they serve, one small claim known to verify under them (a probe, D6), and any advisory against them (THREATS T5) |
| `vlean/h6/pub/<after>` | `before`, `base` (a root or null), `keys`, `wire`, `hash`, `decls` (count), `plain` (length and SHA-256 of the file unpacked), `sources` (each a URL with the length, SHA-256 and encoding of the file as served there), `origin`, `tables`, `added`; and for Phase 2 `proof` and `ends` |

`origin` is what the publisher says the declarations were built from: the Lean version, the toolchain, each package with its revision, and the SHA-256 of the export if known. It is a hint for rebuilding addresses and proves nothing. `proof` is the publication's proof line stored once on its own. `ends` is a small file with its header and set lines, which a composed claim needs (§8). `tables` names the files below, each with its reference, length, chunk count and SHA-256, its `rows`, and for a table read by range its `span` and `reach`. The exact shape of every record and table that Phase 1 writes is in [PROTOCOL.md](PROTOCOL.md).

S4 measured this catalogue with a record for each claim as well, and moved the claims out ([spikes/s4/RESULTS.md](../spikes/s4/RESULTS.md)). recordstore writes 2.4 blobs a record and sends each small blob as three chunks. A catalogue of 109 claims took 814 stamps, more than the 577 chunks of the claims, and reading one record took eight fetches in a row, 2 s through a gateway. So recordstore holds the head only: a handful of records. Peter closed D8 so on 2026-12-31. recordstore sends each of the head's one-chunk blobs at redundancy level 1, its own rule: an exception to D7 that was put to him and left, about 45 stamps where level 0 would be 15.

**The tables** are large and never change: one set per publication, built once by the mirror from the publication and named in its catalogue record with length and SHA-256.

| Table | Rows | Read by |
|---|---|---|
| `addresses` | one per leaf, 19 bytes, sorted: the first 8 bytes of the address, then the offset and length of the leaf's line in the uncompressed publication and the leaf's place in the tree | one range read of 32 KB around the row's estimated place |
| `names` | the same row, keyed by the first 8 bytes of SHA-256 of the display name | one range read of 38 KB |
| `claims` | one per stored claim, 76 bytes, sorted: the first 8 bytes of the address, the claim's reference, its SHA-256 and its length | read whole while small, by one range read later; rewritten when claims are added |
| `claim_names` | one line of text per stored claim that has a display name: the address and the name, sorted by name | read whole; it is how a name finds a stored claim before the `names` table exists, and how a mirror's names are listed |
| `tree` | the digest of every node of the publication's tree (Phase 2, §8) | a few range reads along a path |

**One read finds a row** (S4). A row's place is near `key / span × rows`, and the reader fetches the rows within `reach` of it in one request. If the key is not among them, the table does not have it. The writer measures `span` and `reach` when it builds the table. It must: VLean's addresses do not use the whole range of 256-bit values, since every four-byte group stays below `0x78000001`, and an estimate that assumed otherwise found nothing. For Mathlib `reach` is 843 rows for `addresses` and 1,005 for `names`. Cold, such a read took 0.2 s through a gateway on a connection in use, 0.4 s on an idle one and 0.84 s as the first request of a new one. Through a light node at home it took 1.1 s, or 0.5 s with Bee's read-ahead turned off. Every range read sends `Swarm-Lookahead-Buffer-Size: 0`: without it Bee fetches 256 KiB for a read of 32 KB and waits for it (S4 §8). The 8-byte key is a lookup key and proves nothing: the reader confirms the address and the name from the leaf's line.

**What Phase 1 builds.** The first set (D16) has `claims` and `claim_names` and nothing else. For the 306 claims of Mathlib's publication they are 23,256 bytes in 7 chunks and 31,440 bytes in 9 chunks; for the one claim of the Riemann hypothesis publication, 76 and 83 bytes, a chunk each. `addresses` and `names` point into the uncompressed publication on Swarm, which the first set does not store (D8), and at 3,459 chunks each they would not fit beside it in a batch of depth 17. They and `tree` come with Phase 2. Until then a declaration without a stored claim is reached by pulling its publication (§6).

Names are lookup hints, and one display name can stand for several declarations. S2 saw it under one root: 1,114 display names of the Riemann hypothesis publication are also in its Mathlib base, each with another address there, and `vlean open` by name returns the top layer's leaf without a word. So a `names` row leads to every leaf of that name, and the resolver lists them all.

Properties this gives:

- **One root names a version of the catalogue**, and recordstore proves inclusion and absence against it.
- **Entries only accumulate.** A record is a hint that some bytes exist. Two indexes merge by union, and a conflict costs nothing, because every hint is checked downstream.
- **Anyone can run one.** An index is a feed with an owner. A reader may follow several. Replacing the operator changes nothing about what is trusted.
- **It can be read without our code.** A lookup is a handful of HTTP range requests against a Bee node or a gateway. Any language can do that in a page of code (D17). Reading the head needs recordstore's trie, a few fetches.
- **A reader keeps the last root it resolved.** Resolving the feed took 3 to 6 s in S4, because finding the newest update means asking for the one after it. So a reader uses the root it has and asks the feed in the background, or when a lookup misses.

**Why the listing is not in recordstore.** The first draft put a record per declaration and a record per name in recordstore: about 1.5 million records for Mathlib. S4 built that form at 10,000 and at 100,000 declarations and scaled it: 3.6 million blobs, and 10.8 million stamps as recordstore uploads them, which needs a postage batch of depth 24. The two sorted tables hold the same information in 6,918 chunks.

**Finding an index.** An index is named by its owner address and topic. A name-service record may point at one, since both ENS and the Gwei Name Service can carry a Swarm content hash. That is a convenience for readers and adds no trust.

## 6. Resolution and the report

`quoderat check SELECTOR` does four things.

1. **Fix the address.** From `--module MOD --project DIR` or `--export FILE` through `vlean hash --json` (provenance `computed`); from `address=H` (`given`); or from a table of names, or the leaves of a publication in the cache (`index`).
2. **Find a claim.** Look the address up in each publication's `claims` table and take a row whose publication names the keys of the local verifier. Fetch the claim, check its length and SHA-256, and see that it is a claim from the empty tree that opens this address. If there is none, make one from a publication: by the path-only route of §8 where that exists (Phase 2), else with `vlean open` from a copy that `quoderat pull` put in the cache. `--claim FILE` or `--claim bzz://REF` uses a claim the user names in place of all this.
3. **Verify.** With a statement: `vlean comparator` in the user's project, then `vlean verify --json` for the details of the report. Both must accept, and a rejection needs both to reject: the comparator answers `rejected` for more than a bad claim (PROTOCOL §8). With an address alone: `vlean verify CLAIM --address H` with the axiom flags. Always with a timeout, which ends the run and everything it started.
4. **Report** what the verifier returned.

```
  name or statement
        │  vlean hash (yours)  or  names table (hint)
        ▼
     address ──► catalogue: claim? ──yes──► fetch claim ────────────────┐
                    │ no                                                ▼
                    └──► addresses table: which publication?      vlean comparator
                              │                                   vlean verify ──► report
                              ├─ path-only opening (§8) ────────────────▲
                              └─ pull publication + bases ─► vlean open ┘
```

The report is the product. It has one shape, in text and in `--json`:

```
accepted     00b18f3e4d5565104de3240b16366305609bc9a546b40d9746e59ac056b256aa   Complex.exists_root
statement    Complex.exists_root in module Challenge of the project in ., compared by vlean comparator
axioms       Classical.choice 060a036f…46c33bbc, Quot.sound 194c418f…2f7427c8, propext 76f1e97f…0b1e9bc4   (allowed: the standard three)
root         084ec02d5f6f05d4519ba5ab1c796e6074e1bdc65bbf960f19fe5afa51875979, from the empty tree 4eb417df…2382ad07
verifier     vlean 47a8e7ae, keys 06617653cae39c22d6714e5bbeda75b37811c54cc6acead3c641b74635a5f476
claim        bzz://0a00542c…bc2be23e   577,642 bytes   sha256 3f9354b7…17ba4ba9   (stored claim, fetched from …)
fetched      13 requests, 604,611 bytes
```

That is the run of 2026-12-31 for the fundamental theorem of algebra, against the first set on local disk ([results](results/phase1-2026-12-31.md)). Digests are shortened here to fit the page. The command prints every one in full.

Rules for it:

- The first word is `accepted` only for an unconditional acceptance as VLEAN §6 defines it.
- The `statement` line carries the provenance. For `given` it reads `none: address given by you`. For `index` it reads `none: the index gave this address for the name N; not checked against a statement`, and the first line then shows the address without the name. S5 saw why: with a poisoned index the first line read `accepted`, another declaration's address, and the name the user had typed.
- A rejection prints `rejected` and the verifier's reason from stderr. Neither a rejection nor anything below is ever shown as a failure of the theorem.
- `no result` covers everything else, with the cause: no claim found, a fetch that failed, a hash mismatch, a timeout, a missing binary, verifier keys that do not match the claim's, or a claim that does not start from the empty tree. If the verifier exits 0 for something short of an unconditional acceptance, the first line says which condition failed and the word `accepted` is not printed.
- A rejection is reported as one only if the same binary accepts the probe claim recorded for the claim's keys (D6). If the probe is rejected too, the keys do not match and the report is `no result`. A claim the user named with `--claim` has no record and so no probe: a rejection of it is `no result` with the verifier's reason.
- A table that cannot be fetched, or does not match its record, is a failed read. The report then says that part of the index could not be read, and does not say that the claim is not in it.
- The last line says how many requests the check made and how many bytes it fetched.
- An inductive type, a constructor or a recursor is confirmed only with the user's Lean export (`vlean verify --export`). Asked by address alone, the verifier refuses with exit code 1. The report then says `no result: this kind of declaration needs your export`, never `rejected`. These kinds are 3.3% of Mathlib's leaves (S2).
- Exit codes: 0 accepted unconditionally, 1 rejected by the verifier, 2 no result. A failure of quoderat's own is `no result` and 2, never the 1 that Python gives an uncaught error (THREATS T19).

**When the address is not found.** If the name is in some publication under another address, say so, with that publication's `origin` beside what the user's project pins:

```
no result    no claim for 7a41…e2c0, the address your build gives riemannHypothesis
             the name is published at 3ce705e0…fb3891d, built from lean 4.36.0, mathlib v4.36.0
             your project pins lean 4.37.0, mathlib v4.37.0
             an address covers every definition under the statement; rebuild at the published revisions to compare
             not looked for among the 38,906 declarations of the publication 51d792b5…27f3f020: it is not in your cache, and `quoderat pull 51d792b5…27f3f020` fetches it
             a miss is not a verdict on the statement
```

The fifth line appears for each publication the index lists by an address and the reader has not pulled: a claim is stored for a few declarations, and the rest were not looked for.

Telling the user which definition differs needs the addresses of the statement's whole closure on both sides. That is later work (§9).

## 7. The writer side

A writer holds the index feed's key and a postage batch.

- **A mirror is built in a directory and then pushed.** `quoderat mirror pub`, `claims` and `claim` write an index on local disk: a `HEAD` file, the head's blobs, and every table and claim in a file named by the Swarm reference its bytes will have. A directory is a complete index. A reader can be pointed at one, the tests are run against one, and everything a push would cost is counted from it offline, by chunk address. `quoderat mirror push` prints that count and uploads nothing unless it is given `--upload`, which spends postage (D10). A push checks the feed's key and the batch before it sends anything. It sends every file as a bare blob at level 0 and stops if one comes back under another reference than its bytes give (D7). It moves the feed last, so a push that stops leaves readers on the index they had. A later push sends every file again: S3 saw a chunk that is sent twice under one batch stamped once, so that costs time and no postage.
- `quoderat mirror pub FILE --url URL --packed FILE` writes a publication's record from a local copy, with the `origin` the operator states. The publication itself is listed, not stored: the record names where it can be had and the length and SHA-256 of the file as served there, after checking that the packed file unpacks to the publication.
- **Claims are made in batches and stored aligned** (§8). `quoderat mirror claims PUB NAME…` runs `vlean open` once with every address, splits the result into one claim per opening, and pads each. Composing each opening from the leaf's line and a tree file gives the same bytes without opening the publication (S6), and is how Phase 2 will make them. Either way `vlean verify` checks a claim on the writer's machine before it is recorded, and a declaration the verifier does not accept on its own is left out. That check is the writer's care and nothing a reader relies on.
- `quoderat mirror claim FILE --probe` records a claim that exists as a file, byte for byte, and makes it the probe for its verifier keys (D6).
- **The claim cache**, not built in Phase 1: a writer that resolves a claim nobody stored could upload it and record it. A cached claim needs no trust, since it is checked on every use, so a bad entry only wastes a fetch.
- **The first set** (D16): the Riemann hypothesis claim, and a claim for each declaration that Mathlib's own `docs/100.yaml` names for Freek Wiedijk's hundred theorems and that the publication holds as a theorem or a definition. S6 built it on local disk: 87 of the 105 declarations named at Mathlib `v4.36.0`, for 64 of the hundred, each accepted by `vlean verify`. 16 of the others are in Mathlib's archive, which the publication does not cover, and 2 are inductive types. With the published claim that is 88 claims in 514 chunks, with names people already know. Peter chose the wider set on 2026-12-31: the declarations of Mathlib's longer list, `docs/1000.yaml`, as well, 307 claims in 1,171 chunks, which fit the same batch of depth 17 by their addresses. If the index's chunks push them out of it, the set falls back to the hundred theorems.
- **One writer per feed.** Several operators means several feeds, not shared keys.
- **The writer's care** (THREATS T20). A claim is filed only by a verifier whose keys are the ones its publication's record names, and a record with claims keeps its keys. Rows only accumulate: the head is read again under a lock before it is written, and a run that finds it moved writes nothing. Each file is compared with the plan before it is sent. The writer refuses an address, a commit or an origin that its own reader would drop, and neither the feed's key nor the batch's id is printed.

## 8. Opening without the library

For a declaration with no cached claim, the reader must today pull the publication and open it. S2 measured that for Mathlib: 142 MB to fetch, 375 MB unpacked, then 14 s and 659 MiB for `vlean open` on a laptop. The claim that comes out shows what a cheaper route can use: of its 575,911 bytes, 573,546 are the proof line, which every claim of that publication repeats, and the opening itself is 1,907 bytes. The published Riemann hypothesis claim has the same shape with a smaller proof line: 445,314 of 446,898 bytes (VLEAN §7).

Four ways, the cheapest to try first. S6 ran the first three: the stock verifier accepts all of them ([spikes/s6/RESULTS.md](../spikes/s6/RESULTS.md)). Peter closed D9 on 2026-12-31: (a) for the first set, then (c) for the whole publication, or (d) in its place if upstream documents its index first.

- **(a) Aligned claims, made on demand.** A claim whose opening line is padded with JSON whitespace so that the proof line starts on a 4,096-byte boundary. Swarm then stores the proof's chunks once for the whole publication, and each further claim costs two new chunks, its first and its root, or three when the proof is longer than 127 chunks and a node of the claim's own sits between them. Mathlib's proof line is 141 chunks, so three (S2). The file is still a complete claim that the stock verifier reads, it has its own reference, and one GET fetches it. VLean's format allows free whitespace inside a line. S6 padded ten claims in the opening line and the stock verifier accepted all ten. S3 saw the shared chunks charged once: 144 stamps for the proof, then 3 or 4 for each claim. A reader who holds the proof needs only the first 4,096 bytes of a further claim. All but six of Mathlib's 739,452 declarations fit their head in one chunk.
- **(b) An opening table.** Every opening made ahead of time, in one sorted file. A reader fetches one row and the proof and assembles a claim. 1.40 GB for Mathlib (S2).
- **(c) A digest tree.** The digest of every node of the publication's tree, stored once. `vlean inspect --json` prints them at full depth in 33 s: 47 MB for Mathlib as bare digests (S2). A reader takes the leaf's own fields from the publication by a range read, takes the sibling digests along its path from the tree file, and writes the opening line itself. This covers every declaration for the price of one small file. It is how transparency logs serve inclusion proofs from static files. It also asks the most of us: we would compose an opening from parts instead of copying one. S6 did it: for 10,000 sampled leaves the composed opening is byte for byte the line `vlean open` writes, and the composed claims are accepted. Laid out for reading, the digests are a file of 49 MB in which a path costs 18 small reads, 2.3 KB. All 739,452 openings compose from it in two minutes.
- **(d) Upstream's own index.** vlean#94 gives VLean exactly this structure as a local cache: the digests of a base's tree and the record of each name, 86 MB for Mathlib. If it became a documented file that `vlean open` could read by range from a URL, quoderat would only have to host it. The issue asks.

What each costs, in chunks and in the smallest batch that holds it at swarmfs's default overflow risk of 1%, computed offline with swarmfs 0.16.0 at redundancy level 0:

| Stored | Chunks | Batch depth | xBZZ a year | xBZZ a month |
|---|---|---|---|---|
| (a) for the first set of claims (D16), with the publications listed by upstream's URL: 1,171 as built in S6 from both of Mathlib's lists, 514 from the hundred theorems alone, where 577 had been estimated | 1,171 | 17 | 17 | 1.4 |
| Both publications as published | 36,814 | 19 | 69 | 5.7 |
| The same with the two tables of §5, as S4 measured them | 44,100 | 19 | 69 | 5.7 |
| The same with (c) and the Mathlib publication uncompressed | 148,500 | 20 | 138 | 11.5 |
| (b) | 345,000 | 21 | 276 | 23 |
| (a) for every declaration | 2,218,000 | 23 | 1,102 | 92 |
| The first draft's index, a record per declaration and per name, as recordstore uploads it (S4) | 10,836,000 | 24 | 2,208 | 184 |

S2 measured the publications, the digests, the openings and the length of names ([spikes/s2/RESULTS.md](../spikes/s2/RESULTS.md)). S4 measured the tables: 3,459 chunks each for Mathlib. The price is about 3.6 × 10⁹ PLUR per chunk per day, as two batches bought in November and December 2026 were charged. It moves: on 2026-12-31 a node reported 164,104 PLUR per chunk per block, which is 2.8 × 10⁹ a day and would make every xBZZ figure here about a fifth lower. Take the chunks and the depths as the result and the xBZZ columns as one season's rate. S0 asked the network again that afternoon and got 163,677: the same chunks and depths, and 13.5, 54, 108, 217 and 433 xBZZ a year for depths 17, 19, 20, 21 and 22 ([spikes/s0/RESULTS.md](../spikes/s0/RESULTS.md)). S3 asked once more and got 163,415: 13.5, 54 and 108 xBZZ a year for the first set, the two publications, and everything for every declaration ([spikes/s3/RESULTS.md](../spikes/s3/RESULTS.md)).

Each step of depth doubles the price. One batch of depth 20 holds everything needed to serve a claim for any Mathlib declaration. No form that stores a claim or a record per declaration fits below depth 22.

So the plan, which is now the decision (D9), is (a) for a chosen set in Phase 1, and (c) for full coverage in Phase 2, with (d) taking its place if upstream documents its index before then. (c) is accepted, so (b) is dropped: it is 28 times the size for the same reach. The writer can make every claim by composing, without `vlean open`, and still has `vlean verify` check each one before recording it.

A composed claim that the verifier rejects is a fault of the tree file or the table it was made from, not of the declaration. The resolver reports it as `no result: the index's data did not yield a valid claim`, and falls back to the publication.

## 9. What generalises (Phase 3)

v0 is one instance of a wider pattern, set out in [PROPOSAL.md](PROPOSAL.md). A checked fact is a triple:

- a **checker**, a deterministic program pinned by hash;
- a **statement**;
- a **witness** that the checker accepts for that statement.

A fact is identified by its checker and statement. Witnesses attach to it, so two witnesses for one statement meet at one entry. Only acceptances are recorded, so the set only grows and merges by union.

Instances beside VLean:

| Checker | Statement | Witness |
|---|---|---|
| Ix's verifier (CONTEXT §2.2) | a Lean declaration, by Ix's own address, which covers its proof | a certificate and, in release 0.5, the library's environment |
| recordstore `verify_proof` | a key is, or is not, under a root | a trie proof envelope |
| ontodag `is_below` verifier at a registry version | X is below Y at root R | an `is_below` certificate |
| a build toolchain | these sources build to this binary | nothing; the run is the check |
| Lean's kernel, by replay | a declaration type-checks | the exported proof term |

The first of these looked the nearest and is not there yet. Ix's certificate has the size of VLean's proof. But release 0.5 has no small witness for one theorem of a large library, and its address of a theorem cannot be computed from a statement (CONTEXT §2.2). The storage forms of §8 would fit once it has both. One store that serves two rival checkers would still show the generality better than any checker of our own.

Registries are the other neighbour (CONTEXT §2.1). Palomar and QED record that a hosted run checked a result. An entry of theirs could name a claim, or a claim record could name an entry (D18).

What to reuse when that time comes:

- **ontodag's certificate envelope**, `{format, version, root, subject, evidence}`, with formats versioned by name. A VLean claim would be one more format.
- **factbond**, for what no checker settles: whether a statement means what its author intends, and whether a checker is sound. Bonds also fit checks that are too costly to repeat and have no succinct proof. They do not fit a claim that verifies in milliseconds, which is evidence and needs no one's word.

One thing v0 leaves out belongs here as well: **the statement behind an address**. quoderat maps an address to evidence for it, and not to what it says. A reader who is handed an address can only learn the statement by building the library at the right revision. The part of an export that an address depends on is small, 11 MB for the Riemann hypothesis against 352 MB for the whole (VLEAN §7), and `vlean hash` recomputes the address from it. Stored beside the claim, it would let a reader check that an address and a statement belong together without a Lean build, and would let the resolver say which definition differs when two builds disagree. Mathlib is under the Apache licence, so storing its terms is allowed. Not measured, not scheduled.

Nothing in v0 depends on this section. The namespaces in the index keys (§5) are the only provision made for it.

## 10. The command line

| Command | Does |
|---|---|
| `quoderat check SELECTOR AXIOMS [--module MOD [--project DIR] \| --export FILE] [--claim SOURCE]` | resolve, verify, report (§6) |
| `quoderat claim SELECTOR -o FILE` | resolve to a claim file without verifying |
| `quoderat pull ROOT [--from FILE_OR_URL]` | fetch a publication into the cache, checked against its record |
| `quoderat index show \| names \| root \| prove KEY` | inspect the index; inclusion or absence proof for a key of the head |
| `quoderat axioms (--module MOD [--project DIR] \| --export FILE)` | derive the standard axioms' addresses with `vlean hash` |
| `quoderat mirror pub \| claims \| claim \| push` | writer: build an index in a directory, count it, push it (§7) |

A selector is a display name or `address=H`. Selecting by `core=H`, as `vlean open` can, is not in Phase 1. `AXIOMS` is one of `--standard-axioms`, `--no-axioms` and `--allow-axiom H…`, and it is required: quoderat has no default for what the user allows. `--allow-any-axioms` is not offered for a check. With a statement only the first two are taken, since `vlean comparator` is given axioms by name. Every command takes `--json`, `--show-command`, `--index`, `--bee` and `--vlean`.

`quoderat claim` is the command a Leap project would use: it writes the file that `succinct theorem … from "x.vclaim"` names (VLEAN §10; that syntax is on a branch and may change).

## 11. Open questions

| Question | Answered by | Decision |
|---|---|---|
| Does the published claim verify on an ordinary CPU, and how are verifier keys named? | S1, 2026-12-31: yes, in 30 ms; by the SHA-256 of the keys file with a commit, tested with a probe claim (D6, closed on 2026-12-31) | D6 |
| Does `vlean comparator` give the verdict we need for the `computed` path? | S1, 2026-12-31: yes, with three additions | D15 |
| What does opening one theorem cost today, and how deep do leaves sit? | S2 | D8, D9 |
| Is a claim we assemble accepted: copied, padded, and composed from tree digests? | S6, 2026-12-31: yes to all three; composed claims are byte for byte `vlean open`'s | D9 |
| Do the files survive a Swarm round trip with a predictable reference, are shared chunks charged once, and at what price? | S3, 2026-12-31, with stand-in bytes on mainnet: yes, yes, and 13.5 to 108 xBZZ a year by what is stored | D7, D10 |
| Can two sorted files serve cold lookups in one or two range reads? | S4, 2026-12-31: yes, in one read of 32 to 38 KB; the catalogue is the slow part | D8 |
| How long from a name to an accepted claim? | S5, 2026-12-31, from a local store: 0.1 s for a stored claim, 0.4 s for one composed, 104 s with a statement, which is Lean's time. The stored claim fetched from Swarm through a gateway, the index local: 1.6 s. With the index on Swarm too, about 3 s and 2 to 6 s by estimate | Phase 0 gate |
| May VLean's files be mirrored publicly? | the licence merged on 2026-12-31; the example files are asked about in vlean#101 | D4 |
| What will upstream ship for distribution, and would it take a resolver? | the VLean issue | D13, D5 |
