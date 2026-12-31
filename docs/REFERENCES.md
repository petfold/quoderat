# References

Read on or before 2026-12-31. Commit hashes say which state was read. The last section lists what a survey found and nobody here read closely.

## VLean and Leap

- Blog post, 2026-12-27: https://blog.zksecurity.xyz/posts/vlean/
- Repository, read at `5be3cca` (2026-12-30, still the head of `main` on 2026-12-31): https://github.com/zksecurity/vlean
  - `README.md` — goals, architecture, how to verify the examples, security statement
  - `DESIGN.md` — §5 statement and trust model, §6 content addressing, §7 accumulator, §10.10 command line, wire format, layers and openings, what verification establishes, §13 open items
  - `docs/gpu-proving.md` — the published examples: commits, timings, hardware, cost
  - `docs/hashing.md` — the hashing specification
  - `examples/mathlib/`, `examples/riemann-hypothesis/` — publications, the standalone claim, the challenge statement, the Comparator configuration
- Pull requests and issues there, as they stood on 2026-12-31:
  - vlean#99, merged on 2026-12-31 as `47a8e7a` — Apache-2.0 licence: https://github.com/zksecurity/vlean/pull/99
  - vlean#93, open — claims of format version 2, with the exact name in each opening: https://github.com/zksecurity/vlean/pull/93
  - vlean#94, open — a local index of a base, so a proof on Mathlib does not read all of it: https://github.com/zksecurity/vlean/pull/94
  - vlean#92, open — proving on top of a theorem that only a claim proves; the author's "server … light client" comment: https://github.com/zksecurity/vlean/pull/92
  - vlean#90, merged — verifying keys embedded in the binary; the verifier's timings: https://github.com/zksecurity/vlean/pull/90
  - vlean#97 (soundness under renaming), vlean#16 (a name reused through an indirect dependency), vlean#36 (axiom policy in the low-level API)
- Leap, the Lean toolchain that consumes claims (Apache-2.0): https://github.com/zksecurity/leap
  - design notes on the branch `vlean-main`: https://github.com/zksecurity/leap/tree/vlean-main/lab/ideas/vlean — `succinct.md`, `plan.md`, `lean-versions.md`
  - leap#1656 and leap#1657, open — the kernel takes a claim in place of a proof; a small file replaces a theorem's proof
  - leap#1669, a draft — `leap succinct prove --gpu HOST` proves on another machine: https://github.com/zksecurity/leap/pull/1669
- The compact formalisation the Riemann hypothesis example was built from: https://github.com/lsernau/grh-lean (published 2026-11-25, Apache-2.0). VLean's example pins a fork, https://github.com/gio54321/grh-lean, at `13a36bd2`.
- con-leche, the checker whose model of Lean terms VLean's soundness argument uses: https://github.com/leanprover/con-leche
- "PQAI #1: One hash to rule them all", Ethereum Foundation blog, 2026-11-24 — recommends Keccak-256 over Poseidon and Poseidon2 for Ethereum's own hash-based cryptography; neither full-round version is broken: https://blog.ethereum.org/2026/11/24/pqai-1

## Lean: checking and distribution

- lean4export, the export format VLean reads: https://github.com/leanprover/lean4export
- Comparator, the Lean FRO's judge for untrusted proofs, archived now that `lake comparator` ships with the toolchain: https://github.com/leanprover/comparator
- The Lean reference on validating proofs: https://lean-lang.org/doc/reference/latest/ValidatingProofs/
- The Lean FRO's roadmap for September 2026 to February 2027 — `lake check`, `lake check --paranoid`, Palomar: https://lean-lang.org/fro/roadmap/y4-1
- L. de Moura, "Postmortem for Kernel Soundness Bug #14576", 2026-08-01: https://leodemoura.github.io/blog/2026-8-1-postmortem-for-kernel-soundness-bug-14576/
- The Lean Kernel Arena: https://arena.lean-lang.org/
- Lean4Lean, a verified typechecker for Lean in Lean: https://arxiv.org/abs/2403.14064
- nanoda_lib, an independent kernel in Rust: https://github.com/ammkrn/nanoda_lib
- "Modernizing the mathlib cache infrastructure", Lean community blog, 2026-12-09: https://leanprover-community.github.io/blog/posts/modernizing-the-mathlib-cache-infrastructure/
- Mathlib's list of the hundred theorems, with the declaration that proves each (D16): https://github.com/leanprover-community/mathlib4/blob/master/docs/100.yaml — after Freek Wiedijk's list, https://www.cs.ru.nl/~freek/100/
- `formalization.yaml`, the Mathlib Initiative's file for the provenance of a formal proof: https://github.com/mathlib-initiative/formalization.yaml

## Registries of Lean-verified results

