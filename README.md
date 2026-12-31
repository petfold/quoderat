# quoderat

Machine-checked proofs, retrievable by what they prove.

quoderat stores [VLean](https://github.com/zksecurity/vlean) publications and claims on [Ethereum Swarm](https://www.ethswarm.org/) and resolves a Lean declaration's address to a claim that you verify on your own machine with the `vlean` verifier. It is transport and index. It checks nothing itself, and nothing it returns has to be trusted.

**Status: pre-development (2026-12-31).** Planning documents only. There is no code, and nothing in the documents has been run. Start with [docs/DESIGN.md](docs/DESIGN.md) and [docs/CONTEXT.md](docs/CONTEXT.md). Working with Claude Code? Read [CLAUDE.md](CLAUDE.md) first.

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

Each fetches a claim of about 450 KB from Swarm. The first two run `vlean` on it and print what the verifier accepted: which address, under which axioms, from which root, with which verifier. Only the second ties that address to a statement you wrote.

## What it does not do

- It does not check proofs. `vlean` does.
- It does not say a theorem is true. It reports that a named verifier accepted a named address. Whether that address is the statement you care about is yours to establish, by computing the address from your own statement.
- It does not need trust in whoever runs the index or the storage. A wrong answer fails verification.
- It does not make VLean stronger than it is. VLean is early research code that rests on cryptographic assumptions. A claim is a cheap first answer. It does not replace the independent kernels that the Lean community runs over a proof that matters.

## Where it fits

VLean's authors are building claims into [Leap](https://github.com/zksecurity/leap), their Lean toolchain, so that a theorem can name a claim file in place of its proof. Their notes say that where users get Mathlib's proof is still open. quoderat is the fetching side of that: publications by root, claims by address, from storage that nobody has to run for you.

It is not a registry of results. [Palomar](https://palomar-registry.org/) and [QED](https://qedsquare.com) record what a theorem says, who proved it and that a hosted run checked it. quoderat carries the other kind of evidence: a file you check yourself in milliseconds. [docs/CONTEXT.md](docs/CONTEXT.md) has the details and the prior work.

## The name

*Quod erat*, "which was". Euclid's proofs end *quod erat demonstrandum*, "which was to be shown", and his constructions *quod erat faciendum*, "which was to be done". The store is for things already shown or already done, and the larger design ([docs/PROPOSAL.md](docs/PROPOSAL.md)) covers checked computations as well as proofs. The idea of one machine-checked repository of mathematics goes back to the QED Manifesto of 1994.

Others have drawn on the same phrase. This project is not connected with the QED registry at qedsquare.com, nor with the code-audit service at quoderat.io.

## Related

- [swarmfs](https://github.com/petfold/swarmfs) and [recordstore](https://github.com/petfold/recordstore) carry the bytes and the index.
- [ontodag](https://github.com/petfold/ontodag) and [factbond](https://github.com/petfold/factbond) meet this project later, in the general design: ontodag's certificates are another checker, and factbond prices what no checker can decide.

## Licence

BSD-3-Clause. See [LICENSE](LICENSE).
