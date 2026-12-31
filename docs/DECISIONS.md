# Decision log

One entry per choice with lasting effect. Format: context, options, decision, consequences. A decision is **open** until Peter, or a spike result Peter has seen, closes it. **Proposed** means a recommendation is written down and awaits him. Code that embodies a decision names its D-number.

Add new entries at the end. Do not renumber.

Entries marked *revised 2026-12-31* were changed after a second reading of VLean, its open pull requests and Leap's. The reasons are in [CONTEXT.md](CONTEXT.md) and [VLEAN.md](VLEAN.md). No entry that Peter closed was changed in substance.

---

## D0 — Scope: transport and index
**Status:** closed (strategy agreed with Peter, 2026-12-31)
**Decision.** quoderat stores, indexes and fetches. It proves nothing and verifies nothing. Every acceptance comes from the `vlean` verifier run on the user's machine.
**Consequences.** No prover, no hosted verifier, no service anyone must trust. The honest claim on the README is small, and stays small.

## D1 — Name
**Status:** closed (Peter, 2026-12-31; confirmed the same day with the prior uses below in view)
**Decision.** `quoderat`: repository, package and command. *Quod erat*, "which was", common to *quod erat demonstrandum* for proofs and *quod erat faciendum* for constructions.
**Considered.** `qed` (taken on PyPI and crates.io, too generic to search), `itfollows`, `checksout`, `checkstore`, `fairwitness`, `resjudicata`, `steelyard`.
**Prior uses, found on 2026-12-31.** `quoderat.io`, an early-access commercial service that audits GitLab merge requests and derives its name as we do; `quoderat.org`, a worldbuilding wiki; a long-running personal tech blog. None is about formal proof. Trade mark registers were not checked. Separately, QED, a registry of Lean proofs at `qedsquare.com`, takes its name from the phrase ours is cut from; the two words do not look or sound alike.
**Consequences.** The repository is `github.com/petfold/quoderat`, created 2026-12-31. The name was free that day on PyPI, crates.io and npm, and as `quoderat.eth` and `quoderat.gwei` (D10). Claim it on PyPI early. The README says the project is unrelated to the other uses. If this grows beyond a side project, check the trade mark registers before it does.

## D2 — A project of its own
**Status:** closed by starting this repository (2026-12-31); recommended in the discussion of 2026-12-12
**Context.** The idea grew out of factbond's cheapest adjudication rung, a proof checker.
**Decision.** A separate repository beside ontodag, on recordstore. It imports neither factbond nor loopmarket nor hansa, and they do not import it.
**Why.** The sister stack composes in one direction, with bonds beside the data and never in it. factbond's own rule is that a proof is evidence and not an assertion, and that nobody bonds what nobody can be wrong about. A store of checked witnesses is that kind of evidence.
**Consequences.** factbond's side is a plan document there, later (Phase 3).

## D3 — Licence of this repository
**Status:** closed (Peter, 2026-12-31)
**Options.** (a) BSD-3-Clause, as recordstore, swarmfs, ontodag, factbond, hansa, swarmblk and dappdata; (b) Apache-2.0, as VLean has been since vlean#99 merged later that day, and as Leap, Lean and Mathlib are; (c) something else.
**Decision.** (a). `LICENSE` was added before the repository was made public.
**Note.** BSD-3-Clause code can be used in an Apache-2.0 project. If a reader is ever written for upstream to take (D5), license that piece as they license theirs.

