# quoderat

Machine-checked proofs, retrievable by what they prove.

quoderat stores [VLean](https://github.com/zksecurity/vlean) publications and claims on [Ethereum Swarm](https://www.ethswarm.org/) and resolves a Lean declaration's address to a claim that you verify on your own machine with the `vlean` verifier. It is transport and index. It checks nothing itself, and nothing it returns has to be trusted.

**Status: Phase 1, begun on 2026-12-31. The tool exists and is tested. Its public index does not exist yet.** What has been run, on one laptop: the `vlean` verifier, built from VLean's source at `47a8e7a`, accepted a claim for each of 307 declarations, from the empty tree and under Lean's three standard axioms or fewer. They are VLean's published claim for `riemannHypothesis` and a claim for each declaration that Mathlib's lists of well-known theorems name and VLean's published Mathlib proof holds. quoderat made the claims with `vlean open`, recorded them in an index on local disk, found each by its address and handed it to the verifier. For one, the fundamental theorem of algebra, the address was computed from a statement written for the test, and `vlean comparator` accepted the claim against that statement. Controls for an index that lies, a conditional claim and substituted bytes all ended without an acceptance ([docs/results/phase1-2026-12-31.md](docs/results/phase1-2026-12-31.md)).

One file of VLean's is on Swarm: its published claim, at `bzz://5d8022cb0c46889e1ae13c94d56bbfa42eda29782379c252a8005f7533545371`, with VLean's licence and notice beside it. The other 306 claims and the index stay on that laptop until VLean's authors have said whether their files may be mirrored ([zksecurity/vlean#101](https://github.com/zksecurity/vlean/issues/101)).

An acceptance here is the `vlean` binary's, for one address, on that machine in that run. It is not a statement that a theorem is true ([docs/DESIGN.md](docs/DESIGN.md) §2). Phase 0, the experiments that came first, is summed up in [docs/results/phase0-2026-12-31.md](docs/results/phase0-2026-12-31.md). Start with [docs/DESIGN.md](docs/DESIGN.md) and [docs/CONTEXT.md](docs/CONTEXT.md). The read path is written down as a protocol in [docs/PROTOCOL.md](docs/PROTOCOL.md). Working with Claude Code? Read [CLAUDE.md](CLAUDE.md) first.

## Try it

You need Python 3.11 or later and a `vlean` binary built from [VLean's source](https://github.com/zksecurity/vlean) at `47a8e7a` or another commit with the same verifier keys. quoderat is not on PyPI yet.

```sh
pip install git+https://github.com/petfold/quoderat
export QUODERAT_VLEAN=/path/to/vlean/target/release/vlean

quoderat check address=3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d \
    --standard-axioms \
    --claim bzz://5d8022cb0c46889e1ae13c94d56bbfa42eda29782379c252a8005f7533545371 \
    --bee https://api.gateway.ethswarm.org
```

That fetches the one claim that is on Swarm through a public gateway, 446,898 bytes, and hands it to your verifier. On the laptop above it printed this in 2.2 s:

```
accepted     3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d
statement    none: address given by you
axioms       Classical.choice 060a036f…46c33bbc, Quot.sound 194c418f…2f7427c8, propext 76f1e97f…0b1e9bc4   (allowed: the standard three)
root         51d792b50e7ea6965e4851446fc3a3353d0885122e46706f6a58ce9d27f3f020, from the empty tree 4eb417df…2382ad07
verifier     vlean 47a8e7ae, keys 06617653cae39c22d6714e5bbeda75b37811c54cc6acead3c641b74635a5f476
claim        bzz://5d8022cb…33545371   446,898 bytes   sha256 8313b829…106debb2   (fetched from https://api.gateway.ethswarm.org by the reference you gave)
fetched      1 request, 446,898 bytes
```

Some digests are shortened here to fit the page; the command prints each in full. The second line matters as much as the first. The address was typed in, so nothing in this run ties it to a statement. In VLean's example project that address belongs to a theorem named `riemannHypothesis` whose statement is Mathlib's `RiemannHypothesis`, and the claim rests on a proof that VLean's authors published. To tie an address to a statement of your own, give the statement: `--module Challenge --project .` has `vlean` compute the address from your Lean project and compare the claim with it.

## What it is for

VLean turns a Lean library into a short cryptographic proof: all of Mathlib in under an hour on one GPU, and a claim of a few hundred kilobytes that verifies in milliseconds. To check one theorem today you still need the library's publication file, which for Mathlib is a 142 MB download from a Git LFS store, plus any base it builds on. And there is no way to ask whether anyone has already published a claim for the statement you care about.

quoderat puts those files where they can be found by root, and keeps an index from a declaration's address to a ready claim. The intended first use, in three forms:

```sh
# a quick look: the address comes from the index, and the report says so
quoderat check Complex.exists_root --standard-axioms

# the real check: the address is computed from your own statement
quoderat check Complex.exists_root --module Challenge --project . --standard-axioms

# for a Lean project that names a claim file in place of a proof
quoderat claim Complex.exists_root -o exists_root.vclaim
```

`Complex.exists_root` is Mathlib's name for the fundamental theorem of algebra, and [examples/exists-root](examples/exists-root) is the project with the statement. Each command fetches a claim of under 600 KB. The first two run `vlean` on it and print what the verifier accepted: which address, under which axioms, from which root, with which verifier. Only the second ties that address to a statement you wrote. All three work today against an index on local disk, and will work for everyone once the index is public.

On the laptop above, against the index on its own disk, the second command printed this in 16.6 s. The digests are shortened here; the command prints each in full:

```
accepted     00b18f3e…56b256aa   Complex.exists_root
statement    Complex.exists_root in module Challenge of the project in ., compared by vlean comparator
axioms       Classical.choice 060a036f…46c33bbc, Quot.sound 194c418f…2f7427c8, propext 76f1e97f…0b1e9bc4   (allowed: the standard three)
root         084ec02d…51875979, from the empty tree 4eb417df…2382ad07
verifier     vlean 47a8e7ae, keys 06617653…35a5f476
claim        bzz://0a00542c…bc2be23e   577,642 bytes   sha256 3f9354b7…17ba4ba9   (stored claim, fetched from the directory …)
fetched      13 requests, 604,611 bytes
```

Here the address on the first line was computed by `vlean` from the statement in `Challenge.lean`, and `vlean comparator` compared the claim with that statement. The root is that of VLean's published Mathlib proof. The reference on the `claim` line is the one those bytes will have on Swarm; the claim is not there yet.

For a declaration that has no stored claim, `quoderat pull ROOT` fetches the whole publication once, checked against the index's record of it, and the claim is then made on your machine with `vlean open`. For Mathlib that is a download of 142 MB and a quarter of a minute for each declaration.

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
- **Identical chunks are stored once.** Every claim opened from one publication carries the same proof, 99.6% of the file, so claims share nearly all their storage. Measured with stand-in bytes on the network (S3) and counted for the real claims offline: one claim from Mathlib's proof is 145 chunks, and 306 of them are 1,060.

Where each of these was read is in [docs/REFERENCES.md](docs/REFERENCES.md), under "Swarm side".

## The name

*Quod erat*, "which was". Euclid's proofs end *quod erat demonstrandum*, "which was to be shown", and his constructions *quod erat faciendum*, "which was to be done". The store is for things already shown or already done, and the larger design ([docs/PROPOSAL.md](docs/PROPOSAL.md)) covers checked computations as well as proofs. The idea of one machine-checked repository of mathematics goes back to the QED Manifesto of 1994.

Others have drawn on the same phrase. This project is not connected with the QED registry at qedsquare.com, nor with the code-audit service at quoderat.io.

## Related

- [swarmfs](https://github.com/petfold/swarmfs) and [recordstore](https://github.com/petfold/recordstore) carry the bytes and the index.
- [ontodag](https://github.com/petfold/ontodag) and [factbond](https://github.com/petfold/factbond) meet this project later, in the general design: ontodag's certificates are another checker, and factbond prices what no checker can decide.

## Licence

BSD-3-Clause. See [LICENSE](LICENSE).
