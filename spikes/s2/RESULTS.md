# S2 — Anatomy of a publication: results

Run on 2026-12-31, between 12:43 and 13:35 UTC. Everything here was **run** on the machine below unless a line says it was read.

## Setting

| | |
|---|---|
| Machine | Intel Core i7-6700HQ, 4 cores and 8 threads, 14 GiB RAM, 4 GiB swap, ext4 on a SATA SSD |
| OS | Ubuntu 26.04.1 LTS, Linux 7.0.0-56 |
| vlean | `47a8e7ae6b3e16724cedfbb5407c5fa7fe36cf96`, the binary S1 built, with keys file `06617653…f476` |
| swarmfs | 0.16.0 at `8056ad2`, for chunk arithmetic and offline splitting only |
| recordstore, Bee | not used in this spike |
| Git LFS | 3.7.1 |

Upstream at 13:03 UTC: `main` is still `47a8e7a`, our issue has no answer, and pull requests 92, 93, 94 and 100 are open and unchanged. Times for `vlean open` are at `main` only. vlean#94 would change them and has not merged.

Memory is the maximum resident set size of the process, in binary units. File sizes are in bytes. Chunk counts are what Bee stamps for one file at redundancy level 0, from `swarmfs.stamps`. Timed runs had nothing else running and the file already in the page cache.

VLean's files stayed in its checkout. Claims and `inspect` output are under `~/.local/share/quoderat/spikes/s2/`, and the listings under `spikes/s2/data/`, which git ignores (D4).

## 1. The files

```
cd ../vlean
git lfs pull --include="examples/mathlib/Mathlib.vlean.gz"     # 1 min 45 s
gunzip -k examples/mathlib/Mathlib.vlean.gz                    # 40 s
tar -xzf examples/riemann-hypothesis/riemannHypothesis.vlean.tar.gz -C examples/riemann-hypothesis
```

| File | Bytes | Chunks | SHA-256 |
|---|---|---|---|
| `Mathlib.vlean.gz` | 142,295,658 | 35,017 | `d10b24a9…05d9`, as VLEAN §7 |
| `Mathlib.vlean` | 374,578,817 | 92,172 | `824c86f3…ec60`, as VLEAN §7 |
| `riemannHypothesis.vlean.tar.gz` | 7,298,774 | 1,797 | |
| `riemannHypothesis.vlean` | 19,257,085 | 4,740 | `86ce4a390b08d61ab0f26b333466133fec4d5d3cf21f42723446c5900568a253` |

DESIGN §8 guessed 400 MB for the uncompressed Mathlib publication. It is 375 MB, 2.6 times the compressed file.

## 2. What is in Mathlib's publication

`python3 spikes/s2/anatomy.py ../vlean/examples/mathlib/Mathlib.vlean --listing spikes/s2/data/mathlib-listing.jsonl`, one pass, 18 s.

| Record | Lines | Bytes | Share of the file |
|---|---|---|---|
| `leaf` | 739,452 | 364,391,033 | 97.28% |
| `node` | 739,451 | 9,612,863 | 2.57% |
| `proof` | 1 | 573,546 | 0.15% |
| `set` | 9 | 1,142 | |
| `header` | 1 | 233 | |

1,478,914 lines. No `base` and no `empty` record: the tree starts from the empty tree and every subtree holds declarations.

- **The file is its leaves.** A `node` line is 13 bytes and carries nothing but its place in the order. No digest of any node is in the file. The digests come from `vlean inspect` (step 7).
- **The proof line is 573,546 bytes**, 430,122 once decoded. That is larger than the proof line of the joined publication, 445,314 bytes, which the published claim carries. Proof size does not grow with what is proven.
- **Leaf lines**: median 461 bytes, mean 493, 99% under 646, longest 4,739. A leaf line holds the display name, the address, the info digest, two preimages and a set number.
- **Display names**: median 36 bytes, mean 43.0, longest 245, all together 31,805,186 bytes. S0's guess of a 50-byte name row is too small.
- **Depth**, which is the number of steps in a leaf's path:

| Depth | 9–15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 |
|---|---|---|---|---|---|---|---|---|
| Leaves | 1,918 | 4,606 | 14,894 | 39,174 | 138,124 | 143,616 | 245,568 | 151,552 |