- Palomar: https://palomar-registry.org/ — `about` and `statement` pages; machine-readable data at https://data.palomar-registry.org, described in https://palomar-registry.org/llms.txt; policy at https://github.com/PalomarRegistry/PalomarPolicy. The counts in CONTEXT §2.1 were read from the data at its revision 4680.
- QED: https://qedsquare.com — repository https://github.com/stubbi/qed (Apache-2.0), `docs/verification.md` as of 2026-12-03 for its hashes, attestations, log and witnesses.

## Other short proofs for Lean

- Ix 0.5 "Archimedes", Argument, 2026-12-24: https://argument.xyz/blog/ix-0-5/ — repository https://github.com/argumentcomputer/ix, `docs/cli.md` for the store, the catalogues and `ix dev net`. Its figures are the vendor's.
- Ix's roadmap to 1.0, §6.3 on packaging and distribution: https://github.com/argumentcomputer/ix/blob/c160d10a6ef6959f48dbc7e68c3a400a0b361207/docs/roadmap-0.5-to-1.0.md
- The Mathlib proof kept in Ix's repository as a test fixture, with the sizes of the environment and manifest it was made from: https://github.com/argumentcomputer/ix/blob/c160d10a6ef6959f48dbc7e68c3a400a0b361207/Tests/Fixtures/Aggregate/mathlib-2026-09-03/PROVENANCE.md
- TruthLib, the pipeline that builds Ix's catalogue of libraries; `docs/pipeline.md` says where its artefacts go: https://github.com/argumentcomputer/TruthLib
- What a reader of Ix 0.5 needs, all at commit `c160d10`: `docs/quickstart.md` (the limit of `ix margin` in §7, the address compared with one's own compile in §3), `docs/claims.md` (which claims `ix verify` refuses), `docs/install.md` (memory and platform), the opening note of `Ix/Margin.lean` (an address needs the full constant record), and the README (the size of Mathlib's environment): https://github.com/argumentcomputer/ix/tree/c160d10a6ef6959f48dbc7e68c3a400a0b361207
- Where Ix's authors ask to be approached, a Zulip server first and issues second: https://github.com/argumentcomputer/ix/blob/c160d10a6ef6959f48dbc7e68c3a400a0b361207/CONTRIBUTING.md
- zkPi (Laufer, Ozdemir, Boneh), ePrint 2024/267, cited in VLean's design as prior art: https://eprint.iacr.org/2024/267

## Swarm side

- swarmfs: https://github.com/petfold/swarmfs — `put_blob`, `read_reference`, `content_address`, redundancy levels, `stamps`
- recordstore: https://github.com/petfold/recordstore — the store, `prove` and `verify_proof`, `swarm_store`, `local_first_store`
- Swarm documentation: https://docs.ethswarm.org/
- What the README and the issue for VLean say of Swarm, each read on 2026-12-31:
  - size of the network: https://swarmscan.io/ and `https://api.swarmscan.io/v1/network/stats`, which counted 5,215 nodes in 22 countries, 77% of them in Germany and Finland;
  - live since 2021: Bee 1.0.0 was released on 2021-06-21, https://github.com/ethersphere/bee/releases/tag/v1.0.0
  - replication within a neighbourhood: https://docs.ethswarm.org/docs/concepts/DISC/neighborhoods/
  - erasure coding, four levels that tolerate the loss of 1%, 5%, 10% and 50% of chunks: https://docs.ethswarm.org/docs/concepts/DISC/erasure-coding/
  - storage incentives, the game that pays postage fees to nodes that prove what they store: https://docs.ethswarm.org/docs/concepts/incentives/redistribution-game/
  - anyone may extend a batch: `topUp` in `src/PostageStamp.sol` checks no owner, where `increaseDepth` does; https://github.com/ethersphere/storage-incentives at commit `0c35210`
  - reading a byte range: `Accept-Ranges` and status 206 on downloads in the node's API description, `openapi/Swarm.yaml` in https://github.com/ethersphere/bee
  - the storage price: `GET /chainstate` on a node, field `currentPrice`, in PLUR per chunk per block
- For running a local Bee today: `../swarmblk/CLAUDE.md` and `../dappdata/docs/`
- Names that can point at Swarm content: ENS, https://docs.ens.domains/ (version 2 is the live registrar), and the Gwei Name Service, https://github.com/lucadonnoh/gwei-names

## The sister stack

- ontodag, `docs/CONTRACT.md` §7 — verifiability tiers, the certificate envelope, the two limits: https://github.com/petfold/ontodag/blob/HEAD/docs/CONTRACT.md
- factbond, `docs/INTEGRATION.md` §1 and §5 — the three answers to "why should I believe this?", and structural claims adjudicating for free: https://github.com/petfold/factbond/blob/HEAD/docs/INTEGRATION.md
- factbond, `docs/plans/mechanism-design.md` §4 — rung 0, the proof checker (F8): https://github.com/petfold/factbond/blob/HEAD/docs/plans/mechanism-design.md
- factbond, `docs/plans/ontodag-first.md` — a proof is evidence, not an assertion: https://github.com/petfold/factbond/blob/HEAD/docs/plans/ontodag-first.md
- loopmarket, `docs/plans/proof-fabric.md` — one fabric, two consumers: https://github.com/petfold/loopmarket/blob/HEAD/docs/plans/proof-fabric.md
- hansa, `README.md` — statement kinds and the dependency order of the stack: https://github.com/petfold/hansa/blob/HEAD/README.md