## D4 — VLean has no licence
**Status:** closed for one file by Peter on 2026-12-31: the published claim, with the licence and notice. Open for everything else of VLean's (*revised 2026-12-31*)
**Context.** At `5be3cca` their repository has no licence file and no `license` field in its Cargo manifests. Without a grant, redistribution and modification are not clearly permitted. This is not legal advice. vlean#99, opened on 2026-12-30 by one of their own contributors and not yet merged, puts VLean under the Apache License 2.0 with a `NOTICE` file, and says the repository's lack of a licence is why.
**Decision until answered.** No VLean source or artefacts in this repository. Nothing of theirs on a public network. `vlean` is an external binary each user builds from their checkout. Spikes run on a local Bee.
**Since.** vlean#99 merged on 2026-12-31 at 11:16 UTC as `47a8e7a`, 44 minutes after vlean#101 was filed and with no comment in either thread. It changed nothing but the licence. The repository now has `LICENSE`, a `NOTICE` naming zkSecurity as the copyright holder, a `license` field in every crate, and in its README the line that VLean is licensed under the Apache License 2.0. The one exception it names is `third_party/`. Nothing names the example files. They are files of the repository, one of them an LFS object, so the plain reading is that they are covered. That reading is ours.
**Closes when.** Peter closes it. Of the conditions set that morning the first is met: the licence has merged. The others were written permission to mirror the published examples, which an answer to question 1 of vlean#101 would be, or a decision that the project stays a local demo.
**Asked** in [vlean#101](https://github.com/zksecurity/vlean/issues/101) on 2026-12-31, no answer yet: whether the licence is meant to cover the published example files, which are generated data and include an object in Git LFS. One line from them settles it.
**Decided (Peter, 2026-12-31).** Three choices were put to him: this one file now, wait for upstream's answer, or never and a local demo. He took the first: "option 1. So go ahead with the Riemann". VLean's published claim for `riemannHypothesis` may go on Swarm, with their `LICENSE` and `NOTICE` beside it as the licence asks. It went the same evening ([spikes/s5/RESULTS.md](../spikes/s5/RESULTS.md) §6). The grounds: the repository is under the Apache License 2.0, the file is in it, and the notice names no exception that covers it. At `0a94f8e8` the notice names none at all. Upstream had not answered and had not objected.
**Still held back.** The two publications, every claim opened or composed from them, the tables built from their listings, and VLean's source. For those the rule above stands until upstream answers question 1 of vlean#101 or Peter decides again.
**Consequences.** Phase 1's public mirror waits on the rest: its first set of claims (D16) is composed from the Mathlib publication. Test fixtures are files we write by hand in the documented format.

## D5 — Stack
**Status:** proposed (*revised 2026-12-31*)
**Options.** (a) Python, wrapping the `vlean` binary; (b) Rust, linking VLean's verifier crate; (c) a browser client.
**Recommendation.** (a) for everything in Phases 0 and 1, with the read path kept so plain that it is a protocol and not a library (D17).
**Why.** The writer's work is glue over swarmfs and recordstore, which are Python and ours. D4 rules out linking their crates for now, and linking them would make quoderat part of what is trusted, against D0.
**What working with upstream changes.** VLean and Leap are Rust, and Leap is built to need nothing beside itself: it carries its own verifier and fetches what is missing on first use. They would not call a Python tool. What they could take is a layout they can read with a few HTTP requests, or a small Rust crate. So the language of this repository matters less to them than D17 does. Write a Rust reader only if they say they would call an external resolver or take a crate, and license it as they license theirs. A verifier compiled for the browser, option (c), becomes possible once D4 closes, and would make a good demonstration later.

## D6 — How a verifier build is named
**Status:** closed (Peter, 2026-12-31): named by the SHA-256 of the keys file with a commit that carries it, and tested with a probe claim (*revised 2026-12-31*)
**Context.** Claims verify only under a binary with matching embedded keys. The published examples name a commit and a pull request for their key pins.
**Read since.** `vlean --version` prints the workspace version, which is `0.0.0`. The keys are one file in the source tree, `crates/vlean-join/src/verifying_keys.bin`, 1,100,830 bytes, whose SHA-256 at `5be3cca` is `06617653…f476`. Many commits share one set of keys. A new Lean version changes the kernel key, and Leap's notes recommend that one verifier accept a list of keys.
**Options.** (a) the VLean commit alone; (b) the SHA-256 of the keys file in the checkout the binary was built from; (c) both; (d) a probe: a small claim recorded with each set of keys, which a binary either accepts or does not.
**Leaning.** (c) to name, (d) to test. A binary that accepts the probe has the keys, whatever it calls itself. The commit is the fallback if S1 finds the file's hash does not track the keys.
**Consequences.** Every index record carries this identifier. The resolver refuses to report an acceptance without one, and reports a mismatch of keys as `no result`, never as `rejected`.
**S1 (2026-12-31, [results](../spikes/s1/RESULTS.md) step 5).** The binary reports nothing: `vlean --version` prints `vlean 0.0.0` at `47a8e7a` and at a commit with other keys, and no command prints the keys. The pins have not changed in the 353 commits before `47a8e7a`, so a commit names them poorly. A binary built from before the last change of keys rejects the published claim with exit code 1 and `{"result":"rejected"}`, as a damaged claim is rejected. Only the reason on stderr differs (`root key pair at 1`).
**Proposed after S1.** (c) to name: the SHA-256 of `verifying_keys.bin` with a commit that carries it. (d) to test, and also to sort rejections: when a claim is rejected, run the probe for the keys its record names. Probe accepted, the claim is at fault: `rejected`. Probe rejected, the keys do not match: `no result`. The published Riemann hypothesis claim is the probe for keys `06617653…f476`.
**Asked upstream** (vlean#101). A command that prints the embedded pins or a digest of them.
**Decided (Peter, 2026-12-31, about 20:50 UTC).** Three choices were put to him: the keys file's SHA-256 with a commit, and a known-good claim as the test; a commit alone; or the SHA-256 with no test. He took the first: "yes, fingerprint plus commit, and the known-good claim test". So (c) to name and (d) to test, as proposed after S1. Every record states the SHA-256 of `verifying_keys.bin` and a commit that carries that file. The head names one claim for each set of keys that is known to verify under them, the probe. When a claim is rejected the resolver runs the probe: accepted, the report is `rejected`; rejected, it is `no result`, with the commit to build. The published Riemann hypothesis claim is the probe for keys `06617653…f476`, and it is on Swarm already (D4).
**What he was told with it.** The probe can turn a `rejected` into a `no result` and nothing into `accepted`, so a wrong or hostile probe in an index costs a verdict and never forges one. The probe is one of the claims stored for its keys, so it adds no chunks. It is not built: S1 saw a verifier of other keys reject the published claim, and S5 compared key names only. If upstream adds a command that prints the pins, the resolver asks the binary first and keeps the probe as the fallback.

## D7 — Redundancy level for stored files
**Status:** closed (Peter, 2026-12-31): level 0 and bare blobs. A coded copy only for a file that could not be made again (*revised 2026-12-31*)
**Context.** With erasure coding, a Swarm reference depends on parity the node generates, which swarmfs does not reproduce offline. swarmfs writes at level 2 by default.
**Recommendation.** Level 0 for everything quoderat stores, uploaded with `put_blob` as a bare data reference. The reference is then a function of the bytes alone, and `swarmfs.content_address` reproduces it without a node. `fs.upload` is not used to name a file: it returns a manifest reference, which also covers a path and metadata.
**Cost.** No erasure-coded redundancy. If S3 or later use shows retrieval failures, add a second, coded copy under its own reference and keep the level-0 one as the canonical name.
**Since the issue was filed.** vlean#101 names erasure coding among the reasons for Swarm. If a mirror is ever run for upstream, the coded copy should be there from the first day and not after a failure. Proposed, and it costs chunks: 7.6% more at the first level, 19.6% at the second.
**S3 (2026-12-31, [results](../spikes/s3/RESULTS.md)).** On mainnet, with stand-in bytes: `put_blob` at level 0 returned the reference `content_address` had computed offline, 13 times of 13. The same bytes at swarmfs's default level 2 and through `fs.upload` got two other references. A file of 111 chunks cost 38 more at level 2, a third again, since small files carry more parity than the 19.6% of large ones. Offline addressing of the real 142 MB publication took 31 s and 319 MiB.
**Decided (Peter, 2026-12-31, about 20:30 UTC).** Asked whether to store without redundancy now and to add a second, coded copy once a mirror runs for others, he answered: "Yes, in general anything that can be reproduced should be stored without redundancy." So level 0 and bare blobs, for everything quoderat stores.
**His rule, and our reading of it.** The rule is wider than the question, and it narrows the paragraph above about a mirror: a file gets a coded copy only if it could not be made again. What follows is our reading and not his words. Claims, the tables and the tree file can be rebuilt from a publication with the stock tool. The two publications can be fetched from upstream and checked by SHA-256. So nothing quoderat plans to store calls for a coded copy today. A publication whose only copy is on Swarm would, and the coded copy would sit beside the plain one under a reference of its own. Which files a public mirror codes, if any, is settled with the mirror (D10).
**Consequences.** The upload path names level 0 in every call, since swarmfs's default is 2, and every record states the level. One exception came with D8: the head's blobs go up as recordstore sends them, at level 1 when they fit one chunk. If VLean's authors ask about erasure coding, which the issue names, the answer is this rule.

## D8 — What is stored, and the index schema
**Status:** closed (Peter, 2026-12-31): sorted tables for the declarations and for the list of claims, recordstore for the head only (*revised 2026-12-31*)
**Questions.** Is a publication stored compressed as upstream published it, uncompressed, or both? What holds the listing of every declaration?
**Starting point.** DESIGN §4 and §5: a small catalogue in recordstore, and per publication two sorted tables read by range. Range reads need the uncompressed publication.
**Why the starting point moved.** recordstore writes one blob per record and one per trie node. A record per declaration and a record per name is about 1.6 million chunks for Mathlib, a batch of depth 22, about 550 xBZZ a year at the late-2026 price. The same listing as two sorted files is about 25,000 chunks. Computed offline with swarmfs 0.16.0 from guessed row sizes; S4 measures both.
**Also proposed.** Keys carry the hash version (`vlean/h6/…`), since vlean#97 may change what an address is. A claim entry lists its axiom addresses, and our own hash of an axiom set is dropped. A publication record carries an `origin`: what its publisher says it was built from.
**S2 (2026-12-31, [results](../spikes/s2/RESULTS.md)).** Mathlib's publication is 142,295,658 bytes as published (35,017 chunks) and 374,578,817 unpacked (92,172 chunks, which alone needs depth 20). It has 739,452 leaves with as many distinct names and addresses. Names average 43 bytes. Under the root of the Riemann hypothesis publication 1,114 names have two addresses, one in each layer, so a `names` row leads to a list. Still open: both forms or one, and the row layouts (S3, S4).
**S4 (2026-12-31, [results](../spikes/s4/RESULTS.md)).** `addresses` and `names` as 19-byte rows are 3,459 chunks each for Mathlib, and one range read of 32 to 38 KB finds or rules out any key: 0.2 s cold through a gateway, 1.1 s through a home light node. The read is placed by an estimate that needs two numbers from the writer, since addresses do not use the whole range of values. The first draft's form would be 10.8 million stamps, depth 24. The catalogue was the surprise: with a record for each claim, 109 claims took 814 stamps and a lookup took 3 to 6 s for the feed and 2 s for the record.
**Recommended after S4.** The two tables as measured. Claims in a third table of 76-byte rows. recordstore for the head only: schema, keys, and a record for each publication. A reader keeps the last root and asks the feed in the background. Both forms of Mathlib's publication if every declaration is to be served: range reads need the unpacked one, and upstream's SHA-256 names the packed one. Everything together is 148,533 chunks, depth 20.
**Decided (Peter, 2026-12-31, about 20:45 UTC).** Three choices were put to him: sorted files for the bulk and recordstore for the head only; sorted files for the declarations with a recordstore record for each claim; or everything in recordstore as first drafted. He took the first: "option 1 as you recommend". So the layout of [S4 §6](../spikes/s4/RESULTS.md): `addresses` and `names` as 19-byte rows for each publication, read by one range request; `claims` as a table of 76-byte rows; recordstore for the head, which names the publications and their tables; a reader keeps the last root and asks the feed in the background. He was told what it gives up: names cannot be listed by prefix, the `claims` table is rewritten when claims are added, and recordstore proves nothing about a single row.
**Two points that went with it, as recommended.** recordstore's own blobs keep its rule: a blob of one chunk goes up at level 1, two copies beside the chunk, about 45 stamps for the head where level 0 would be 15. That is an exception to D7, small and with no effect on references. And the forms of a publication: for the first set neither is on Swarm, and the head lists upstream's URL with the SHA-256. For Phase 2 Mathlib's publication goes up unpacked, which range reads need, and packed beside it as upstream published it, so that upstream's SHA-256 names a file that is there. Both fit the same batch of depth 20.
**Left as proposed.** The finer points of the records: the hash version in each key, the `origin` of a publication, a claim row without our own hash of its axioms. They are DESIGN §5's and can change while Phase 1 is built.

## D9 — Opening without the library
**Status:** closed (Peter, 2026-12-31): (a) for the first set in Phase 1, then (c) for all of Mathlib in Phase 2, or (d) in its place if upstream documents its index first. (b) is dropped (*revised 2026-12-31*)
**Options.** (a) whole claims padded so that Swarm stores the proof once, made on demand; (b) an opening table we build with the stock tool; (c) a digest tree, from which a reader composes an opening; (d) VLean's own index, made readable by range, if upstream agrees; (e) none, and uncached theorems cost a publication download.
**Leaning.** (a) for a chosen set in Phase 1. (c) or (d) for all of Mathlib in Phase 2, with (b) as the fallback. DESIGN §8 has the cost of each.
**S2 (2026-12-31, [results](../spikes/s2/RESULTS.md)).** Without any of these, a claim costs the 142 MB download, 14 s and 659 MiB. (a): a padded claim of Mathlib's own publication has three chunks of its own, not two, because that proof line is 141 chunks. (b) is 1.40 GB, 345,089 chunks, depth 21. (c): stock `vlean inspect --json` gives every digest in 33 s, 47 MB as bare digests, 11,646 chunks, and the paths composed from them equal `vlean open`'s for 11,111 sampled leaves. Whether a claim composed that way is accepted is S6's question.
**S6 (2026-12-31, [results](../spikes/s6/RESULTS.md)).** The stock verifier accepted ten claims copied out of a larger claim, the same ten padded, and claims composed from the leaf's line and a tree file. Composed openings are byte for byte `vlean open`'s for 10,000 sampled leaves, and all 739,452 compose in two minutes. (a) costs three chunks a claim for Mathlib's publication, and S3 saw shared chunks charged once. (c) is a file of 49 MB, 12,261 chunks, with 18 small reads a path. (b) would be 28 times that size for the same reach.
**Recommended after S6.** (a) for the first set in Phase 1, the claims made by composing. (c) for all of Mathlib in Phase 2. Drop (b). Take (d) in place of (c) if upstream documents its index. One risk: vlean#93 adds the exact name to an opening, which a publication's leaf line does not carry, so composing must be tried again if it merges.
**Decided (Peter, 2026-12-31, about 20:35 UTC).** Three choices were put to him: ready-made claims for a short list now and the tree file for the whole publication later; ready-made claims only; or waiting for upstream's own index. He took the first: "option 1, what you recommend". So (a) for the first set in Phase 1, the claims made by composing and each checked by `vlean verify` before it is recorded. (c) for all of Mathlib in Phase 2. (d) in place of (c) if upstream documents its index before Phase 2 is built. (b) is dropped. He was told that the choice spends nothing and uploads nothing: these files are made from VLean's publication, and D4 still holds them back.
**Carried with it.** Run S6's composing step again if vlean#93 merges, before anything rests on the tree file. Which theorems the first set holds is D16, still open.
**Decides.** What Phase 1 stores and the content of Phase 2.

## D10 — The public mirror
**Status:** open (Peter; needs D4 and S3's price table) (*revised 2026-12-31*)
**Questions.** Who pays the postage, for how long, from which batch, under whose feed key the index is published, and under what name readers find it.
**What is known.** Three sizes, at the late-2026 price (DESIGN §8). The first set of claims (D16) with the catalogue, and the publications listed by upstream's URL: a few hundred chunks, depth 17, 17 xBZZ a year or 1.4 a month. Both publications as published: 37,000 chunks, depth 19, 69 a year or 5.7 a month. Everything needed to serve any Mathlib declaration: depth 20, 138 a year or 11.5 a month. A large file can be listed with upstream's URL instead of a Swarm copy, since SHA-256 makes the sources equal.
**A name for the index.** `quoderat.eth` and `quoderat.gwei` were both unregistered on Ethereum mainnet on 2026-12-31 (read from ENS's v2 registrar and from the Gwei Name Service's contract). Either can carry a Swarm content hash. About 8 USDC a year for the first, 0.0005 ETH a year for the second. Not needed before Phase 1.
**S3 (2026-12-31, [results](../spikes/s3/RESULTS.md)).** At 163,415 PLUR per chunk per block: the first set is 577 chunks, depth 17, 13.5 xBZZ a year. Both publications as published are 36,814 chunks, depth 19, 54 a year. Everything that serves any Mathlib declaration is 168,545 chunks, depth 20, 108 a year.
**Rule meanwhile.** Ask before any spend or mainnet upload. On 2026-12-31 Peter allowed the spikes to use his running mainnet node. S3 used 1,618 stamps of an existing batch, for stand-in bytes only. VLean's own bytes still wait for D4.
**Peter on the numbers (2026-12-31).** "Cost and lookup cost looks reasonable." The dated prices may stay in the repository. That meets condition 3 of the Phase 0 gate. The questions above stay open.

## D11 — VLean's address is the identifier for Lean statements
**Status:** proposed (*revised 2026-12-31*)
**Decision.** quoderat does not define its own hash for Lean statements. The index is keyed by VLean's address as the `vlean` binary computes it.
**Why.** It already has the properties wanted: a theorem's address leaves out the proof, and it commits to everything the statement mentions.
**Costs.** It binds us to their hash version (6 at writing), and names are part of the address, so renamed duplicates stay distinct. A third cost was not in the first draft: an address belongs to a build. The same source gives another address under another Lean version, toolchain or Mathlib commit (VLEAN §2). All three are accepted for v0, and DESIGN §5 and §6 answer the third with the `origin` field and the report for a miss.

## D12 — The general store waits
**Status:** closed (strategy agreed with Peter, 2026-12-31)
**Decision.** Checker registry, envelope, other checkers and the factbond coupling are Phase 3 and are not designed in detail now.
**Provision.** Index keys are namespaced by checker from the first version (DESIGN §5).

## D13 — Relationship with VLean upstream
**Status:** open (issue filed 2026-12-31 as vlean#101; no answer yet) (*revised 2026-12-31*)
**What upstream is doing.** VLean's first consumer is Leap, zkSecurity's own Lean toolchain: a theorem there can name a claim file in place of its proof. Leap's notes call it open where users download VLean and Mathlib's proof, and list a place for them among the things to do before that work lands. The licence has a pull request. VLean has no registry and its design mentions none (VLEAN §9, §10).
**Plan.** The issue is filed: [vlean#101](https://github.com/zksecurity/vlean/issues/101), with its text in [outreach/vlean-issue.md](outreach/vlean-issue.md). It asks what they plan for distribution and offers a content-addressed mirror, found by root and by address. Come back with a demo after Phase 1. Ask then for whichever small change their answer points to: a base or a claim resolved through an external command or a URL, their index as a documented file, a way to print the key pins.
**What would stop the project.** Upstream shipping lookup of claims by address that is open to other publishers. A download location for their own Mathlib proof is not that: quoderat would list it as one more source (DESIGN §4).
**Not only VLean.** Ix, a rival succinct checker for Lean, shipped a proof of Mathlib three days before VLean's announcement and has a demonstration of transfer by content address (CONTEXT §2.2). The same stop condition applies if that becomes a public network. Ix has not been approached, and a closer reading on 2026-12-31 says not to yet: release 0.5 cannot show one theorem of a large library without the library, and a reader cannot compute its address of a theorem from a statement, so quoderat's lookup by address has nothing to serve. What is left to offer is plain storage for certificates and for environments of gigabytes. Look again when `ix margin` binds a theorem of a large library to a certificate, when `ix elab` ties a statement to an address, or when the bundles promised for release 1.0 are published.

## D14 — v0 checks only claims from the empty tree
**Status:** proposed (2026-12-31)
**Context.** The first draft printed `accepted conditionally` for a claim with another before root, behind an `--allow-conditional` flag. Read again, `vlean verify` does not accept such a claim on its own: it needs `--initial` naming the publication or list that the claim rests on, and reads all of it (VLEAN §6).
**Decision.** quoderat never passes `--initial`. A claim whose before root is not the empty tree is reported as `no result`, with the root. The flag is dropped.
**Why.** One fewer way to show something weaker than a proof as a proof (THREATS T2), and no code for a case nobody has asked for.
**Still required.** The report reads `conditional`, `initial.basis` and `assumed_axioms_missing_self` from the verifier's JSON and refuses to print `accepted` unless all three say unconditional.

## D15 — With a statement, the verdict is `vlean comparator`'s
**Status:** proposed; confirmed by S1 step 7 on 2026-12-31, with three additions (2026-12-31)
**Context.** Tying an address to a statement means deriving the address, the info digest and the permitted axioms' addresses from the user's own project. `vlean comparator` does all three and then verifies the claim from the empty tree, in the shape of the Lean FRO's Comparator. Its JSON output is the verdict alone.
**Decision.** On the `computed` path quoderat fetches the claim by the address `vlean hash` gives, runs `vlean comparator` for the verdict and `vlean verify --json` for the details it prints. Both must accept.
**Why.** quoderat then compares nothing itself, and axiom addresses come from the user's project by name. It needs no table of axiom addresses on this path.
**Cost.** The user's project is built, which runs its code (THREATS T16), and needs Lean and Mathlib's build cache on the machine. Measured in S1: half a minute and 3.5 GiB of memory a run, 7.4 GiB of disk for Mathlib's build and 3.1 GiB for the toolchain.
**S1 (2026-12-31, [results](../spikes/s1/RESULTS.md) step 7).** The comparator accepted the published claim against the statement in `Challenge.lean`, its JSON is `{"result":"accepted"}` and nothing more, and `vlean verify --json` gave the details. Three additions. From `vlean hash` on a challenge take `address` and `info` only: its `axioms` and `core` are those of the `sorry` placeholder and include `sorryAx`. Run `vlean hash` before the comparator, because the comparator reports a failed build as `rejected` with exit code 1. And never run the comparator on a claim for another address: under a newer Lean it answers `rejected` for what is a miss (step 8, THREATS T15).
**Open for Phase 1.** Which axiom flags the detail run of `vlean verify` gets. Never `--allow-any-axioms`. The addresses can come from `vlean hash` on each permitted name in the user's project.

## D16 — The first set of claims
**Status:** proposed (2026-12-31)
**Decision.** Phase 1 mirrors the Riemann hypothesis claim and a claim for each declaration named in Mathlib's `docs/100.yaml`, which tracks Freek Wiedijk's list of a hundred theorems. At Mathlib's master on 2026-12-31 that file names 108 declarations for 81 of the hundred; the other 19 are proved in projects outside Mathlib and are not in its publication.
**Why.** The Riemann hypothesis claim is already a file in VLean's repository, so fetching it shows nothing a download from GitHub does not. A theorem that is only inside the 142 MB publication does. These theorems are few, known by name, kept current by Mathlib, and cost about 330 chunks as padded claims.
**Care.** Take the list from the Mathlib revision the publication was built from. Names move between revisions.
**Needs.** D4, D9 option (a), and Peter's word on the postage (D10).

## D17 — The read path is a protocol
**Status:** proposed (2026-12-31)
**Decision.** Everything a reader does is specified as bytes to fetch and checks to make: a feed read, HTTP range requests against a Bee node or gateway, SHA-256 and Swarm-hash checks, then the verifier. The Python reader is one implementation. `docs/PROTOCOL.md` is written when S4 has settled the tables.
**Why.** It is the only form upstream could adopt (D5), it keeps quoderat's own code out of what a reader must trust, and it is what makes an index replaceable.
**Consequences.** No reader step may need recordstore's or swarmfs's internals beyond what that document states.

## D18 — quoderat carries evidence; registries carry results
**Status:** proposed (2026-12-31)
**Context.** Two registries of Lean-verified results are live and large: Palomar, incubated by ICARM and the Lean FRO, with some 4,700 results, and QED. Both record what a statement says, where its source is, who wrote it and that a hosted run checked it. Palomar adds an automated review of meaning. The first draft of this project did not know of them (CONTEXT §2.1).
**Decision.** quoderat does not record titles, authors, subjects, reviews, or anything else about what a statement means or whether it matters. A record may carry a registry's identifier as a lookup hint, on the same footing as a display name. Finding results by subject is the registries' work.
**Why.** They have the standing and the people for it. What they lack is evidence a reader can check in a moment without rebuilding the project, and that is what a claim is. Copying their part would add nothing and would blur D0.
**Consequences.** The first link outward in Phase 3 is between a registry entry and a claim. An entry already holds what is needed to compute the address: the challenge file, the toolchain and the dependency revisions. The README says in its first screen that this is not a registry.
