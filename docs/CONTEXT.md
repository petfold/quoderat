# Context: where quoderat sits

Written 2026-12-31 from public sources. Everything here was read, and none of it was run. This field moves by the week: check a date before relying on a line. Sources are in [REFERENCES.md](REFERENCES.md).

## 1. What upstream is building

**VLean** (`zksecurity/vlean`) is six weeks old. Its repository was created on 2026-11-16 and announced on 2026-12-27. Every issue and pull request in it comes from two accounts of its own team. It has no forks. At `5be3cca` it had no licence; the pull request that adds Apache-2.0, vlean#99, merged on 2026-12-31, the day this was written. [VLEAN.md](VLEAN.md) has the technical facts.

**Leap** (`zksecurity/leap`, Apache-2.0, created 2026-11-03) is the same company's Lean toolchain in Rust, and it is where VLean's claims are meant to be used. On a branch, a theorem can name a claim file in place of its proof, and Leap's kernel asks a sandboxed verifier whether the claim proves the statement's address. Claims are committed with the sources. Mathlib's proof and the `vlean` binary sit in a cache folder, put there by hand.

Upstream has said three things that bear on us:

- Leap's notes: where users download VLean and Mathlib's proof is open, and a place for them is on the list of things to do before the work lands.
- The blog: a library of reusable proofs could build up over time, and in a CI setting the proofs "would live in a separate place".
- VLean's author, in vlean#92: a claim is a proof with an opening, something a server may hand to a light client.

So the gap is named by the people best placed to fill it. Expect them to ship a download location for their own Mathlib proof soon. Nothing they have written describes finding a claim by address, or serving publications other than their own.

Public reaction to VLean was slight in its first days: a handful of points on Hacker News, and no message on the Lean community's Zulip that a search could find.

## 2. Who else is near

### 2.1 Registries that check by running the proof again

The first draft of this project did not know of these. They change what quoderat should claim to be.

**Palomar** (`palomar-registry.org`) is a public registry of Lean formalisations, incubated by ICARM and the Lean FRO. Its founding statement is dated 18 August 2026. An entry pins a repository commit, a challenge file that holds the statement, a Comparator configuration, the Lean toolchain and every dependency's revision. Palomar builds it in a sandbox, has Comparator check that the proof proves the statement, replays the export through Lean's kernel and independent ones, and has a language model review whether the formal statement fairly renders the informal claim. It records digests of the statement, the proof, the tools and the report, and keeps a fork of the sources.

Its data is open, and on 2026-12-31 it showed 4,677 registered results from 3,496 projects. The count by month of 2026: 140 in August, 243, 497, 935, and 2,862 in December up to the 25th. Of thirty entries sampled from 25 December, fourteen pin Lean 4.36.0, ten a 4.35 release and six a 4.37 release, and all thirty allow the three standard axioms.

Palomar never re-runs an entry against a later Lean or Mathlib. Its own page on checking an entry yourself notes that the workflow logs last ninety days, and that Mathlib's build cache "is fetched from a mutable store, so a later re-run may not retrieve identical artifacts".

**QED** (`qedsquare.com`, repository `stubbi/qed`, Apache-2.0, created 2026-12-02, about 900 stars four weeks later) is a registry of the same kind with a different emphasis. It builds a pinned revision in a sandbox, exports the environment and rechecks it with several kernels. It writes each result as an attestation into an append-only log with signed heads, designed to be anchored in Sigstore's Rekor, and it lets independent witnesses repeat a run and sign what they saw. It gives each theorem a statement hash: SHA-256 over the type and the closures of every constant the type uses, so that two theorems with one hash state the same thing about the same definitions. That is close kin to a VLean address, with another hash function and without the theorem's own name, and it lets QED say whether a statement is already in its registry.

Both registries rest on the same evidence: someone ran the check, here is the record, run it again if you doubt it. Running it again means building the project and Mathlib.

### 2.2 Other short proofs for Lean

**Ix** (Argument, MIT and Apache-2.0) is VLean's direct rival. Its release 0.5 came on 2026-12-24, three days before VLean's announcement. By its vendor's figures it proves all of Mathlib in about an hour on one GPU into a certificate under half a megabyte, as VLean does. A closer reading on 2026-12-31, of its documentation and source at commit `c160d10` with none of it run, shows where it differs for an index:

