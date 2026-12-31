# Issue for zksecurity/vlean

Status: **filed on 2026-12-31 as [zksecurity/vlean#101](https://github.com/zksecurity/vlean/issues/101)**. No answer yet. The text below is what was filed.

Checked on the day, before filing:

- vlean#99 was still open and unmerged, and `main` still at `5be3cca`, so question 1 stands as written.
- Leap's notes still said what the second paragraph cites, at commit `47c20ca` of the branch `vlean-main`. The two links are pinned to that commit and line, so the citation holds after the notes change.
- Nobody had raised the subject: every earlier issue in the repository is a task of the authors' own.

When they answer, the questions map to decisions: question 1 to D4, question 2 to D13, question 3 to D5 and D17, the index to D9, the key pins to D6.

**Title:** A content-addressed home for publications and claims

---

Thanks for VLean, and for writing its design down so fully.

Leap's notes say that where users download vlean and Mathlib's proof is still open ([succinct.md](https://github.com/zksecurity/leap/blob/47c20ca98c675db06206965e573a6fd773bcef9b/lab/ideas/vlean/succinct.md#L67), [plan.md](https://github.com/zksecurity/leap/blob/47c20ca98c675db06206965e573a6fd773bcef9b/lab/ideas/vlean/plan.md#L78)), and in #92 a claim is described as something a server may hand to a light client. I am starting a small outside layer for those two things, and would like to fit in with what you plan.

**What it is.** [quoderat](https://github.com/petfold/quoderat) stores publications and claims on [Ethereum Swarm](https://www.ethswarm.org/), which is content-addressed storage, and keeps an index over them:

- a publication is found by its after root, so a base can be fetched when it is not on disk;
- a claim is found by a declaration's address, so checking one Mathlib theorem costs about 450 KB and not the 142 MB publication;
- nothing is trusted: every file is checked against its hash, and every answer by `vlean verify` or `vlean comparator`, called as an external binary;
- a reader needs only HTTP. Files come from any Swarm gateway.

It needs no change to VLean. It is at the design stage and nothing is built yet. The design and my reading of VLean's format are in the repository; corrections are welcome. I work on Swarm tooling ([swarmfs](https://github.com/petfold/swarmfs), [recordstore](https://github.com/petfold/recordstore)).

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

One issue in `zksecurity/vlean` is enough. The distribution question belongs as much to `zksecurity/leap`, and the links to its notes make that visible. A comment on #99 itself would be noise.

Their own pull requests are reviewed and answered within hours, often through an agent account, so a reply may come quickly and will probably be precise.
