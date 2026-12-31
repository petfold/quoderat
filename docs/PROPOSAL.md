# A verify-once store for machine-checkable claims on Swarm

Status: proposal, 2026-12-31. This is the larger idea. quoderat v0 ([DESIGN.md](DESIGN.md)) is its first slice, and nothing in v0 depends on the rest being built. Origin: a discussion between Peter Földiák and Claude, 12 to 31 December 2026. Sources are in [REFERENCES.md](REFERENCES.md).

Read the last section first. A survey made after this was written found that parts of the proposal already exist.

## The proposal

**The problem.** A growing share of valuable knowledge can be checked by machine: formal proofs, solver certificates, reproducible builds, test results, succinct proofs. A deterministic checker either accepts a claim with its witness or does not, so truth needs no authority. Distribution still does. When a Lean proof of the Riemann hypothesis was released on 20 November 2026, it travelled as an archive of some 17 million lines, served in fourteen parts from its author's website. Those who checked it published its SHA-256 among themselves. Within a day dozens of people had rebuilt it and reproduced the same export, which was then replayed through Lean's kernel and several independently written ones, and the Lean FRO and the Mathlib Initiative certified the statement and the proof. That is a hash, redundant re-execution and an attestation of meaning, assembled by hand. Every later reader must repeat the check or trust those who made it.

**The store.** Checkers, statements and witnesses live on Swarm, all content-addressed. A checked fact is identified by its checker and its statement, so alternative witnesses meet at one entry. The only thing recorded is that this checker accepts this statement with this witness. Such facts are objective and only accumulate, so they merge by union and need no consensus. A consumer chooses how to rely on one: run the checker, accept a succinct proof that it ran, or rely on independent attesters. For Lean the succinct route now exists. VLean proves all of Mathlib in under an hour on one GPU, and a claim of a few hundred kilobytes verifies in milliseconds. What it lacks is a place for publications to live and be found by root, which is what content-addressed storage provides.

**Money and meaning.** Only money needs a chain. Where a check is too costly to repeat and has no succinct proof, bonded attestations can settle on Gnosis, as factbond-style assertions whose single adjudication rung is re-execution. The same mechanism can price what no checker decides: whether a formal statement means what its author intends, and whether a checker is sound, by a bond that anyone exhibiting an accepted proof of falsehood can collect. The store itself certifies derivation and never meaning.

**The first step.** quoderat: VLean's publications on Swarm, with a resolver from a declaration's address to a claim the user verifies locally. Then a second kind of checker, to show that the store is general.

## The reasoning behind it, in brief

These points were worked out in the discussion and are recorded so they are not rediscovered.

- **Trusting Mathlib is not the alternative.** Nobody trusts Mathlib for truth; the kernel decides that. Mathlib is trusted for two other things: that its definitions mean what mathematicians think, and, for convenience, that its prebuilt binaries match the source. A hash touches only the second.
- **A hash gives identity, not validity.** But checking is deterministic, so a verdict is a pure function of checker, statement, witness and allowed axioms. That makes it safe to record once.
- **Identity belongs to the statement.** Lean is proof-irrelevant, so nothing downstream depends on which proof was used. Two proofs of one statement are two witnesses for one entry. VLean made the same choice independently.
- **Canonical form goes only so far.** Up to naming it is cheap. Up to computation it is impractical, and up to "essentially the same argument" it is an open problem. Equivalent statements are linked by storing the equivalence as a theorem, not by normalising. ontodag's semantically canonical names solve this on its own fragment.
- **No consensus is needed for truth.** Verdicts are objective and the set of accepted facts only grows. A blockchain in which every node re-runs every check is the most expensive design and needs an honest majority; re-execution on dispute needs one honest checker; a succinct proof needs none.
- **A proof is evidence, not an assertion.** This is factbond's own rule: nobody bonds what nobody can be wrong about. Bonds are for attestations of costly checks, for meaning, and for checker soundness.
- **The sister projects already hold pieces of this.** ontodag's `is_below` certificate and recordstore's trie proof are checkers with witnesses. loopmarket calls them one fabric with two consumers. factbond's cheapest rung is a proof checker. The general store is that fabric opened to any checker.
- **The lineage is old.** The QED Manifesto of 1994 proposed one machine-checked repository of mathematics. What has changed is that the checking can now be compressed into something that travels.

## What the general store would add to v0

1. A registry of checkers, each a deterministic program pinned by hash, with a stated step bound.
2. One envelope for witnesses, taken from ontodag's certificate envelope, with formats versioned by name.
3. Attestations as signed records for checks that have no succinct proof, in single-owner chunks keyed by attester and fact.
4. In factbond, a plan document: rung 0 accepts any registered checker, and the claim kinds that no checker settles.

None of this is scheduled. See ROADMAP.md, Phase 3.

## What already exists (added 2026-12-31)

A survey made the day this was written ([CONTEXT.md](CONTEXT.md)) changes how much of the proposal is new.

- **The record of checked results exists, in hosted form.** Palomar, incubated by ICARM and the Lean FRO, has registered some 4,700 Lean results since August 2026. QED, a month old, keeps its attestations in a signed append-only log, lets independent witnesses repeat a run, and finds a statement by a hash of its content. Both are the "rely on independent attesters" route of this proposal, already built, for Lean.
- **Identity by content exists** several times over. VLean's addresses and QED's statement hashes identify a statement. Ix's addresses identify a whole declaration, proof included.
- **The succinct route exists twice**: VLean and Ix.

What is left of the proposal is narrower, and clearer for it:

1. **Evidence that travels.** A registry's record says "we ran it". A succinct claim lets the reader check without running anything large and without trusting the registry. No registry carries such claims, and no succinct checker has a shared place for them. That is quoderat.
2. **Storage that no one party must keep running.** Palomar preserves sources as forks under one account, and notes that Mathlib's build cache is a mutable store. Content-addressed storage answers both.
3. **Money for what no checker decides**: meaning, and the soundness of a checker. Neither registry prices these. Palomar uses a language model's review for the first, and the Lean community answers the second with several independent kernels. A bond is a third answer, and remains factbond's to explore.

So the general store of this proposal should not be built as a rival registry. Its first step is to give the registries something to point at.