The mean is 20.3 and the median 21. The tree is not balanced and not a function of the leaf count: the root's left subtree holds 584,497 leaves and its right 154,955.

## 3. The listing

`spikes/s2/data/mathlib-listing.jsonl` has one line per leaf: leaf number, byte offset and length of its line in the publication, display name, address, info digest, set number, depth, and its place in the tree as a string of `L` and `R`. It is 215,854,471 bytes as JSON. The sets are beside it, with their axiom addresses.

- 739,452 leaves, 739,452 distinct display names, 739,452 distinct addresses.
- No name has two addresses. No address has two cores. In this publication a name finds one leaf.
- Nine axiom sets over four axiom addresses, which are the four of [docs/axioms.md](../../docs/axioms.md):

| Set | Axioms | Leaves |
|---|---|---|
| 0 | none | 137,050 |
| 1 | `propext` | 69,798 |
| 2 | `Quot.sound` | 9,281 |
| 3 | `Quot.sound`, `propext` | 79,297 |
| 4 | `Classical.choice` | 1,990 |
| 5 | all three | 440,720 |
| 6 | `Classical.choice`, `propext` | 845 |
| 7 | `Classical.choice`, `Quot.sound` | 470 |
| 8 | `sorryAx` | 1 |

The one leaf of set 8 is `sorryAx` itself. No other leaf rests on it.

- The first number of a leaf's first preimage sorts the leaves into kinds. The names are ours, from looking up known declarations:

| First numbers | Leaves | What they are, by example |
|---|---|---|
| 50, 66 | 524,817 | theorems: `Nat.add_comm` |
| 49, 65 | 187,318 | definitions: `Nat.add`, `riemannZeta` |
| 54, 69 | 10,007 | constructors: `Nat.succ`, `LE.mk` |
| 54, 70 | 7,284 | recursors: `Nat.rec` |
| 54, 68 | 7,163 | inductive types: `Nat`, `LE` |
| 51, 67 | 2,855 | not identified; one is `Lean.Elab.Do.DoOps.toDoOpsRef` |
| 56, 72 | 4 | `Quot`, `Quot.mk`, `Quot.lift`, `Quot.ind` |
| 48, 64 | 4 | the axioms `propext`, `Quot.sound`, `Classical.choice`, `sorryAx` |

## 4. Opening

`python3 spikes/s2/opening.py ../vlean/examples/mathlib/Mathlib.vlean spikes/s2/data/mathlib-listing.jsonl --counts 1 10 100 1000 10000` draws leaves at random from the listing (seed 20261231) and runs `vlean open Mathlib.vlean address=… -o … --json` once for each count.

| Selectors | Wall time, s | Peak memory, MiB | Claim, bytes | Claim, chunks | Bytes an opening |
|---|---|---|---|---|---|
| 1 | 14.4 | 659 | 575,911 | 144 | 1,907 |
| 10 | 14.1 | 659 | 592,932 | 148 | 1,864 |
| 100 | 15.2 | 659 | 764,389 | 190 | 1,898 |
| 1,000 | 27.4 | 661 | 2,469,379 | 609 | 1,895 |
| 10,000 | 139.1 | 675 | 19,543,164 | 4,811 | 1,897 |

- **One theorem costs 14 s and 659 MiB** on this laptop, with the 375 MB file on disk. The time is the reading and hashing of the whole publication.
- **Each further selector costs 12.5 ms and about 1,900 bytes.** All of Mathlib in batches of 10,000 would take about three hours here. That is an extrapolation.
- A selector by display name takes the same 14.3 s and writes the same bytes as the selector by address. Two runs give the same file, SHA-256 `5bec7657…b5cb`.
- The openings come out in the order asked, with the addresses asked.

**The opened claims verify.** `vlean verify` on each of the five claims, asking for one address and allowing the three standard axioms, exited 0 with `"result":"accepted"`, `conditional` false and `initial.basis` `empty`, from the empty tree to Mathlib's root `084ec02d…5979`. It took 0.03 s for one opening and 0.99 s for 10,000. `proven` lists every opening in the claim, whichever addresses were asked for.

