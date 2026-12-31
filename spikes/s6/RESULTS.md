# S6 — Path-only opening: results

Run on 2026-12-31, between 13:35 and 14:00 UTC; step 7 at 21:00 UTC. Everything here was **run** on the machine below unless a line says it was read.

**Answer: yes, in all three forms.** The stock verifier accepts a claim whose opening was copied out of a larger claim, the same claim padded so that its proof starts on a chunk boundary, and a claim whose opening was written from parts: the leaf's line, and a path looked up in the digests that `vlean inspect` prints. The composed claims are, byte for byte, what `vlean open` writes.

## Setting

| | |
|---|---|
| Machine | Intel Core i7-6700HQ, 4 cores and 8 threads, 14 GiB RAM, ext4 on a SATA SSD |
| OS | Ubuntu 26.04.1 LTS, Linux 7.0.0-56 |
| vlean | `47a8e7ae6b3e16724cedfbb5407c5fa7fe36cf96`, the binary S1 built, with keys file `06617653…f476` |
| swarmfs | 0.16.0 at `8056ad2` |
| Bee | 2.8.5 (`2.8.5-e7eff185`), a light node on mainnet, for step 6 only |
| recordstore | not used in this spike |

Inputs from S2: the claim of 1,000 openings and the claim of 10,000 that `vlean open` made from Mathlib's publication, the listing of its 739,452 leaves, and the digest of every node as `vlean inspect --json` printed them.

"Accepted" below means what VLEAN §6 calls unconditional, checked field by field in `spikes/s6/claims.py`: `vlean verify CLAIM --address H` with the three standard axioms allowed exits 0 with `"result":"accepted"`, `conditional` false, `initial.basis` `empty`, no assumed axioms, the address in `proven` and not a premise, and its axioms among those allowed. Every such claim goes from the empty tree `4eb417df…ad07` to Mathlib's root `084ec02d…5979`.

The claims are under `~/.local/share/quoderat/spikes/s6/` and the tree files under `spikes/s6/data/`, which git ignores. Nothing of VLean's left this machine (D4).

## 1. Copied

`python3 spikes/s6/claims.py copied …/Mathlib-1000.vclaim --count 10 --open ../vlean/examples/mathlib/Mathlib.vlean`

Ten openings are taken from the claim of 1,000: the shallowest, the deepest and eight drawn at random, none of them an inductive member. Each becomes a claim of four lines: the header unchanged, the opening's set written again as set 0, the opening with `"set":0`, and the proof line unchanged. An eleventh, an inductive type, is there as a control.

| # | Kind | Axioms | Steps | Bytes | Verifier | Same bytes as `vlean open` gives for that address alone |
|---|---|---|---|---|---|---|
| 0 | theorem | 3 | 13 | 575,343 | accepted | yes |
| 1 | theorem | 3 | 22 | 575,982 | accepted | yes |
| 2 | definition | 3 | 22 | 576,116 | accepted | yes |
| 3 | theorem | 2 | 19 | 575,702 | accepted | yes |
| 4 | definition | 0 | 19 | 575,703 | accepted | yes |
| 5 | theorem | 3 | 21 | 575,911 | accepted | yes |
| 6 | theorem | 3 | 22 | 575,982 | accepted | yes |
| 7 | theorem | 3 | 21 | 575,911 | accepted | yes |
| 8 | theorem | 0 | 17 | 575,427 | accepted | yes |
| 9 | theorem | 3 | 20 | 575,840 | accepted | yes |
| 10 | inductive member | 3 | 22 | 576,065 | exit 1, `rejected`: `requested inductive member address requires --export` | yes |

**Ten of ten accepted.** Each copied claim is the file `vlean open` writes when asked for that one address, so a claim of many openings is a store of single claims. Row 10 is rejected as `vlean open`'s own claim for it is (S2): that is the verifier's rule for the kind, not a fault of the copy.

## 2. Padded

The same eleven, with spaces put before the opening's last brace until the proof line starts at byte 4,096. Each padded claim is 577,642 bytes.

**Ten of ten accepted**, and row 10 rejected for the same reason as before.

Where the spaces may go, on claim 5 (`python3 spikes/s6/claims.py pads …/copied-5.vclaim`):

| Padding | Verifier |
|---|---|
| spaces before the opening's last brace | accepted |
| spaces after the opening's first brace | accepted |
| spaces after a comma inside the path | accepted |
| tabs before the opening's last brace | accepted |
| spaces before the header's last brace | accepted |
| spaces before the set's last brace | accepted |
| spaces after the opening's last brace, before the line feed | accepted |
| spaces before the opening's first brace | accepted |
| spaces to byte 8,192 before the opening's last brace | accepted |
| a line of spaces before the proof | exit 1, `rejected`: `invalid record on line 4` |

