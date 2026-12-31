# S0 — Paper checks: results

Run on 2026-12-31 between 12:28 and 12:35 UTC. Everything under "Upstream" was **read**, from GitHub and from the registries' public APIs. The price table was **computed** here. Nothing of VLean's was run, nothing was uploaded and nothing was bought.

## Setting

| | |
|---|---|
| Machine | Intel Core i7-6700HQ, 4 cores and 8 threads, 14 GiB RAM, 4 GiB swap, ext4, 34 GB free of 232 GB |
| OS | Ubuntu 26.04.1 LTS, Linux 7.0.0-56 |
| vlean | `47a8e7ae6b3e16724cedfbb5407c5fa7fe36cf96`, cloned to `../vlean` without its LFS object |
| swarmfs | 0.16.0 at `8056ad2` |
| recordstore | 0.26.0 at `58d4505`, not used here |
| Bee | 2.8.5 (`2.8.5-e7eff185`), a light node on `localhost:1633`, asked only for `/chainstate` |

## 1. Upstream

Read with `git ls-remote`, `gh pr list`, `gh issue list`, `gh pr view`, `gh api …/contents/…` and `curl` against the registries.

**VLean.** `main` is at `47a8e7a`, the merge of the licence at 11:16 UTC. The pull requests the plan watches are all still open and untouched since 2026-12-30: #92 (prove on top of a claim), #93 (claims version 2), #94 (the local index) and #100 (prove on a GPU machine). #98, which lets tests run without root, is open too. The branch `leap-succinct` is at `cd376a9`. Our issue, vlean#101, is open with no comment and no reaction.

**Leap.** The branch `vlean-main` is still at `47c20ca`. Its notes are byte for byte what the issue links to: `succinct.md` line 67 says that where users download vlean and Mathlib's proof is open and that both are put into the cache folder by hand, and `plan.md` line 78 still lists a place to get them among the things to do. One thing is new: leap#1669, a draft opened at 00:35 UTC, adds `leap succinct prove --gpu HOST`, which runs VLean's prover on another machine over ssh. That machine is set up by the script of vlean#100, which takes Mathlib's proof from the VLean repository through Git LFS. The notes on that branch (`succinct-gpu` at `7f6baa0`) keep the sentence that the download location is open.

**Ix.** Head `c160d10`, tag `v0.5.0`, no release files. Nothing has changed since the reading in CONTEXT §2.2.

**Registries.** Palomar lists 4,677 results in 3,496 projects, as it did this morning. No entry mentions VLean or zkSecurity. A search for "succinct" finds one entry, a formalisation about succinct proofs, not a result carried by one. QED lists 1,924 theorems and has nothing for "vlean".

**Lean.** 4.37.1 is the latest stable release (2026-12-17). 4.38.0-rc2 is out, and Mathlib's master is on it. VLean's keys serve 4.36. So a project on current Mathlib is two Lean versions ahead of the published proof, and a miss by version (THREATS T15) is what most users would meet first.

## 2. The commit the spikes use

**`47a8e7a`, the head of `main`.**

`git diff --stat 5be3cca 47a8e7a` in `../vlean` shows 25 files: `LICENSE`, `NOTICE`, one line of `README.md`, a `license` field in the 21 Cargo manifests, and `fv/k_provenance/source.sha256`, a list of source hashes that follows two of those manifests. Not changed: every `.rs` file, `Cargo.lock`, `rust-toolchain.toml`, the examples, and the keys.

Checked with `sha256sum` and `wc -c` in the checkout, against VLEAN §7:

| File | Bytes | SHA-256 | As VLEAN §7 |
|---|---|---|---|
| `crates/vlean-join/src/verifying_keys.bin` | 1,100,830 | `06617653cae39c22d6714e5bbeda75b37811c54cc6acead3c641b74635a5f476` | yes |
| `examples/riemann-hypothesis/riemannHypothesis.vclaim` | 446,898 | `8313b829ed47024aeed228432bfbc2e58aae0002f7df0fdbe6bff27c106debb2` | yes |
| `examples/mathlib/Mathlib.vlean.gz` (LFS pointer) | 142,295,658 | `d10b24a9c68a70014c23aa039a1a43d2a9d39a6b1190668b9dbca385e34705d9` | yes |

vlean#93 has not merged, so claims are still format version 1 and the published claim can be used as it is. Whether a binary built from this commit accepts it is the first thing S1 finds out.

## 3. What the storage forms cost

```
PYTHONPATH=../swarmfs python3 spikes/s0/price.py
```

The price came from the local node's `/chainstate`: **163,677 PLUR per chunk per block at block 50,071,590**, which is 2.83 × 10⁹ PLUR per chunk per day. The public download gateway gave the same figure for the same block. Chunk counts are for redundancy level 0 (D7). The depth is the smallest whose buckets hold the chunks at swarmfs's default overflow risk of 1%.

