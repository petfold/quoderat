# Issue for zksecurity/vlean

Status: **filed on 2026-12-31 as [zksecurity/vlean#101](https://github.com/zksecurity/vlean/issues/101)**. No answer yet. A comment followed that evening, at 21:19 UTC, and is at the end of this page. The text below is the issue as it stands: it was edited within the hour, before any reply, to say more about Swarm (the section "Why Swarm" and two phrases in "What it is"). GitHub keeps the first text in the issue's edit history.

Checked on the day, before filing:

- vlean#99 was still open and unmerged, and `main` still at `5be3cca`, so question 1 stands as written. It merged 44 minutes after the issue was filed, with no comment in either thread, so question 1 now asks for one line of confirmation about the example files.
- Leap's notes still said what the second paragraph cites, at commit `47c20ca` of the branch `vlean-main`. The two links are pinned to that commit and line, so the citation holds after the notes change.
- Nobody had raised the subject: every earlier issue in the repository is a task of the authors' own.

When they answer, the questions map to decisions: question 1 to D4, question 2 to D13, question 3 to D5 and D17, the index to D9, the key pins to D6.

**Title:** A content-addressed home for publications and claims

---

Thanks for VLean, and for writing its design down so fully.

Leap's notes say that where users download vlean and Mathlib's proof is still open ([succinct.md](https://github.com/zksecurity/leap/blob/47c20ca98c675db06206965e573a6fd773bcef9b/lab/ideas/vlean/succinct.md#L67), [plan.md](https://github.com/zksecurity/leap/blob/47c20ca98c675db06206965e573a6fd773bcef9b/lab/ideas/vlean/plan.md#L78)), and in #92 a claim is described as something a server may hand to a light client. I am starting a small outside layer for those two things, and would like to fit in with what you plan.

**What it is.** [quoderat](https://github.com/petfold/quoderat) stores publications and claims on [Ethereum Swarm](https://www.ethswarm.org/), a decentralised, content-addressed storage network, and keeps an index over them:

- a publication is found by its after root, so a base can be fetched when it is not on disk;
- a claim is found by a declaration's address, so checking one Mathlib theorem costs about 450 KB and not the 142 MB publication;
- nothing is trusted: every file is checked against its hash, and every answer by `vlean verify` or `vlean comparator`, called as an external binary;
- a reader needs only HTTP: files come from a public gateway or from a node of your own, with no account and no key.

It needs no change to VLean. It is at the design stage and nothing is built yet. The design and my reading of VLean's format are in the repository; corrections are welcome. I work on Swarm tooling ([swarmfs](https://github.com/petfold/swarmfs), [recordstore](https://github.com/petfold/recordstore)).

**Why Swarm.** It is a peer-to-peer storage network, live since 2021, with more than 5,000 nodes today ([swarmscan.io](https://swarmscan.io/)) and no operator in the middle. For these files that means:

- **Nobody has to host them.** Storage is paid for in advance, and the uploader can then go offline. It is incentivised: the fees go to the nodes that prove, in a recurring on-chain game, that they still hold their share of the data.
- **It is permissionless.** Anyone can run a node and anyone can publish, with no account and nobody's approval, so a project could publish claims for its own theorems in the same place. No single party can alter a file or take it down. And anyone can extend the storage of a file they depend on, not only its uploader.
- **It is redundant.** Every 4 KB chunk is replicated across the nodes nearest its address. On top of that a file can be uploaded with erasure coding, at levels that survive the loss of 1% to 50% of its chunks.
- **A reference is the Merkle root of the file's chunks.** The bytes cannot be swapped under it, and any byte range can be fetched and checked without the rest, so an index or a publication can be read a few kilobytes at a time.
- **Identical chunks are stored once.** Every claim opened from one publication carries the same proof, 99.6% of the file. If the proof is aligned to chunk boundaries, each further claim should take about 8 KB of storage, not 450 KB. I have yet to measure that.
- **An index can change under a fixed address.** A signed feed gives a growing index one address, and an ENS name can point at it.

**Three questions.**

1. **Licence (#99).** Will it cover the published example files as well as the code: the Mathlib publication in LFS, the Riemann hypothesis publication and its claim? I would like to mirror them, and will not until that is clear.
2. **Distribution.** What do you have in mind for the place where users get Mathlib's proof? If it is a download from your own servers, I will list it as one source among others. If a mirror found by root is useful to you, I can run one.
3. **A hook, later.** When a base or a claim is missing, would you consider asking an outside resolver for it, by root or by address, through an external command or a URL pattern? In VLean that is where `--base` is resolved; in Leap, where missing things are fetched on first use. I would send a pull request once there is a demo.

**Two smaller things** that would help any outside tool:

- The index that #94 builds for a base, the digests of its tree and the record of each name, is what opening one theorem without the library needs. As a documented file it could be read by range requests, and `open` would need a few kilobytes of it instead of the whole publication.
- A way to print the verifier's embedded key pins, or a digest of them. The workspace version is `0.0.0`, and a claim verifies only under the keys it was made with, so a store has to name them.

If you already have something planned here, say so and I will build toward that.

---

## Notes for Peter

What changed from the first draft, and why:

- **The licence is no longer the headline.** vlean#99, opened on 2026-12-30, puts VLean under Apache-2.0. Asking them to add a licence would show we had not looked. What a pull request does not settle by itself is whether generated example files are meant to be covered, so the question is narrowed to that.
- **It starts from their own words.** Leap's notes name the distribution gap as open, and the author's comment on #92 gives the light-client picture. The issue says we are building toward those, which is easier to answer than a general offer.
- **Leap is named.** VLean's consumer is Leap, and that is where a resolver would plug in. The first draft knew only of `--base`.
- **The hook is asked as a choice** between a command and a URL pattern. Their answer decides whether a Rust reader is ever worth writing (D5).
- **Two small asks are new**: their index as a documented file (D9, option d) and a way to name the keys (D6). Both came from reading #94 and the source.
- **It says plainly that nothing is built.** They work fast and in the open, and will check.
- **It does not mention Ix or the registries.** Ix shipped a proof of Mathlib three days before VLean's announcement and has a demonstration of transfer by content address; Palomar and QED are where Lean results are recorded (CONTEXT §2). The authors know their rival. Naming it in a first message would read as leverage. If they ask why a neutral store, that is the answer: the same layout can serve more than one checker.
- **"Why Swarm" was added after filing**, at Peter's wish that the issue should make them want to store on Swarm. Every statement in it was checked that day against the network, the node's API description, Swarm's documentation and the postage contract; the sources are in REFERENCES.md under "Swarm side". Three things to keep straight if they ask:
  - the count of nodes, 5,215, is Swarmscan's, and more than three quarters of them are in Germany and Finland;
  - erasure coding is named as something Swarm offers. quoderat's own files are stored without it, so that a reference depends on the bytes alone. Peter's rule of 2026-12-31 (D7): what can be reproduced is stored without redundancy, and a coded copy is for a file that could not be made again;
  - that claims of one publication share their storage is expected and not yet measured (S3, S6). The issue says so.
- **It gives no prices**, by Peter's choice. They move: the storage price read from a node that day was a fifth below what two batches had been charged weeks earlier (DESIGN §8).

One issue in `zksecurity/vlean` is enough. The distribution question belongs as much to `zksecurity/leap`, and the links to its notes make that visible. A comment on #99 itself would be noise.

Their own pull requests are reviewed and answered within hours, often through an agent account, so a reply may come quickly and will probably be precise.

## The comment of 2026-12-31, 21:19 UTC

Posted on the issue as [its first comment](https://github.com/zksecurity/vlean/issues/101#issuecomment-8265683342), with Peter's word on the text (D13). Why: the issue said that nothing would be mirrored until the licence question was clear, that nothing was built and that shared storage was unmeasured, and by that evening none of the three held. The published claim had gone onto Swarm on our reading of the merged licence, without their answer (D4). They were to hear that from us.

One figure in the issue is still loose and the comment does not correct it: "about 450 KB" for a Mathlib theorem is the published claim's size. A padded claim of the Mathlib publication is 578 KB.

---

An update, because three sentences above are no longer true.

**One of your files is on Swarm.** I wrote that I would not mirror the examples until the licence question was clear. After #99 merged I took it as clear for a file of the repository, since `NOTICE` names no exception, and uploaded one file, the published claim, with `LICENSE` and `NOTICE` beside it. That was ahead of your answer, so I am telling you rather than leaving you to find it. Swarm has no delete: the copy stays retrievable while the storage paid for it lasts. The two publications, and everything made from them, are only on my disk and stay there until you answer question 1.

It can be checked in a few seconds:

```sh
curl -s -o rh.vclaim https://api.gateway.ethswarm.org/bytes/5d8022cb0c46889e1ae13c94d56bbfa42eda29782379c252a8005f7533545371
sha256sum rh.vclaim   # 8313b829…debb2, the file in examples/riemann-hypothesis
vlean verify rh.vclaim --address 3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d --json \
  --allow-axiom 060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc \
  --allow-axiom 194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8 \
  --allow-axiom 76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4
```

The reference in that URL is the Swarm hash of the file's bytes, so anyone holding the file can compute it without a node.

**It is no longer only a design.** With stock `vlean` at `47a8e7a` and throwaway scripts ([results](https://github.com/petfold/quoderat/blob/main/docs/results/phase0-2026-12-31.md)):

- Fetching that claim through a public gateway and verifying it takes 1.6 s. `vlean comparator` accepts it against the example's `Challenge.lean`.
- A claim padded with spaces inside its opening line, so that the proof starts on a 4 KB boundary, is accepted. Each further claim of the Mathlib publication then adds three chunks, 12 KB, of storage. That is the measurement I owed above.
- An opening composed from a leaf's line and the digests `vlean inspect --json` prints is byte for byte what `vlean open` writes, for 10,000 leaves compared. So a claim for any of the 739,452 declarations can be put together from a few kilobytes of range reads and the proof line, without the 142 MB file.
- Finding a declaration by address or by name is one range read of 32 to 38 KB.
- On my own disk I built claims for the 306 declarations that Mathlib's `docs/100.yaml` and `docs/1000.yaml` name and that the publication holds as theorems or definitions. `vlean verify` accepts every one from the empty tree.

Nothing here needs an answer beyond question 1, whenever you get to it.