Whitespace is free inside and around a record on its line, as VLEAN §4 says. A line of nothing but whitespace is not a record.

**The head fits one chunk for all but six declarations.** Header, set and opening together are 1,455 to 6,671 bytes over all 739,452 leaves, 2,298 at the median. Six leaves need 8,192.

**Shared chunks**, offline (`.venv/bin/python spikes/s6/claims.py shared …`): `swarmfs.split` on the ten padded claims gives 145 chunks each. All ten share 142 of them: the proof's 141 data chunks and one node above them. Each has three of its own. The ten together are 172 distinct chunks, where ten unpadded claims would be 1,440.

## 3. Composed

The tree file first. `python3 spikes/s6/treefile.py build spikes/s2/data/mathlib-tree.tsv spikes/s6/data/mathlib-k16.tree --cut 16` lays the digests out so that a path costs few reads: the top of the tree as an array in heap order, then one block for each subtree below the cut. It takes 1.8 s and computes no digest. Every digest in it is one that `vlean inspect` printed.

Then `python3 spikes/s6/claims.py composed PUB LISTING TREE --count 14 --name riemannZeta --name propext --name sorryAx --name Nat --open`. For each leaf it reads three things and nothing else: the leaf's line from the publication at the offset the listing gives, the axioms of the leaf's set, and the path from the tree file by the leaf's place. It writes the opening as the leaf's line without `name`, with `"set":0` and the path. The header is the publication's with `kind` changed to `claim`. The proof line is the publication's.

| # | Leaf | Kind | Axioms | Steps | Verifier | Same bytes as `vlean open` |
|---|---|---|---|---|---|---|
| 0 | `riemannZeta` | definition | 3 | 19 | accepted | yes |
| 1 | `propext` | axiom | 1 | 22 | accepted | yes |
| 2 | `sorryAx` | axiom | 1 | 19 | exit 1, `rejected`: `axiom outside allowlist: 3efe3ed5…f2286e` | yes |
| 3 | `Nat` | inductive member | 0 | 22 | exit 1, `rejected`: `requested inductive member address requires --export` | yes |
| 4 | the shallowest leaf, a private theorem | theorem | 3 | 9 | accepted | yes |
| 5 | `Std.Http.Status.rec`, the longest leaf line | inductive member | 3 | 21 | exit 1, `rejected`: `requested inductive member address requires --export` | yes |
| 6 | `Quotient.inductionOn₂`, a name outside ASCII | theorem | 0 | 22 | accepted | yes |
| 7 | a private theorem of `Init` | theorem | 1 | 19 | accepted | yes |
| 8 | `Filter.covariant_sub` | theorem | 3 | 21 | accepted | yes |
| 9 | `Std.ExtTreeMap.getKeyD_diff_of_not_mem_left` | theorem | 3 | 21 | accepted | yes |
| 10 | `Qq.tacticRun_tacq_=>_` | definition | 0 | 19 | accepted | yes |
| 11 | `Nat.Internal.SOM.Expr.mul.elim` | definition | 0 | 21 | accepted | yes |
| 12 | a theorem of `TensorProduct` | theorem | 3 | 21 | accepted | yes |
| 13 | `Subgroup.pi.eq_1` | theorem | 2 | 21 | accepted | yes |

**Fourteen of fourteen are the bytes `vlean open` writes.** Eleven are accepted. The three that are not are rejected by rules that have nothing to do with how the claim was made: `sorryAx` is not an allowed axiom, and two are inductive members. Row 2 is the control that composing does not get round the axiom check.

At scale (`claims.py bulk` and `claims.py every`):

- **10,000 of 10,000.** For every opening of S2's claim of 10,000, the opening composed from the leaf line and the tree file equals the line `vlean open` wrote, byte for byte. Header and proof line too.
- **All 739,452 openings compose**, in 117 s on one thread, 0.16 ms each. Together they are 1,402,435,331 bytes, the figure S2 worked out for form (b).

## 4. What each form costs

**To build**, for all of Mathlib, on this laptop:

| Form | How | Time |
|---|---|---|
| (c) the tree file | `vlean inspect --json` 33 s, reading its output 18 s, laying it out 2 s | under a minute |
| (b) every opening, by composing | the tree file, then 117 s | three minutes |
| (b) every opening, by `vlean open` in calls of 10,000 | 74 calls of 139 s (S2), not run | about three hours |
| (a) one padded claim on demand, by composing | three reads and a write | milliseconds, once the tree file exists |
| (a) one claim on demand, by `vlean open` | reads the 375 MB publication | 14 s and 659 MiB (S2) |

**To store and to read**, for one declaration. The proof line, 573,546 bytes in 141 data chunks, is the same for all and is fetched once.