## The Riemann hypothesis release of November 2026

Used in PROPOSAL.md as the case study and in CONTEXT §2.3. Primary sources first.

- "Lean verification of the Riemann Hypothesis", joint statement of the Lean FRO and the Mathlib Initiative, 2026-11-21: https://leanprover-community.github.io/blog/posts/riemann-hypothesis/
- K. Buzzard, "…and the proof is checked in Lean", Xena Project, 2026-11-12 — the four criteria the statement follows: https://xenaproject.wordpress.com/2026/11/12/and-the-proof-is-checked-in-lean/
- A. Sutherland's record of the verification, with the times of each check and checker: https://math.mit.edu/~drew/grh/
- L. Alpöge's note released with the proof: https://alpo.ge/remark.pdf
- An independent verification account, with the archive's fourteen parts and its SHA-256: https://raw.githubusercontent.com/vincitamore/riemann-lean-account/main/README.md
- H. Fukui, "The Referee Was Right, and So Was Lean: Proof, Peer Review, and the Machine, 1665–2026", arXiv:2611.38553 — an essay, not refereed: https://arxiv.org/abs/2611.38553
- A. B. Hassanat, "The Riemann Proof Atlas: organising a distributed human audit of a Lean 4 development that targets Mathlib's Riemann hypothesis", arXiv:2612.08225 — about the later compact rewrite: https://arxiv.org/abs/2612.08225
- W. D. Banks, "The Alpöge–Claude proof of the Riemann hypothesis", arXiv:2612.09198 — an expository account of the rewrite: https://arxiv.org/abs/2612.09198
- Press report of the joint statement: https://thenextweb.com/news/lean-mathlib-certify-riemann-hypothesis-proof-alpoge-claude

## Background

- R. Boyer et al., "The QED Manifesto", in A. Bundy (ed.), *Automated Deduction — CADE-12*, LNAI 814, Springer, 1994, pp. 238–251.
- F. Wiedijk, "The QED Manifesto Revisited", in *From Insight to Proof: Festschrift in Honour of Andrzej Trybulec*, 2007, pp. 121–133.

## Found by a survey, not read closely

Listed so that the next reader need not search again. Each line is what the source appears to be, no more.

- Other attempts at short proofs of Lean checking: Yatima, https://github.com/argumentcomputer/yatima; pico-lean, https://github.com/brevis-network/pico-lean; lean-succinct, https://github.com/alongurny/lean-succinct; zk-nanoda, which by its own account stores proofs on Arweave, https://github.com/spaceresearchai/zk-nanoda
- The proof system under VLean: OpenVM 2.0 and SWIRL, https://axiom.xyz/blog/openvm-2; zkSecurity's audit of it, https://reports.zksecurity.xyz/reports/openvm/
- Platforms that accept Lean-checked work: zk.golf, https://blog.zksecurity.xyz/posts/zkgolf/; Yukon, https://www.yukon.org/
- Proof libraries on a blockchain: Proofgold, https://prfgld.github.io/; Qeditas, https://qeditas.org/
- Proof exchange and archives: OpenTheory, https://www.gilith.com/opentheory/; Logipedia, https://github.com/Deducteam/Logipedia; Metamath, https://us.metamath.org/; the Archive of Formal Proofs, https://www.isa-afp.org/
- Proofs that travel: proof-carrying code, https://people.eecs.berkeley.edu/~necula/pcc.html; proof-carrying data, https://projects.csail.mit.edu/pcd/; Pi Squared, https://pi2labs.org/papers/proof-of-proof-verifiable-computing
- Names from content: SWHID, https://www.swhid.org/; Nix content-addressed paths, https://github.com/NixOS/rfcs/blob/master/rfcs/0062-content-addressed-paths.md; Bazel remote caching, https://bazel.build/remote/caching
- Transparency logs: Certificate Transparency, https://www.rfc-editor.org/rfc/rfc6962; Go's checksum database, https://sum.golang.org/; Rekor, https://github.com/sigstore/rekor
- Dispute games: Truebit, https://arxiv.org/abs/1908.04756
- Solver certificates: DRAT-trim, https://www.cs.utexas.edu/~marijn/drat-trim/; LRAT, https://arxiv.org/abs/1612.02353; Alethe, https://verit.gitlabpages.uliege.be/alethe/specification.pdf
