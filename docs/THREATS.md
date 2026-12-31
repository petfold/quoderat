# Threats

What can go wrong, what stops it, and what is left over. The design's one defence is in DESIGN §2: nothing quoderat fetches is trusted, and the `vlean` verifier decides. Most entries below are ways that defence could be weakened by accident.

T1 to T3 are the ones Phase 1's gate tests directly. Add new entries at the end. Do not renumber.

---

## T1 — The index points a name at the wrong declaration
**How.** A malicious or mistaken index maps `riemannHypothesis` to the address of some other, easy theorem that has a valid claim. The easy way to do it needs no forgery at all: publish a library in which a theorem *named* `riemannHypothesis` states something trivial. Its name is genuine and its claim verifies. Only its address differs from the real one.
**Effect if undefended.** The user sees "accepted" for a theorem they did not ask about.
**Defence.** The address has a provenance (DESIGN §6). With a statement, `vlean comparator` derives the address from the user's own project and the claim must open that address. With provenance `index`, the report's `statement` line says that nothing ties the address to a statement.
**What does not help.** Claims of format version 2 (vlean#93) carry the exact name, checked against the address. That stops a mislabelled leaf. It does not stop a same-named theorem with another statement.
**Observed (S5, 2026-12-31).** With an index that gave another declaration for the name, and a statement given, `vlean comparator` rejected the claim. With the name alone, the verifier accepted the other declaration's claim, as it must. The report's first line then read `accepted`, that declaration's address, and the name the user had typed. The first line no longer carries a name that comes from the index alone (DESIGN §6).
**Residual.** A user who looks things up by name and ignores the `statement` line can be misled. The README demo must show the `computed` path, not the name-only path.

## T2 — A conditional claim passed off as a proof
**How.** A claim whose before root is not the empty tree, or that rests on trusted premises, is shown as "accepted".
**Defence.** Two layers. `vlean verify` rejects such a claim unless it is given `--initial`, and quoderat never passes that flag (D14). And `accepted` is printed only for an unconditional acceptance as VLEAN §6 defines it, read from the verifier's JSON.
**Residual.** None, if the tests cover a claim with another before root and a JSON result with a trusted basis. They must.

## T3 — Substituted or damaged files
**How.** A gateway, a cache or a bad index record supplies bytes other than those recorded.
**Defence.** Swarm references are derived from content, and through a gateway swarmfs can check every chunk against its address. On top of that, length and SHA-256 are checked against the index record before use, and the verifier rejects a damaged claim anyway. S3 measured the chunk check at 0.22 s a chunk, so claims are read plain and left to the other two checks. A claim composed from a tree file (DESIGN §8) has the verifier as its one check, and a rejection there is reported as bad index data, not as a rejected declaration.
**Residual.** Denial of service only.
**Observed (S5, 2026-12-31).** With the published claim on Swarm, a stand-in node that answered with one byte changed, one byte more or one byte fewer got `no result` each time: by the SHA-256, the size cap and the length. A record with another SHA-256 than the bytes Swarm returned got `no result` too. A damaged cache file was first used unchecked, which the run caught, and is now hashed like any fetched file.

## T4 — Verifier mismatch
**How.** A claim was produced under one set of embedded keys and is checked with a binary built from another commit. It is rejected, and the user concludes the theorem failed. This will be common: each Lean version that changes a pinned declaration has its own keys, and Lean 4.37 already does (VLEAN §10).
**Defence.** Every record names its keys (D6). The resolver compares them with the local binary before verifying and says `no result: verifier keys do not match` instead of `rejected`. A probe claim recorded with each set of keys tells a binary that has them from one that has not.
**Residual.** The binary does not say which keys it has: `vlean --version` prints `vlean 0.0.0`. Until upstream prints the pins, the name of a build rests on the commit the user states and on the probe.
**Observed (S1, 2026-12-31).** A binary built from before the last change of keys rejected the published claim with the same exit code and the same output as a damaged claim; only the reason on stderr differed. So the probe is also what sorts a rejection from a mismatch of keys (D6).

## T5 — A soundness bug in VLean
**How.** The circuits, the proof system or the encoders accept something they should not. VLean is early research code and says to expect bugs. Its soundness argument excludes wire parsing and the correspondence between its Rust and Lean encoders, and covers one proof tree from the empty root under the three standard axioms. Its authors track open gaps in public (VLEAN §8).
**Effect.** A claim for a false statement verifies. quoderat would store and serve it like any other.
**Defence.** None inside quoderat, by design. The report names the verifier and its keys so a later advisory can be matched to past results. Records are keyed by keys, so claims made under a withdrawn set can be found and re-checked.
**Keep in proportion.** When the Riemann hypothesis proof was certified in November 2026, it had passed Lean's kernel and several independently written ones, two of them with a proof of their own soundness. That habit has a reason: in July 2026 a proof of `False` passed Lean's kernel and, through an unrelated bug, a week-old build of the main independent kernel as well (lean4#14576). A VLean claim is one young checker with cryptographic assumptions, among them a hash, Poseidon2, that is younger and less studied than the standard ones. It is a cheap first answer, not a replacement for several kernels.
**An acceptance is only as good as its checker's version.** The record that a verifier with certain keys accepted a claim stays true after a defect is found in that verifier. What it is worth changes. So the catalogue's record for a set of keys can carry advisories, and the resolver prints one beside any acceptance made under those keys.
**Later.** An independent cross-check by kernel replay for chosen theorems, and in the general design a standing bond that anyone exhibiting an accepted claim of falsehood can collect (PROPOSAL.md).

## T6 — The statement does not mean what the reader thinks
**How.** A definition the statement mentions is subtly not the intended one. The address is right, the claim is valid, and the conclusion drawn from it is wrong.
**Defence.** None possible here. The report never says "true" or "proved". The README says what an address commits to and what it does not.
**Residual.** The whole of it. This is the limit every proof checker has, and the first of the four questions the Lean community asks of any formal proof (CONTEXT.md).

## T7 — The bytes are gone
**How.** A postage batch expires, or nodes drop the chunks.
**Effect.** Claims and publications cannot be fetched. Nothing false is asserted.
**Defence.** Records carry SHA-256 and other sources, so a file obtained elsewhere can be recognised. Level-0 storage lets anyone holding a file re-upload it to the same reference. The owner tops up batches (D10).
**Residual.** Availability is best effort, and the README says so.

## T8 — Hostile input to the verifier
**How.** A crafted file exploits a parsing bug in `vlean`, which by its authors' statement is outside their soundness bound. Their own review of vlean#93 found that a claim could make the reader do quadratic work before the proof is checked, and that a publication's label could make `open` search without bound. Both were fixed in that pull request, which shows the kind of bug to expect.
**Defence.** Size caps from the index record, a timeout, and no elevated privileges. Never run `vlean` on fetched files as root. Leap runs its verifier as a separate process that gives up files and network, with seccomp and Landlock, before it reads a claim. A long-running service should do the same, and the command-line tool should consider it.
**Residual.** A memory-safety bug in a Rust dependency is unlikely but not impossible.

## T9 — VLean's formats change
**How.** A new wire or hash version, new key pins, changed commands. Their README promises breaking changes, and three are in sight: claims of format version 2, which make today's claims unreadable to new binaries (vlean#93); new keys for Lean 4.37 and new rules for 4.38; and a proposal to take names out of addresses, which would change every address (vlean#97).
**Effect.** Stored claims stop verifying under new binaries. Addresses change with the hash version.
**Defence.** Records carry `wire.version`, `hash_version` and the keys, and index keys carry the hash version. Publications are the durable objects: a claim can be opened again from its publication without proving anything. `vlean.py` is the only module that knows the command line, and `wire.py` the only one that knows the format.
**Residual.** A re-mirror of claims after each breaking change, until VLean stabilises. Do not build ahead of what upstream has merged.

## T10 — The index feed key is stolen
**How.** An attacker publishes a new index version.
**Effect.** The same as T1 and T3: wrong hints, wasted fetches.
**Defence.** The index was never trusted. Readers can pin an index root they have used before.
**Residual.** Denial of service until the owner publishes under a new key.

## T11 — Licence
**How.** VLean's files are mirrored publicly, or its code copied here, without permission.
**Defence.** D4 and the hard rule in CLAUDE.md. `.gitignore` excludes VLean's file types. vlean#99 merged on 2026-12-31; the rule stands until Peter closes D4.

## T12 — References that cannot be reproduced
**How.** A file is uploaded at a redundancy level other than 0, or as a manifest instead of a bare blob. Its reference then cannot be recomputed from the bytes, and two honest mirrors of one file disagree.
**Defence.** D7. The upload path names the level explicitly, uses `put_blob`, and checks the returned reference against `swarmfs.content_address`.

## T13 — Oversized or endless downloads
**How.** An index record names a huge object, or a gateway streams without end.
**Defence.** Read the header by range first. Cap every fetch at the recorded length. Refuse records above a configured ceiling without an explicit flag.

## T14 — What a reader reveals
**How.** Fetching a claim tells the serving node which theorem the reader is checking.
**Effect.** Minor for mathematics. It could matter for someone checking a claim about unreleased work.
**Defence.** None in v0. A reader who cares pulls the whole publication and opens locally.

## T15 — A miss that looks like "not proved"
**How.** The user's build gives their statement another address than the publisher's build gave it: another Lean version, another toolchain, another Mathlib commit. The index has nothing under that address.
**Effect.** The user concludes that no proof exists, or that the published one is of something else. Upstream has met this already: one declaration under the Riemann hypothesis statement has another address in the published Mathlib proof than at the Mathlib tag (VLEAN §2).
**Defence.** Every publication record carries its `origin`. On a miss, the resolver looks the name up and prints both origins side by side (DESIGN §6). It never prints a miss as a verdict.
**Residual.** The `origin` is the publisher's word. Naming the definition that differs waits for the statement store of DESIGN §9.
**Observed (S1, 2026-12-31).** The example's own `Challenge.lean`, built under Lean 4.37.1 and Mathlib `v4.37.1`, has the address `301a57de…2416d6` and not the published `3ce705e0…fb3891d`. `vlean hash` gives no warning, and `vlean comparator` with the published claim answers `rejected`. So the stock tools show this miss as a rejection, and the resolver must look up the address before it runs the comparator.
**Observed (S2, 2026-12-31).** The two builds also meet under one root. The Riemann hypothesis publication was built at another Mathlib revision than its Mathlib base, and 1,114 display names are in both layers with another address in each. `vlean open` by such a name returns the top layer's leaf and does not mention the other. A lookup by name must show every address the name has.

## T16 — The statement's project is code
**How.** `quoderat check --module … --project DIR` has `vlean` build the project with Lake. A Lean build runs the project's build script and its metaprograms with the user's privileges, and VLean says it uses no sandbox for this.
**Effect.** Checking someone else's challenge project can run their code.
**Defence.** The intended use is the user's own statement in a project that depends on Mathlib and nothing unknown. The documentation says to treat any other project as code. `--export FILE` takes an export made elsewhere and builds nothing.
**Residual.** A user who points the tool at a stranger's project. The claim itself is inert data, and checking it by address runs nothing but the verifier.