| Form | Stored for all of Mathlib | A reader fetches, beside the proof |
|---|---|---|
| (a) padded claims | 3 chunks a claim: 2.2 million chunks, depth 23 | one file, 3 chunks that are its own |
| (b) opening table | 1,402,435,331 bytes, 345,089 chunks, depth 21 | one row of 1,897 bytes on average |
| (c) tree file, cut at 12 | 48,846,970 bytes, 12,021 chunks | the leaf line, and 14 ranges of the tree file: 30,291 bytes on average, 67,914 for the deepest leaves, in 16 chunks |
| (c) tree file, cut at 16 | 49,821,400 bytes, 12,261 chunks | the leaf line, and 18 ranges of the tree file: 2,333 bytes on average, 4,682 at most, in 13 chunks |

- The opening itself is 1,197 to 2,015 bytes on average by depth, 71 bytes a step.
- (c) also needs the leaf's line, 493 bytes on average. Today that means the unpacked publication, 92,172 chunks. A table of leaf lines would do as well. That is S4's choice (D8).
- The two cuts are one layout with one number changed. Eleven of the 13 chunks a path touches at cut 16 are in the top part, which is the same 4 MB for every leaf. Tiles of six levels, as transparency logs use, would bring a path down to about four chunk-sized reads. That is for Phase 2 to tune.

## 5. On Swarm

The node at hand is on mainnet, so nothing of VLean's went onto it (D4). Stand-ins did: seeded random bytes with the lengths and the shape of the proof line, of ten padded claims and of a slice of a tree file. [S3's results](../s3/RESULTS.md) have the run. What it shows for the three routes, read through a public gateway:

| Route | First declaration of a publication | Each further one, the proof in hand |
|---|---|---|
| (a) padded claim | one GET of 577,642 bytes, 145 chunks: 0.4 to 1.2 s | its first 4,096 bytes by range, one request: 0.2 s |
| (b) opening table | the proof, 573,546 bytes, 0.6 s, and one row | one row by range, 1,897 bytes: 0.2 s |
| (c) tree file, cut at 16 | the proof, the leaf line, and 18 ranges of the tree file: 576 KB in all | the leaf line and 18 ranges, 2.8 KB: 3.6 s one after another at 0.19 s each |

- **Stored once, charged once.** The proof took 144 stamps. The first padded stand-in took 4 and each of the next nine took 3, as `swarmfs.split` said of the real claims in step 2.
- **A padded claim is a head and the proof.** A reader who holds the proof line needs only the first chunk of any other claim of that publication.
- (c)'s 18 ranges do not depend on one another once the directory entry is read. Sent together they would cost about two round trips. That was not measured.
- Through a light node at home, a cold range read took 1.2 s where the gateway took 0.2 s. The count of reads in a row matters more than their bytes.
- The stand-in claims cannot be verified, being random. The real claims of steps 1 to 3 were verified from local files with the same lengths and the same chunk layout. A fetch that returns the right bytes, by SHA-256, hands the verifier the same file.

## 6. Rejections, and what to ask upstream

Nothing was rejected for how it was made, so there is no request that blocks us. Three things would make this route safer to build on, for the next time we write to them:

1. **Whitespace.** Padding rests on the rule that JSON whitespace inside a line is free. Their design document states it. A test in their suite for a padded claim would keep it from changing by accident.
2. **`vlean inspect --json` as an interface.** Form (c) takes every digest from it. If its fields change, the tree file has to be rebuilt, not the claims.
3. **Claims version 2.** vlean#93 adds the exact name to each opening. A publication's leaf line carries the display name only. If that merges as it stands, composing an opening needs the exact name from somewhere, and S6 must be run again.

## 7. The first set, built on local disk

Run on 2026-12-31 at 21:00 UTC, before D16 was put to Peter. Its figures had been read from the list on Mathlib's master and not checked against the publication.

`.venv/bin/python spikes/s6/firstset.py ../vlean/examples/riemann-hypothesis/.lake/packages/mathlib/docs/100.yaml ../vlean/examples/mathlib/Mathlib.vlean spikes/s2/data/mathlib-listing.jsonl spikes/s6/data/mathlib-k16.tree --also ../vlean/examples/riemann-hypothesis/riemannHypothesis.vclaim` (15 s, of which composing, padding and verifying took 3.0 s).

The list is `docs/100.yaml` at Mathlib `v4.36.0` (`fc4f59e5`), the revision VLean's example project pins. The publication was built from a later commit that upstream does not state (VLEAN §2), so each name was looked for among the publication's own leaves.

| | |
|---|---|
| Entries in the file | 100 |
| Entries that name a declaration | 78 |
| Declarations named | 105 |
| Of those, leaves of Mathlib's publication | 89 |
| Not in the publication | 16 |
| Names with more than one leaf | 0 |