**Inductive types need more.** Of the 1,000 sampled openings, 36 are inductive types, constructors or recursors. Asking the verifier for any of them fails:

```
requested inductive member address requires --export        # exit 1, {"result":"rejected"}
```

With the other 964 addresses asked for together, the claim is accepted. So a claim alone cannot confirm these kinds: the verifier wants the user's Lean export as well, with `--export`, which was not tried here. They are 24,454 of Mathlib's leaves, 3.3%. VLEAN §5 had the rule from reading. Here it is seen and counted.

## 5. One claim, taken apart

The claim for `ValuationSubring.add_mem`, 575,911 bytes:

| Line | Bytes | Share |
|---|---|---|
| header | 227 | |
| set | 231 | |
| opening, 21 steps | 1,907 | 0.33% |
| proof | 573,546 | 99.59% |

- The proof line is the publication's, byte for byte.
- The set is the publication's set with its number changed: set 5 there, set 0 here.
- **The opening is the leaf's line without the name, with the path added.** Each step is 71 bytes. That rule gives the exact length of all 11,111 openings made in step 4. Summed over every leaf it gives form (b) of DESIGN §8: 1,402,435,331 bytes, 1,897 a declaration.
- Path lengths in the claims equal the depths the listing worked out from the order of the lines, for all 11,111.

## 6. Two layers

The Riemann hypothesis publication is 19,257,085 bytes: a header, one `base` record naming Mathlib's root, 8 sets, 38,906 leaves and the proof line of 445,314 bytes. Its leaves sit 9 to 17 steps below its root, and Mathlib's whole tree is the root's left child.

| Command | Result |
|---|---|
| `vlean open riemannHypothesis.vlean riemannZeta --base Mathlib.vlean -o …` | exit 0, 14.6 s, 694 MiB; a claim of 447,742 bytes with a path of 20 steps: the 19 inside Mathlib's tree and one more |
| the same without `--base` | exit 1 in 0.7 s: `unresolved base 084ec02d…5979; supply --base FILE` |
| `vlean open riemannHypothesis.vlean riemannHypothesis -o …` | exit 0, 0.75 s, 40 MiB, no base needed; **byte for byte the published claim** |
| `vlean inspect riemannHypothesis.vlean` | needs `--base` as well; with it, 34.9 s and 1.21 GiB |

- A declaration of the top layer opens in under a second from a 19 MB file. A declaration of the base needs the base.
- **A Mathlib declaration has a claim under either root.** `riemannZeta` opened from the joined publication was accepted by the verifier, from the empty tree to `51d792b5…f020`. Its proof line is the smaller one, 445,314 bytes, so that claim is 128 KB smaller than the one from Mathlib's own publication.
- **One name, two addresses, under one root.** 1,114 display names are in both layers, every one with another address in each. The other 37,792 names of the top layer are not in Mathlib's layer. `ENNReal.exists_mem_Ico_zpow` is `77b00bdd…` in Mathlib's layer and `29928579…` in the top layer. `vlean open` by that name returns the top layer's leaf and says nothing of the other. By address, either opens.

So a name is a hint even inside one publication, and a table of names must hold several addresses for a name.

## 7. The digest tree

| Command | Wall time | Peak memory | Output |
|---|---|---|---|
| `vlean inspect Mathlib.vlean --depth 2 --json` | 32.0 s | 1.17 GiB | 1,815 bytes, 7 nodes |
| `vlean inspect Mathlib.vlean --json` | 32.9 s | 1.17 GiB | 370,355,746 bytes, 1,478,903 nodes |

`--depth` shortens the output, not the work. Each node has its place (`.` for the root, then `L` and `R`), its digest, the number of declarations under it, its height, and the first and last display name under it. A leaf has no address there, so a leaf is found by its place.

`python3 spikes/s2/tree.py INSPECT.json spikes/s2/data/mathlib-listing.jsonl --out spikes/s2/data/mathlib-tree.tsv --claim …` reads that output and looks digests up. It computes none.

- 1,478,903 nodes, 739,452 of them leaves, the root `084ec02d…5979`. **The digests alone are 47,324,896 bytes**, 11,646 chunks. DESIGN §8 guessed 50 MB.
- The place of every leaf by `vlean inspect` is the place worked out from the order of the publication's lines: 739,452 of 739,452.
- **For all 11,111 openings of step 4, the path that the tree file implies is the path `vlean open` wrote**, step for step. The runbook asked for ten.

