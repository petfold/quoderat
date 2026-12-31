# quoderat

Machine-checked proofs, retrievable by what they prove.

quoderat stores [VLean](https://github.com/zksecurity/vlean) publications and claims on [Ethereum Swarm](https://www.ethswarm.org/) and resolves a Lean declaration's address to a claim that you verify on your own machine with the `vlean` verifier. It is transport and index. It checks nothing itself, and nothing it returns has to be trusted.

**Status: Phase 0, begun on 2026-12-31.** There is no quoderat yet, only planning documents and throwaway spikes. What has been run so far, on one laptop: VLean's verifier, built from its source at `47a8e7a`, accepted VLean's published claim for the declaration `riemannHypothesis` of its example project, from the empty tree and under the three standard axioms; it rejected 28 altered copies of that claim; and `vlean comparator` accepted the claim against the example's Lean statement ([spikes/s1/RESULTS.md](spikes/s1/RESULTS.md)). `vlean open` made claims from VLean's published Mathlib publication, 14 seconds for one declaration, and the same verifier accepted them ([spikes/s2/RESULTS.md](spikes/s2/RESULTS.md)). Claims assembled without `vlean open`, by copying, by padding and by composing from the digests `vlean inspect` prints, were accepted too ([spikes/s6/RESULTS.md](spikes/s6/RESULTS.md)). A throwaway resolver found claims through an index on local disk and had the verifier check them ([spikes/s5/RESULTS.md](spikes/s5/RESULTS.md)). One of VLean's files is on Swarm: that published claim, at `bzz://5d8022cb0c46889e1ae13c94d56bbfa42eda29782379c252a8005f7533545371`, with VLean's licence and notice beside it. Fetched back through a public gateway, it was accepted by the same verifier, by address and against the example's Lean statement. Everything else stored on Swarm so far is stand-in bytes, to measure the round trip and the index ([spikes/s3/RESULTS.md](spikes/s3/RESULTS.md), [spikes/s4/RESULTS.md](spikes/s4/RESULTS.md)). The whole of Phase 0 is summed up in [docs/results/phase0-2026-12-31.md](docs/results/phase0-2026-12-31.md). Start with [docs/DESIGN.md](docs/DESIGN.md) and [docs/CONTEXT.md](docs/CONTEXT.md). Working with Claude Code? Read [CLAUDE.md](CLAUDE.md) first.

## What it is for

VLean turns a Lean library into a short cryptographic proof: all of Mathlib in under an hour on one GPU, and a claim of a few hundred kilobytes that verifies in milliseconds. To check one theorem today you still need the library's publication file, which for Mathlib is a 142 MB download from a Git LFS store, plus any base it builds on. And there is no way to ask whether anyone has already published a claim for the statement you care about.

quoderat puts those files where they can be found by root, and keeps an index from a declaration's address to a ready claim. The intended first use, in three forms:

```sh
# a quick look: the address comes from the index, and the report says so
quoderat check irrational_sqrt_two --standard-axioms

# the real check: the address is computed from your own statement
quoderat check irrational_sqrt_two --module Challenge --project . --standard-axioms

# for a Lean project that names a claim file in place of a proof
quoderat claim irrational_sqrt_two -o sqrt2.vclaim
```

Each fetches a claim of under 600 KB from Swarm. The first two run `vlean` on it and print what the verifier accepted: which address, under which axioms, from which root, with which verifier. Only the second ties that address to a statement you wrote.

## What it does not do

- It does not check proofs. `vlean` does.
- It does not say a theorem is true. It reports that a named verifier accepted a named address. Whether that address is the statement you care about is yours to establish, by computing the address from your own statement.
- It does not need trust in whoever runs the index or the storage. A wrong answer fails verification.
- It does not make VLean stronger than it is. VLean is early research code that rests on cryptographic assumptions. A claim is a cheap first answer. It does not replace the independent kernels that the Lean community runs over a proof that matters.

## Where it fits

VLean's authors are building claims into [Leap](https://github.com/zksecurity/leap), their Lean toolchain, so that a theorem can name a claim file in place of its proof. Their notes say that where users get Mathlib's proof is still open. quoderat is the fetching side of that: publications by root, claims by address, from storage that nobody has to run for you.

It is not a registry of results. [Palomar](https://palomar-registry.org/) and [QED](https://qedsquare.com) record what a theorem says, who proved it and that a hosted run checked it. quoderat carries the other kind of evidence: a file you check yourself in milliseconds. [docs/CONTEXT.md](docs/CONTEXT.md) has the details and the prior work.

## Why Swarm

[Swarm](https://www.ethswarm.org/) is a peer-to-peer storage network, live since 2021, with more than 5,000 nodes at the end of 2026 and no operator in the middle.

- **Nobody has to host the files.** Storage is paid for in advance and the uploader can then go offline. It is incentivised: the fees go to the nodes that prove, in a recurring on-chain game, that they still hold their share of the data.
- **It is permissionless.** Anyone can run a node and anyone can publish. No single party can alter a file or take it down, and anyone can extend the storage of a file they depend on, not only its uploader.
- **It is redundant.** Every chunk is replicated across the nodes nearest its address, and a file can be uploaded with erasure coding on top. quoderat stores its files without that coding, so that a reference depends on the bytes alone and anyone who holds a file can put it back under the same reference ([D7](docs/DECISIONS.md)). A coded copy is for a file that could not be made again.
- **A reference is the Merkle root of a file's chunks.** The bytes cannot be swapped under it, and any byte range can be fetched and checked without the rest. The design relies on that to open one theorem without downloading a library.
- **Identical chunks are stored once.** Every claim opened from one publication carries the same proof, 99.6% of the file, so claims should share nearly all their storage. Not yet measured: spikes S3 and S6 do that.

Where each of these was read is in [docs/REFERENCES.md](docs/REFERENCES.md), under "Swarm side".

## The name

*Quod erat*, "which was". Euclid's proofs end *quod erat demonstrandum*, "which was to be shown", and his constructions *quod erat faciendum*, "which was to be done". The store is for things already shown or already done, and the larger design ([docs/PROPOSAL.md](docs/PROPOSAL.md)) covers checked computations as well as proofs. The idea of one machine-checked repository of mathematics goes back to the QED Manifesto of 1994.

Others have drawn on the same phrase. This project is not connected with the QED registry at qedsquare.com, nor with the code-audit service at quoderat.io.

## Related

- [swarmfs](https://github.com/petfold/swarmfs) and [recordstore](https://github.com/petfold/recordstore) carry the bytes and the index.
- [ontodag](https://github.com/petfold/ontodag) and [factbond](https://github.com/petfold/factbond) meet this project later, in the general design: ontodag's certificates are another checker, and factbond prices what no checker can decide.

## Licence

BSD-3-Clause. See [LICENSE](LICENSE).