What a batch holds and costs:

| Depth | Chunks it takes at 1% risk | Slots paid for | xBZZ a month | xBZZ a year |
|---|---|---|---|---|
| 17 | 638 | 131,072 | 1.11 | 13.5 |
| 18 | 7,547 | 262,144 | 2.22 | 27.1 |
| 19 | 51,407 | 524,288 | 4.45 | 54.1 |
| 20 | 226,135 | 1,048,576 | 8.90 | 108.2 |
| 21 | 748,910 | 2,097,152 | 17.79 | 216.5 |
| 22 | 2,080,460 | 4,194,304 | 35.59 | 433.0 |

The forms of DESIGN §8:

| Stored | Bytes | Chunks | Depth | xBZZ a month | xBZZ a year |
|---|---|---|---|---|---|
| The published claim as it is | 446,898 | 111 | 17 | 1.11 | 13.5 |
| One padded claim: a 4 KB head, then the proof | 449,409 | 111 | 17 | 1.11 | 13.5 |
| (a) the first set (D16): 109 padded claims of one publication | 48,985,581 as files | 327 | 17 | 1.11 | 13.5 |
| (a) the first set, if Mathlib's 108 must come from Mathlib's own publication | 48,985,581 as files | 436 | 17 | 1.11 | 13.5 |
| Both publications as published | 149,594,432 | 36,814 | 19 | 4.45 | 54.1 |
| The same with the two tables of DESIGN §5 (*guess*) | 260,512,232 | 64,112 | 20 | 8.90 | 108.2 |
| The same with (c) and Mathlib's publication uncompressed (*guess*) | 710,512,232 | 174,844 | 20 | 8.90 | 108.2 |
| (b) an opening table at 2,000 bytes a row (*guess*) | 1,478,904,000 | 363,906 | 21 | 17.79 | 216.5 |
| (a) for every declaration | 332 GB as files | 1,479,013 | 22 | 35.59 | 433.0 |
| The first draft's index, a record per declaration and per name (*estimate*) | — | 1,630,000 | 22 | 35.59 | 433.0 |

Rows marked *guess* rest on DESIGN §8's guesses, which S2 replaces: 400 MB for the uncompressed publication, 100 bytes for a row of `addresses`, 50 for a row of `names`, 2,000 for an opening, 50 MB for the digest tree. The last row is the first reading's estimate and was not computed again.

What this says:

- **The chunks and depths are those of DESIGN §8.** They do not depend on the price.
- **The price moves, as Peter said.** It was 164,104 at block 50,070,420 this morning and is 163,677 now, some 1,200 blocks later. DESIGN §8 was priced at 3.6 × 10⁹ a day, from batches bought in November and December. Today's price is 21% below that. The xBZZ columns here are this afternoon's and no more.
- **A chosen set of claims fits the smallest batch there is.** Depth 17 takes 638 chunks at 1% risk. The first set needs 327, or 436 if Mathlib's declarations cannot be opened from the joined publication (S2 step 6 finds out). About 260 padded claims of one publication fit before a second batch is needed. This assumes an opening that fits a 4 KB head with the header and its set, which S2 step 5 measures.
- **Both publications as published fit depth 19**, with 14,593 chunks to spare. The two tables at their guessed sizes are 27,298 chunks, and that is what pushes the total to depth 20. If S2 and S4 bring the tables under about 60 MB together, everything a lookup needs stays at depth 19, at half the price.
- **Depth 20 holds everything needed to open any declaration** by form (c), but only while the uncompressed publication stays under about 600 MB. It was taken as 400 MB. S2 step 1 measures it, and it decides between depth 20 and depth 21.
- **Not worth building:** a claim per declaration, and the first draft's index. Each needs depth 22, four times the price of depth 20, for what (c) or (d) gives at depth 20. (b) costs depth 21 by itself and stays the fallback.

## 4. The decisions this touches

- **D4.** The licence merged today. It names `third_party/` as the one exception and says nothing about the example files. Question 1 of vlean#101 is unanswered. Peter's to close.
- **D8.** Nothing read changes the starting point. The table above says what S2 must measure first: the uncompressed size of Mathlib's publication and the row sizes of the two tables.
- **D9.** (a) for a chosen set costs the minimum batch. (c) or (d) for everything fits depth 20. (d) is still an open pull request, vlean#94, and the question whether its index could be a documented file has no answer yet.
- **D13.** No answer. Upstream has shipped nothing for distribution: Leap's notes still call the download location open, and its newest work fetches Mathlib's proof from the repository through Git LFS. The stop condition is not met.
- **D18.** No registry entry mentions or carries a succinct claim.

## Pass

We know which VLean the spikes test: `47a8e7a`. And we know which forms are worth building: padded claims for a chosen set, the publications with two sorted tables, and a digest tree or upstream's index for the rest.