- **Its addresses cover the proof.** They are BLAKE3 hashes of a whole constant, with names left out. Its own source says that recomputing one needs "the full constant record", so a reader who has only a statement cannot compute the address of a theorem. They compile the theorem themselves, proof and all, or take the address on trust. VLean's address of a theorem is made from its name and type. Ix's planned answer is a proved elaborator, `ix elab`, which the quickstart calls a preview that gives no typing judgment.
- **One theorem of a large library cannot yet be shown without the library.** `ix margin` makes an inclusion proof of 257 bytes, and binds it to a certificate only when the table is the whole proved environment, of at most 256 constants. A chosen subset of a larger environment is refused. Proofs of under 2 KiB into a catalogue of twelve libraries are in the README and the announcement, with a demonstration in the browser. The repository's code has no such proof: a search finds the figures in the README alone. Claims of membership and of a constant's type exist, and `ix verify` refuses them unless told otherwise.
- **So a reader needs the environment.** A certificate alone says that an environment with a given root type-checks. To learn that a theorem is in it takes the environment file or a compile of one's own. Mathlib's environment is 2.24 GiB by the README, and 3.3 GB for the test fixture of September 2026 that is the one Mathlib proof in the repository.
- **Nothing of release 0.5 can be downloaded.** There are no release files and no prebuilt verifier. A build from source peaks at 56 GiB of memory and needs Linux, though verifying then runs in 8 to 16 GiB. The library environments go to a storage bucket, read and written with AWS credentials, for which no public address is given. The roadmap puts published verification bundles (proof, environment, expected digest) at release 1.0 and names no place for them.
- **It has its own transfer by content address**, `ix dev net` over iroh, which its documentation calls a demonstration, beside a local store and catalogue directories.
- It is pinned to Lean 4.34.1, where VLean is on 4.36.

On Swarm a certificate would be about 120 chunks. Mathlib's environment would be about 590,000, a batch of depth 21, where everything in DESIGN §8 for VLean fits depth 20. That arithmetic is ours, done offline as in DESIGN §8.