**The 16 are in Mathlib's `Archive`**, a separate library in the same repository: `Theorems100.…`, `AbelRuffini.…`, `Ballot.…`, `Konigsberg.…` and `BuffonsNeedle.…`, for numbers 9, 16, 30, 37, 42, 46, 54, 70, 73, 81, 82, 83, 93 and 99 of the hundred. The publication proves `Mathlib` and what it imports, and the archive is not among that.

Each of the 89 was composed from its leaf's line and the tree file as in step 3, padded as in step 2, and given to `vlean verify` with the three standard axioms allowed:

| Kind | Claims | Accepted, unconditional | Not accepted |
|---|---|---|---|
| theorem | 82 | 82 | 0 |
| definition | 5 | 5 | 0 |
| inductive member | 2 | 0 | 2 |
| all | 89 | **87** | 2 |

- The two are `Nat` and `UniqueFactorizationMonoid`: exit 1, `rejected`, `requested inductive member address requires --export`. That is the verifier's rule for the kind (step 1, row 10), and the list names the types themselves there.
- Every accepted claim goes from the empty tree `4eb417df…ad07` to Mathlib's root `084ec02d…5979`, and uses no axiom outside the three.
- **Of the hundred theorems, 64 have at least one accepted claim**, and 62 have one for every declaration the file names.
- Counted offline with `swarmfs.split`: each claim is 145 chunks, and the 87 together are 403 distinct chunks, 142 shared and 3 of each claim's own. With the published claim's 111, which shares none, the set is **514 chunks**. That is depth 17, the smallest batch.

So the first set as built is 88 claims in 514 chunks. The estimate from master's file had been 109 claims in 577.

**Mathlib's longer list**, `docs/1000.yaml` at the same revision, which tracks the 1000+ theorems project by Wikidata id and calls itself work in progress. The same command with that file, and then with both (`… 100.yaml … --with …/1000.yaml`):

| List | Entries | Entries naming a declaration | Declarations | Leaves | In the archive | Accepted | Refused, inductive types | Entries with an accepted claim | Chunks, with the published claim |
|---|---|---|---|---|---|---|---|---|---|
| `100.yaml` | 100 | 78 | 105 | 89 | 16 | 87 | 2 | 64 | 514 |
| `1000.yaml` | 1,179 | 217 | 270 | 263 | 7 | 262 | 1 | 210 | 1,039 |
| both, each declaration once | | | 324 | 308 | 16 | **306** | 2 | | **1,171** |

- The 306 are 279 theorems and 27 definitions, verified in 10.3 s. Every one was accepted from the empty tree to Mathlib's root.
- **Both lists together still fit a batch of depth 17**, by `swarmfs.stamps.depth_for_addresses` on the 1,171 chunk addresses: no bucket gets a third chunk. That is exact for these chunks and leaves little room. The index's chunks are not among them, and by the rule of thumb for chunks not yet known a batch of depth 17 is good for 638. The check has to be run again on everything before an upload.

The claims are under `~/.local/share/quoderat/spikes/s6/firstset/`. Nothing left this machine (D4).

## What S6 settles

**Pass.** Ten copied claims were accepted by the stock verifier. Padding: yes. Composing: yes.

| For | What S6 gives |
|---|---|
| D9, opening without the library | (a) works as designed, at three chunks a claim for Mathlib's publication. (c) works from stock output and covers every declaration in 49 MB. (b) is not needed: it is 28 times the size of (c) for the same reach. (d) stays the better end if upstream documents its index. **Recommended: (a) for the first set in Phase 1, built by composing; (c) for all of Mathlib in Phase 2.** Peter closed it so that evening. |
| D16, the first set | Built and verified on local disk (step 7): 87 of the 105 declarations that `docs/100.yaml` names at Mathlib `v4.36.0` give a claim the verifier accepts, for 64 of the hundred theorems. 16 are in Mathlib's archive, which the publication does not cover, and 2 are inductive types. With the published claim: 88 claims, 514 chunks. With Mathlib's longer list as well: 307 claims, 1,171 chunks, which still fit the smallest batch by their addresses. |
| D8, what is stored | (c) reads the leaf's line by offset, so it wants the leaf lines readable by range: the unpacked publication or a table of them. |
| DESIGN §7, the writer side | `quoderat mirror` can make every claim of a publication without calling `vlean open`: one `vlean inspect`, then lookups. `vlean verify` still checks each claim before it is recorded. |
| The hard rule on hashing | Kept. No digest is computed outside `vlean`. The tree file is a rearrangement of what `vlean inspect` printed, and a wrong digest in it yields a claim the verifier rejects. |
