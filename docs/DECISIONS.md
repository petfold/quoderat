# Decision log

One entry per choice with lasting effect. Format: context, options, decision, consequences. A decision is **open** until Peter, or a spike result Peter has seen, closes it. **Proposed** means a recommendation is written down and awaits him. Code that embodies a decision names its D-number.

Add new entries at the end. Do not renumber.

---

## D0 — Scope: transport and index
**Status:** closed (strategy agreed with Peter, 2026-12-31)
**Decision.** quoderat stores, indexes and fetches. It proves nothing and verifies nothing. Every acceptance comes from the `vlean` verifier run on the user's machine.
**Consequences.** No prover, no hosted verifier, no service anyone must trust. The honest claim on the README is small, and stays small.

## D1 — Name
**Status:** closed (Peter, 2026-12-31)
**Decision.** `quoderat`: repository, package and command. *Quod erat*, "which was", common to *quod erat demonstrandum* for proofs and *quod erat faciendum* for constructions.
**Considered.** `qed` (taken on PyPI and crates.io, too generic to search), `itfollows`, `checksout`, `checkstore`, `fairwitness`, `resjudicata`, `steelyard`.
**Consequences.** Free on PyPI and crates.io on 2026-12-31; claim it early. One prior use found: a long-running personal tech blog of the same name, not software.

## D2 — A project of its own
**Status:** closed by starting this repository (2026-12-31); recommended in the discussion of 2026-12-12
**Context.** The idea grew out of factbond's cheapest adjudication rung, a proof checker.
**Decision.** A separate repository beside ontodag, on recordstore. It imports neither factbond nor loopmarket nor hansa, and they do not import it.
**Why.** The sister stack composes in one direction, with bonds beside the data and never in it. factbond's own rule is that a proof is evidence and not an assertion, and that nobody bonds what nobody can be wrong about. A store of checked witnesses is that kind of evidence.
**Consequences.** factbond's side is a plan document there, later (Phase 3).

## D3 — Licence of this repository
**Status:** proposed
**Options.** (a) BSD-3-Clause, as recordstore, swarmfs, ontodag, factbond, hansa, swarmblk and dappdata; (b) something else.
**Recommendation.** (a). Add `LICENSE` when Peter confirms.

## D4 — VLean has no licence
**Status:** open (waiting on the VLean issue; link: …)
**Context.** At `5be3cca` their repository has no licence file and no `license` field in its Cargo manifests. Without a grant, redistribution and modification are not clearly permitted. This is not legal advice; asking them settles it.
**Decision until answered.** No VLean source or artefacts in this repository. Nothing of theirs on a public network. `vlean` is an external binary each user builds from their checkout. Spikes run on a local Bee.
**Closes when.** They add a licence, or give written permission to mirror the published examples, or Peter decides the project stays a local demo.
**Consequences.** Phase 1's public mirror waits on this. Test fixtures are files we write by hand in the documented format.

## D5 — Stack
**Status:** proposed
**Options.** (a) Python, wrapping the `vlean` binary; (b) Rust, linking VLean's verifier crate; (c) a browser client.
**Recommendation.** (a). swarmfs and recordstore are Python, the work is glue, and D4 rules out linking their crates for now. (b) becomes interesting only if the verifier should run in a browser or a service.

## D6 — How a verifier build is named
**Status:** open (S1)
**Context.** Claims verify only under a binary with matching embedded keys. The published examples name a commit and a pull request for their key pins.
**Options.** (a) the VLean commit alone; (b) a digest of the key pins, if the binary reports one; (c) both.
**Leaning.** (c), with the commit as the fallback if S1 finds no way to read the pins.
**Consequences.** Every index record carries this identifier. The resolver refuses to report an acceptance without one.

## D7 — Redundancy level for stored files
**Status:** proposed (S3 confirms)
**Context.** With erasure coding, a Swarm reference depends on parity the node generates and cannot be computed offline. swarmfs writes at level 2 by default.
**Recommendation.** Level 0 for everything quoderat stores. The reference is then a function of the bytes, and `swarmfs.content_address` reproduces it without a node.
**Cost.** No erasure-coded redundancy. If S3 or later use shows retrieval failures, add a second, coded copy under its own reference and keep the level-0 one as the canonical name.

## D8 — What is stored, and the index schema
**Status:** open (S2, S3, S4)
**Questions.** Is a publication stored compressed as upstream published it, uncompressed, or both? One record per declaration, or names folded in? Is the listing of every declaration worth its size, or should the index hold only publications and cached claims at first?
**Starting point.** DESIGN §4 and §5.

## D9 — Opening without the library
**Status:** open (S6)
**Options.** (a) an opening table we build with the stock tool; (b) a hook in VLean; (c) neither, and uncached theorems cost a publication download.
**Decides.** The content of Phase 2.

## D10 — The public mirror
**Status:** open (Peter; needs D4 and S3's price table)
**Questions.** Who pays the postage, for how long, from which batch, and under whose feed key the index is published.
**Rule meanwhile.** Ask before any spend or mainnet upload.

## D11 — VLean's address is the identifier for Lean statements
**Status:** proposed
**Decision.** quoderat does not define its own hash for Lean statements. The index is keyed by VLean's address as the `vlean` binary computes it.
**Why.** It already has the properties wanted: a theorem's address leaves out the proof, and it commits to everything the statement mentions.
**Costs.** It binds us to their hash version (6 at writing), and names are part of the address, so renamed duplicates stay distinct. Both are accepted for v0.

## D12 — The general store waits
**Status:** closed (strategy agreed with Peter, 2026-12-31)
**Decision.** Checker registry, envelope, other checkers and the factbond coupling are Phase 3 and are not designed in detail now.
**Provision.** Index keys are namespaced by checker from the first version (DESIGN §5).

## D13 — Relationship with VLean upstream
**Status:** open (issue: …)
**Plan.** File the issue now, with the licence question and a description of what we intend. Come back with a demo after Phase 1. Ask then for the one small change that would help: resolving a base by root through an external command.
**Stops the project.** VLean shipping its own registry that covers the same ground.
