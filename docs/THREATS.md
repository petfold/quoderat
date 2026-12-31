# Threats

What can go wrong, what stops it, and what is left over. The design's one defence is in DESIGN §2: nothing quoderat fetches is trusted, and the `vlean` verifier decides. Most entries below are ways that defence could be weakened by accident.

T1 to T3 are the ones Phase 1's gate tests directly. Add new entries at the end. Do not renumber.

---

## T1 — The index points a name at the wrong declaration
**How.** A malicious or mistaken index maps `riemannHypothesis` to the address of some other, easy theorem that has a valid claim.
**Effect if undefended.** The user sees "accepted" for a theorem they did not ask about.
**Defence.** The address has a provenance (DESIGN §6). With `--export` or `--module`, the address is computed from the user's statement and the claim must open that address. With provenance `index`, the report says so in its first line.
**Residual.** A user who looks things up by name and ignores the provenance line can be misled. The README demo must show the `computed` path, not the name-only path.

## T2 — A conditional claim passed off as a proof
**How.** A claim whose before root is not the empty tree, or that rests on trusted premises, verifies successfully. VLean reports `conditional` and the trust basis; a careless wrapper prints "accepted".
**Defence.** `accepted` is printed only for an unconditional acceptance as VLEAN §6 defines it. Anything else prints `accepted conditionally on <root>` and exits 1 unless `--allow-conditional` is given.
**Residual.** None, if the tests cover conditional and trusted-premise results. They must.

## T3 — Substituted or damaged files
**How.** A gateway, a cache or a bad index record supplies bytes other than those recorded.
**Defence.** Swarm references are derived from content. On top of that, length and SHA-256 are checked against the index record before use, and the verifier rejects a damaged claim anyway.
**Residual.** Denial of service only.

## T4 — Verifier mismatch
**How.** A claim was produced under one set of embedded keys and is checked with a binary built from another commit. It is rejected, and the user concludes the theorem failed.
**Defence.** Every record names the verifier build (D6). The resolver compares it with the local binary before verifying and says "wrong verifier build" instead of "rejected".
**Residual.** Until S1 finds how to read a binary's key pins, the comparison is by commit, which the user states.

## T5 — A soundness bug in VLean
**How.** The circuits, the proof system or the encoders accept something they should not. VLean is early research code and says to expect bugs. Its soundness argument excludes wire parsing and the correspondence between its Rust and Lean encoders.
**Effect.** A claim for a false statement verifies. quoderat would store and serve it like any other.
**Defence.** None inside quoderat, by design. The report names the verifier build so a later advisory can be matched to past results. Records are keyed by build, so claims made under a withdrawn build can be found and re-checked.
**Later.** An independent cross-check by kernel replay for chosen theorems, and in the general design a standing bond that anyone exhibiting an accepted claim of falsehood can collect (PROPOSAL.md).

## T6 — The statement does not mean what the reader thinks
**How.** A definition the statement mentions is subtly not the intended one. The address is right, the claim is valid, and the conclusion drawn from it is wrong.
**Defence.** None possible here. The report never says "true" or "proved". The README says what an address commits to and what it does not.
**Residual.** The whole of it. This is the limit every proof checker has.

## T7 — The bytes are gone
**How.** A postage batch expires, or nodes drop the chunks.
**Effect.** Claims and publications cannot be fetched. Nothing false is asserted.
**Defence.** Records carry SHA-256 and source URL, so a file obtained elsewhere can be recognised. Level-0 storage lets anyone holding a file re-upload it to the same reference. The owner tops up batches (D10).
**Residual.** Availability is best effort, and the README says so.

## T8 — Hostile input to the verifier
**How.** A crafted file exploits a parsing bug in `vlean`, which by its authors' statement is outside their soundness bound.
**Defence.** Size caps from the index record, a timeout, and no elevated privileges. Never run `vlean` on fetched files as root. Consider a sandbox for any long-running service.
**Residual.** A memory-safety bug in a Rust dependency is unlikely but not impossible.

## T9 — VLean's formats change
**How.** A new wire or hash version, new key pins, changed commands. Their README promises breaking changes.
**Effect.** Stored claims stop verifying under new binaries. Addresses change with the hash version.
**Defence.** Records carry `wire.version`, `hash_version` and the verifier build. Keys could gain a hash-version component if S4 shows it is cheap. `vlean.py` is the only module that knows the command line, and `wire.py` the only one that knows the format.
**Residual.** A re-mirror after each breaking change, until VLean stabilises.

## T10 — The index feed key is stolen
**How.** An attacker publishes a new index version.
**Effect.** The same as T1 and T3: wrong hints, wasted fetches.
**Defence.** The index was never trusted. Readers can pin an index root they have used before.
**Residual.** Denial of service until the owner publishes under a new key.

## T11 — Licence
**How.** VLean's files are mirrored publicly, or its code copied here, without permission.
**Defence.** D4 and the hard rule in CLAUDE.md. `.gitignore` excludes VLean's file types.

## T12 — References that cannot be reproduced
**How.** A file is uploaded at a redundancy level other than 0. Its reference then cannot be recomputed from the bytes, and two honest mirrors of one file disagree.
**Defence.** D7. The upload path names the level explicitly and checks the returned reference against `swarmfs.content_address`.

## T13 — Oversized or endless downloads
**How.** An index record names a huge object, or a gateway streams without end.
**Defence.** Read the header by range first. Cap every fetch at the recorded length. Refuse records above a configured ceiling without an explicit flag.

## T14 — What a reader reveals
**How.** Fetching a claim tells the serving node which theorem the reader is checking.
**Effect.** Minor for mathematics. It could matter for someone checking a claim about unreleased work.
**Defence.** None in v0. A reader who cares pulls the whole publication and opens locally.