Earlier and smaller attempts at the same thing exist: zkPi (2024), Yatima (the Ix team's first try), pico-lean, lean-succinct, and zk-nanoda, which by its own account stores proofs on Arweave. The survey listed these and did not read them closely.

So there are two serious succinct checkers for Lean, with two address schemes and two Lean versions. Only VLean has, today, a small file that shows one theorem and an address that a reader can compute from a statement. Neither has a shared place for what it produces.

### 2.3 What the Lean community is doing about trust

- **Kernels can be wrong.** In July 2026 a proof of `False` got through Lean's kernel (lean4#14576). The same artefact also passed a week-old build of nanoda, the main independent kernel, through an unrelated bug. Leonardo de Moura's postmortem draws the lesson that checking with an independent kernel still works, since it took two distinct bugs, but that users need current versions of both.
- **Several checkers, routinely.** The Lean FRO's roadmap for September 2026 to February 2027 makes external checking a habit: `lake check` rechecks an export with the official kernel, `lake check --paranoid` with every kernel shipped with Lean. Comparator now ships with the toolchain as `lake comparator`, and its own repository is archived.
- **The Riemann hypothesis, November 2026.** The joint statement of the Lean FRO and the Mathlib Initiative certified the proof against four criteria that Kevin Buzzard had set out nine days before: the Lean statement says what it should; the code compiles; the code proves that statement; the proof is valid. Experts vetted the first. Dozens of people reproduced the second. Two tools compared statements for the third. Lean's kernel and several independent ones, two of them with soundness proofs of their own, checked the fourth "on an inert export of the proof, out of reach of hypothetical malicious code".

A VLean claim speaks to the fourth criterion, with one young checker and cryptographic assumptions in place of several kernels. `vlean comparator` speaks to the third. The first stays with the reader, always. The claim is inert data, which is the property the statement praised; building one's own statement to compute its address is not inert (THREATS T16).

### 2.4 How build artefacts travel today

Mathlib's compiled files come from a cache that its maintainers run. On 2026-12-09 they wrote that traffic to the old endpoint had grown about thirty times in a year and doubled again since mid-November, more and more of it from machines: CI fleets, evaluation and training runs. They ask heavy users to keep their own copy. Lake now has a cache of its own, and Mathlib is moving to it.

So the community already knows the problem of serving a large derived artefact to many machines. Those artefacts are trusted because of who built them. A claim does not need that.

### 2.5 Older work

- **The QED Manifesto** (1994) proposed one machine-checked body of mathematics. Freek Wiedijk's review of 2007 asked why it had not happened.
- **Proof libraries on a blockchain**: Qeditas (2015) and Proofgold put a proof checker into consensus and pay bounties for conjectures. Every node checks every proof. That is the design this project avoids: a verdict that anyone can recompute needs no agreement.
- **Proof exchange**: OpenTheory, a package format and repository for HOL theories; Logipedia and Dedukti, one framework that several provers can export to; Metamath, whose databases are checked by very small programs; the Archive of Formal Proofs, refereed and rechecked at each Isabelle release. All of them trust by replay or by curation.
- **Proofs that travel with what they prove**: proof-carrying code (1996), where the host checks a proof shipped with the program, and proof-carrying data, its recursive form, which is the idea behind VLean's Join circuit. Pi Squared makes short proofs that a Metamath-style checker accepted.
- **Names computed from content**: Software Heritage identifiers (ISO/IEC 18670), Nix's content-addressed store paths, Bazel's remote cache keyed by action hash. A hash proves which bytes one has and nothing about what they mean. A remote build cache also trusts whoever may write to it.
- **Logs that cannot be rewritten quietly**: Certificate Transparency, Go's checksum database, Sigstore's Rekor. They are what would make an index auditable, and what QED uses. Go's database also shows the serving pattern behind form (c) of DESIGN §8: inclusion proofs assembled by the reader from static tiles.
- **Certificates checked by replay**: DRAT and LRAT for SAT solvers, Alethe for SMT. Candidates for other kinds of witness, much later.

## 3. What this means for quoderat

**Very little of the idea is new.** Addresses computed from Lean content exist several times over: VLean's and QED's from a statement, Ix's from a whole declaration with its proof. Registries of checked results exist and are busy. Short proofs of Lean checking exist twice. What nobody has built, as far as a day's search could find, is the plumbing between them: a place where a succinct claim can be fetched by the address of what it proves, from storage that no single party has to keep running, through a read path that any tool can follow.

That is a narrow thing, and it should be described narrowly:

| Question | Who answers it today | quoderat |
|---|---|---|
| Does the formal statement mean what its author says? | experts; Palomar's automated review helps | never |
| Was the proof checked? | whoever replays it: you, Palomar, QED. Or a succinct proof: VLean, Ix | never; it hands the claim to the verifier |
| Where do I get evidence I can check myself in a moment? | a file in the prover's repository | **this** |
| Has a claim for this exact statement been published? | QED, by its own hash, for replayed proofs | **this**, for succinct claims, per build |

**It carries evidence. It is not a registry of results** (D18). Titles, authors, subjects and reviews belong to Palomar and QED, which have the standing and the people for them. The natural link is from their side: an entry that records "we ran it" could also name a claim that lets a reader check it in milliseconds, and such an entry already holds everything needed to compute the address — the challenge file, the toolchain and the dependency revisions. The registries' growth is the demand: thousands of results a month, each of which a careful reader can confirm today only by rebuilding it.

**It depends on things it does not control.** In rough order of likelihood:

1. **Nobody consumes claims.** Their only consumer in sight is Leap, which is young. If claims stay a demonstration, so does a store for them. This is the likeliest way for the project to end, and Phase 0 cannot test it.
2. **Builds fragment the audience.** An address belongs to a build (VLEAN §2). A claim serves only those on the same Lean version and Mathlib revision, and each Lean version needs its own proof of Mathlib. Palomar's entries are spread over at least five toolchains in one day's sample.
3. **Upstream ships it.** A download location does not make quoderat pointless; lookup by address that other publishers can write to does (D13). The same holds if Ix turns its demonstration into a public network.
4. **Formats change under us** (THREATS T9), for months yet.
5. **A registry stores claims itself**, in its own bucket. Then the index has no reason to exist apart from theirs, and the right move is to give them the code.

**One thing follows for design, and a closer reading took half of it back.** Keeping the index namespaced by checker costs nothing now, and a store that serves two rival checkers would be neutral plumbing in a way that an accessory to one of them is not. The first version of this paragraph went further: it said that Ix's inclusion proofs have the shape of VLean's openings, that the storage forms of DESIGN §8 fit both, and that Ix could stand in for a public demonstration if D4 does not close. For Ix 0.5 none of that holds (§2.2). It has no small file that shows one theorem of a large library, and no address that a reader can compute from a statement. What Swarm could hold for it today is certificates, which are small, and environments, which are gigabytes.

## 4. What the review of 2026-12-31 changed

The first commit of this repository holds the documents as they were handed over. The second holds these changes.

| Change | Why |
|---|---|
| [VLEAN.md](VLEAN.md) rewritten, with what was read from a file and what is only in an open pull request marked apart | a second reading found facts the design leaned on wrongly or not at all: a conditional claim is rejected without `--initial`; `vlean comparator` does the statement check; claims are about to become format version 2; a proof is 99.6% of a claim; an address belongs to a build; each Lean version needs its own keys |
| The index is a small catalogue plus static sorted tables (DESIGN §5, D8) | a recordstore record per declaration and per name is about 1.6 million chunks for Mathlib, a batch of depth 22, some 550 xBZZ a year; two sorted files are about 25,000 chunks |
| Files are bare blobs, never manifests (DESIGN §4, D7) | a manifest reference covers a path and metadata, so it is not a function of the bytes |
| Four forms for opening without the library, cheapest first (DESIGN §8, D9) | padding a claim lets Swarm store the shared proof once; a digest tree covers every declaration in about 12,000 chunks |
| Conditional claims are not verified (D14); the verdict with a statement is `vlean comparator`'s (D15) | fewer ways to show less than a proof as a proof, and no comparing in our own code |
| A first set of claims: the declarations Mathlib lists for Wiedijk's hundred theorems (D16) | the Riemann hypothesis claim is already a file in VLean's repository, so fetching it shows nothing |
| The read path is a protocol (D17); Python stays for the tool (D5) | upstream is Rust and self-contained; a layout it can read is the only thing it could adopt |
| Spikes: S0 added, S6 moved up, S5's control for conditional claims corrected ([SPIKES.md](SPIKES.md)) | upstream changes daily; S6 decides what S4 must store; the control described behaviour VLean does not have |
| Threats T15 and T16 added; T1, T2, T4, T5, T8 and T9 sharpened | a miss caused by another build looks like "not proved"; building a statement's project runs code |
| The issue for VLean rewritten ([outreach/vlean-issue.md](outreach/vlean-issue.md)), and filed as vlean#101 | the licence already has a pull request; the distribution gap is one they name themselves |
| The case study in [PROPOSAL.md](PROPOSAL.md) corrected | the archive's hash was published by those who checked it; several kernels took part, not one |
| quoderat is described as carrying evidence, beside the registries (D18) | Palomar and QED exist and are large |
| Licence added: BSD-3-Clause (D3) | Peter's decision |

## 5. What to watch

Before each spike (S0 does this):

- `zksecurity/vlean`: the head of `main`; our issue, vlean#101, and any answer to it; #93 (claims version 2), #94 (the local index), #92, #100 (proving on a GPU machine, which fetches Mathlib's proof through Git LFS), #97 (names in addresses). The licence, vlean#99, merged on 2026-12-31.
- `zksecurity/leap`: the branch `vlean-main`, the line in `lab/ideas/vlean/plan.md` about where users get VLean and Mathlib's proof, and leap#1669 (proving on another machine), whose notes repeat it.
- `argumentcomputer/ix`: whether its proofs and environments are published as files (not on 2026-12-31, §2.2); whether `ix margin` learns to bind one theorem of a large library to a certificate; whether `ix elab` comes to tie a statement to an address; and whether `ix dev net` grows into a service.
- Palomar and QED: any mention of succinct proofs or claims in an entry.
- Lean releases: which version Mathlib and the registries' entries are on, against the version VLean's keys serve.