So form (c) can be built from stock output: one `vlean inspect` run of 33 s gives every digest, and a leaf's line gives the rest. S6 tests whether a claim composed that way is accepted.

## 8. The sizes of DESIGN §8 again

`PYTHONPATH=../swarmfs python3 spikes/s2/sizes.py ../vlean/examples/mathlib/Mathlib.vlean spikes/s2/data/mathlib-listing.jsonl --claim …`, with measured sizes in place of the guesses. The row sizes of the two tables are still guesses, for S4. Prices for each depth are in [S0's results](../s0/RESULTS.md).

| Stored | Bytes | Chunks | Batch depth |
|---|---|---|---|
| A claim for one declaration, from Mathlib's publication | 575,911 | 144 | 17 |
| The published claim, from the joined publication | 446,898 | 111 | 17 |
| (a) first set: the published claim and 108 padded claims from Mathlib's publication | | 577 | 17 |
| Both publications as published | 149,594,432 | 36,814 | 19 |
| The same with the two tables (guessed rows) | 260,512,232 | 64,112 | 20 |
| Mathlib's publication uncompressed | 374,578,817 | 92,172 | 20 |
| (c) the digests of Mathlib's tree | 47,324,896 | 11,646 | 19 |
| Publications, tables, (c) and Mathlib's publication uncompressed | 682,415,945 | 167,930 | 20 |
| (b) every opening of Mathlib's publication | 1,402,435,331 | 345,089 | 21 |
| (a) for every declaration, from Mathlib's publication | | 2,218,498 | 23 |

A padded claim shares the proof's chunks with every other claim of its publication. What it does not share:

| Proof line | Proof, chunks | Head of 4,096 bytes | Head of 8,192 bytes |
|---|---|---|---|
| joined publication, 445,314 bytes | 109 | 2 chunks of its own, of 111 | 3 of 112 |
| Mathlib's publication, 573,546 bytes | 141 | 3 of 145 | 4 of 146 |

- **A further claim of Mathlib's publication costs three chunks, not two.** Swarm groups 128 chunks under a node. A proof of 141 chunks with a head before it needs two nodes and a root, and the first node holds the head, so it is the claim's own. DESIGN §8 counted two, from the smaller proof. `swarmfs.split` on random bytes of these lengths gives the same four counts, offline.
- The proof stored as a file of its own shares its 141 data chunks with the claims and nothing above them.
- The first set still fits the smallest batch, with 577 chunks of the 638 it takes. If the heads needed 8,192 bytes it would not: 685 chunks.
- (a) for every declaration moves from depth 22 to 23. It was never the plan.
- Everything needed to serve any Mathlib declaration is 167,930 chunks: depth 20, as DESIGN §8 had it.

## What S2 settles

**Pass.** A complete listing exists. Opening one theorem takes 14 s and 659 MiB and gives a claim of 576 KB, of which the opening is 1.9 KB.

| For | What S2 gives |
|---|---|
| D8, what is stored | Range reads need the uncompressed publication: 92,172 chunks, which alone needs depth 20. A row of a name table averages 43 bytes of name. A name can have several addresses under one root, so the name table maps a name to a list. |
| D9, opening without the library | The digests are 47 MB and come from one stock command. Paths composed from them equal `vlean open`'s for 11,111 leaves. (b) is 1.40 GB. A padded claim of Mathlib's publication costs three chunks. |
| S6 | The opening rule of step 5, the tree file and the listing are its inputs. Composing is left to show that the whole line, and not only the path, is accepted. |
| DESIGN §10, `quoderat check` | An address of an inductive type, constructor or recursor cannot be confirmed from a claim alone. The command must say so and not print `rejected`. |
| THREATS T15 | A name can stand for two addresses under one root, and the stock tool picks one silently. |

Seen on the way, and worth a line to upstream when there is an occasion: `vlean open` spends 12.5 ms on each further selector after reading the file, and `vlean inspect --depth` does the full work for a short answer.

Not known still: which Mathlib commit the published proof was made from (VLEAN §11).
