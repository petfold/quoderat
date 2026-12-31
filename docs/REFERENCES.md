# References

Read on or before 2026-12-31. Commit hashes say which state was read.

## VLean

- Blog post, 2026-12-27: https://blog.zksecurity.xyz/posts/vlean/
- Repository, read at `5be3cca` (2026-12-30): https://github.com/zksecurity/vlean
  - `README.md` — goals, architecture, how to verify the examples, security statement
  - `DESIGN.md` — §5 statement and trust model, §6 content addressing, §7 accumulator, §10.10 command line, wire format, layers and openings
  - `docs/gpu-proving.md` — the published examples: commits, timings, hardware, cost
  - `docs/hashing.md` — the hashing specification
  - `examples/mathlib/`, `examples/riemann-hypothesis/` — publications, the standalone claim, the challenge statement
- The compact formalisation the Riemann hypothesis example was built from: https://github.com/gio54321/grh-lean

## Lean tooling

- lean4export, the export format VLean reads: https://github.com/leanprover/lean4export
- Comparator, the Lean FRO's judge for untrusted proofs: https://github.com/leanprover/comparator
- The Lean reference on validating proofs: https://lean-lang.org/doc/reference/latest/ValidatingProofs/
- Lean4Lean, a verified typechecker for Lean in Lean: https://arxiv.org/abs/2403.14064
- nanoda_lib, an independent kernel in Rust: https://github.com/ammkrn/nanoda_lib
- zkPi (Laufer, Ozdemir, Boneh), ePrint 2024/267, cited in VLean's design as prior art

## Swarm side

- swarmfs: https://github.com/petfold/swarmfs — uploads, `content_address`, redundancy levels, stamps
- recordstore: https://github.com/petfold/recordstore — the store, `prove` and `verify_proof`, `swarm_store`, `local_first_store`
- Swarm documentation: https://docs.ethswarm.org/
- For running a local Bee today: `../swarmblk/CLAUDE.md` and `../dappdata/docs/`

## The sister stack

- ontodag, `docs/CONTRACT.md` §7 — verifiability tiers, the certificate envelope, the two limits: https://github.com/petfold/ontodag/blob/HEAD/docs/CONTRACT.md
- factbond, `docs/INTEGRATION.md` §1 and §5 — the three answers to "why should I believe this?", and structural claims adjudicating for free: https://github.com/petfold/factbond/blob/HEAD/docs/INTEGRATION.md
- factbond, `docs/plans/mechanism-design.md` §4 — rung 0, the proof checker (F8): https://github.com/petfold/factbond/blob/HEAD/docs/plans/mechanism-design.md
- factbond, `docs/plans/ontodag-first.md` — a proof is evidence, not an assertion: https://github.com/petfold/factbond/blob/HEAD/docs/plans/ontodag-first.md
- loopmarket, `docs/plans/proof-fabric.md` — one fabric, two consumers: https://github.com/petfold/loopmarket/blob/HEAD/docs/plans/proof-fabric.md
- hansa, `README.md` — statement kinds and the dependency order of the stack: https://github.com/petfold/hansa/blob/HEAD/README.md

## The Riemann hypothesis release of November 2026

Used in PROPOSAL.md as the case study. These are the accounts the summary there was drawn from.

- "The Referee Was Right, and So Was Lean: Proof, Peer Review, and the Machine, 1665–2026", arXiv:2611.38553 — the release, the rebuilds, the independent kernel, the joint statement: https://arxiv.org/pdf/2611.38553
- "The Riemann Proof Atlas", arXiv:2612.08225 — sizes of the original archive and of the later rewrite: https://arxiv.org/pdf/2612.08225
- W. D. Banks, "The Alpöge–Claude proof of the Riemann hypothesis", arXiv:2612.09198 — an expository account: https://arxiv.org/pdf/2612.09198
- An independent verification account, with the archive's parts and SHA-256: https://raw.githubusercontent.com/vincitamore/riemann-lean-account/main/README.md
- Press report of the joint statement: https://thenextweb.com/news/lean-mathlib-certify-riemann-hypothesis-proof-alpoge-claude

## Background

- "The QED Manifesto", in A. Bundy (ed.), *Automated Deduction — CADE-12*, LNAI 814, Springer, 1994.
- F. Wiedijk, "The QED Manifesto Revisited", 2007.
