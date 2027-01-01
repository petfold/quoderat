# VLean: the facts this design rests on

Read from `zksecurity/vlean` at commit `5be3cca` (2026-12-30; on 2026-12-31 `main` gained its licence as `47a8e7a` and nothing else), from the blog post of 2026-12-27, and from the open pull requests and design notes of `zksecurity/vlean` and `zksecurity/leap` as they stood on 2026-12-31. **Most of this was read, not run.** On 2026-12-31 spike S1 built `vlean` at `47a8e7a` and ran its verifier, its hash and its comparator on the published claim ([results](../spikes/s1/RESULTS.md)), spike S2 ran `open` and `inspect` on both publications ([results](../spikes/s2/RESULTS.md)), and spike S6 assembled claims by hand ([results](../spikes/s6/RESULTS.md)). What they confirmed or corrected is marked *(S1)*, *(S2)* or *(S6)* below. Where VLean and this file disagree, VLean is right: correct this file and note the commit.

Two kinds of statement are marked apart from the rest:

- **read from the file** — a size, hash or line count taken from a published file itself, with `sha256sum` or a few lines of Python and no VLean tool;
- **open PR** — something a pull request or a branch proposes and `main` does not have. It may change or never merge.

This is a digest in our own words, with pointers. VLean's repository has been under the Apache License 2.0 since 2026-12-31. Until Peter closes D4, still do not paste its text or code here.

Pointers: `README` is their README.md, `DESIGN §n` their DESIGN.md, `gpu` their docs/gpu-proving.md, `hashing` their docs/hashing.md, `ex/…` their examples directory, `blog` the post of 2026-12-27, `vlean#n` and `leap#n` pull requests or issues, `leap-notes` the folder `lab/ideas/vlean` on Leap's branch `vlean-main`.

## 1. What VLean proves

A short cryptographic proof that a set of Lean 4 declarations has a typing derivation under Lean's kernel rules, starting from nothing (README; DESIGN §1).

- The kernel's rules are written as purpose-built circuits: a Plonky3 circuit on SWIRL, the hash-based proof system of the OpenVM team (README, "Architecture"). There is no zkVM and no guest program. The prover supplies a derivation as witness tables and the circuit checks each row against one rule (DESIGN §1).
- Three circuits: **Kernel** checks a batch of declarations assuming its imports; **Link** shows the imports are already in the tree and appends the new leaves; **Join** combines proofs recursively and lets the tree be rearranged or pruned (README).
- Input is `lean4export` output, NDJSON, format 3.1.0 (DESIGN §3.3).
- Declared non-goals: zero knowledge, anything above the kernel, `unsafe` and `partial` declarations, on-chain verification for now (the first verifier is native Rust; an EVM wrapper is a later option), and reproducing the C++ kernel's search strategy (DESIGN §2).

## 2. Addresses

An address identifies a declaration by its Lean name and its content, including the addresses of everything it mentions (DESIGN §5.1, §6). The blog calls it the root of a Merkle DAG that pins the meaning of every object the definition refers to.

- A digest is eight BabyBear field elements, written as 64 lowercase hex digits. The hash is Poseidon2 over BabyBear (DESIGN §6.1; wire format in §10.10). It is not keccak, so an address is not a Swarm reference.
- **Names are part of the address.** Two declarations with identical bodies and different names have different addresses (DESIGN §6.3). This may change: vlean#97 considers taking names out of addresses, which would change every address.
- **Theorems are addressed by name and statement only.** The proof term is left out, so two proofs of one statement share an address (README; DESIGN §6.3).
- Definitions include their body. Opaque constants keep their value in the address. Members of an inductive block are addressed through the block (DESIGN §6.3).
- Addressing is syntactic. Terms and universe levels are not normalised. Binder names and binder info are dropped (DESIGN §6.2).
- Each declaration also has an **info digest** (its interface) and an **axiom set**: the sorted addresses of the axioms it depends on, transitively, including through a theorem's proof. The same statement can appear under two axiom sets, as two leaves with one address. The user picks the leaf whose axioms they accept (DESIGN §6.3–6.4).
- A leaf commits to the **core**, a hash of address, info digest and axiom-set digest (DESIGN §6.5).

**An address belongs to a build, not to a source text.** The same Lean source gives another address when anything underneath it is elaborated differently:

- another **Mathlib revision**. The published Mathlib proof was made from a later Mathlib commit than the `v4.36.0` tag, and one declaration in the full export of the Riemann hypothesis statement, `ENNReal.exists_mem_Ico_zpow`, has another address there (vlean#90). Which commit was used is not stated;
- another **Lean version**. VLean pins the addresses of 36 declarations that Lean's kernel treats specially. Lean 4.37.1 changes seven of them (leap-notes, `lean-versions.md`);
- another **toolchain**. Leap and stock Lean, both at 4.36, give the same address to 99.87% of the declarations of Init and Std and to 99.73% of Mathlib's, not to all (leap-notes, `plan.md`).

## 3. Roots, publications and bases

- Checked declarations are leaves of a Merkle tree of free shape. A proof has a **before root** and an **after root** and states: if every entry under the before root is valid, so is every entry under the after root (DESIGN §1, §7).
- `E` is the root of the empty tree: `4eb417df5e6350e323b8fc7a1cdbe1f76c4be3d866b5e0a153ca947f2382ad07` (gpu, "Initial tree"). A proof from `E` is unconditional. Any other before root is a set of assumptions.
- Proofs compose by replacing a subtree, so a library proved by someone else can be built on without re-proving it (DESIGN §1).
- A **publication** carries one proof, its two roots, and the after layout needed to derive openings. It may reference one **base**, a separately stored subtree, by that base's after root (DESIGN §7.6, §10.10).
- A base is resolved by after root among explicit `--base` files first, then among sibling `.vlean` and `.vlist` files of the referring file. Candidates are checked by recomputing the root, which reads the whole file. A proof is never selected by filename or display name (DESIGN §10.10, "Layers and openings").
- **A root is not a canonical name for a set of declarations.** It depends on the layout: batch boundaries and order. The same declarations with the same boundaries give the same root (gpu, "Published examples").

## 4. The line format (wire version 1, hash version 6)

Publication (`.vlean`), claim (`.vclaim`) and declaration list (`.vlist`) share one format: one UTF-8 JSON object per line, LF-terminated, dispatched on the header and not on the filename (DESIGN §10.10, "Wire format").

| Record `k` | Fields | Meaning |
|---|---|---|
| `header` | `format`, `version`, `hash_version`, `kind`, `before`, `after` | `kind` is `publication`, `claim` or `list` |
| `set` | `id`, `axioms` | a local axiom list; ids start at 0 in order of definition |
| `leaf` | `name`, `address`, `info`, `decl`, `set` | one declaration leaf; `name` is a display name |
| `empty` | — | the empty subtree |
| `base` | `root` | a referenced base, by after root |
| `node` | — | join the last two items |
| `opening` | `address`, `info`, `decl`, `set`, `path` | one opened leaf with its bottom-up path |
| `proof` | `codec`, `data` | exactly one final proof, base64 |

- A **publication** is a header, then the tree in postorder (`set`, `leaf`, `empty`, `base`, `node`), then the proof. At most one `base`.
- A **claim** is a header, one or more openings with their sets, then the proof. The proof bytes are the publication's. From `E`, a claim needs only this file and the verifier's embedded keys.
- A **list** is trusted data with no proof.
- `decl` holds the two hash preimages of the leaf, for address and for info, and the reader recomputes both digests from them. A `path` is a list of steps, each a direction (0 or 1) and a sibling digest.
- Each preimage is a number, a list of small numbers and a list of digests. The first number of the first preimage sorts the leaves by kind: theorems, definitions, inductive types with their constructors and recursors, and axioms each have their own *(S2)*.
- A `node` line is 13 bytes and holds no digest. A publication carries its leaves and the order of the joins, and the reader recomputes every digest above a leaf. `vlean inspect` prints them *(S2)*.
- An opening is the leaf's line without `name`, with `path` added and `set` renumbered for the claim. A step of the path is 71 bytes. The set and the proof line are the publication's *(S2)*.
- **JSON whitespace and field order are free**: digests commit to parsed values. Everything else is strict. Unknown versions, kinds, records or fields, unused or duplicate sets, non-canonical digests, blank lines, a byte order mark, CR before LF and trailing data are all rejected.
- The display name "is a lookup hint" in their words and proves nothing about identity. One displayed name can stand for several exact names: `a.1` can mean three (vlean#93).

**Claims are about to change (open PR).** vlean#93 makes claims format version 2: each opening gains the exact name, checked against the name digest in `decl`. A version 1 claim is then refused, with a hint to open it again from its publication. Publications and lists stay at version 1. The same PR makes `open` refuse a publication whose label names the wrong declaration, which it used to follow without a word.

What this means for us: leaves can be listed by reading a publication line by line, and a claim is plain text assembled from a header, sets, openings and a proof. Anything we assemble must copy what `vlean open` wrote for that version, field for field.

**A claim assembled outside `vlean open` is accepted** *(S6, at `47a8e7a`)*. One opening copied out of a claim of many, with its set written again as set 0, gives the file `vlean open` writes for that address alone. An opening written from the leaf's line and the digests `vlean inspect` prints is that same line, byte for byte, for 10,000 sampled leaves. Spaces and tabs are accepted anywhere inside a record's line and around it. A line of whitespace alone is rejected as an invalid record.

**Addresses do not use every value** *(S4)*. In all 739,452 leaves of Mathlib's publication, every group of four bytes of an address and of an info digest is below `0x78000001`. So the first byte never exceeds `0x77`. Anything that guesses a position from an address must scale by that, and should measure it from the data and not assume it.

## 5. The command line

From DESIGN §10.10 ("Command line"). All commands accept `--json`.

| Command | Use to us |
|---|---|
| `vlean open PUB SELECTOR... -o CLAIM [--base FILE]...` | extract openings; a selector is a display name, `address=H` or `core=H`; several selectors give one claim with several openings; a name that matches more than one core in a layer is refused until the core is given; a name that the top layer and the base both have gives the top layer's leaf, with no word of the other; a leaf of the base needs `--base`, a leaf of the top layer does not *(S2)* |
| `vlean verify CLAIM --address H... (--no-axioms \| --allow-axiom H... \| --allow-any-axioms) [--initial FILE] [--export FILE] [--base FILE]... [--allow-unresolved-initial]` | check a claim; `--initial` is needed when the before root is not `E`; an inductive type, constructor or recursor also needs `--export`; with `--allow-any-axioms` any axioms are accepted and only reported *(S1)*; `proven` lists every opening of the claim, whichever addresses were asked for; an inductive member asked for without `--export` is refused with exit code 1 *(S2)* |
| `vlean verify CLAIM --strict-publication PUB --export FILE …` | also audits the whole publication against the user's export; needs the before root to be `E` |
| `vlean hash NAME (--export FILE \| --module MOD [--project DIR])` | compute an address from a statement; `--json` gives `kind`, `address`, `info`, `axioms` and `core`, the last two null when the proof is not in the export; `--module` runs `lake build` and the toolchain's `leanexport` in the project. For a theorem stated with `sorry`, `axioms` includes the address of `sorryAx` and `core` is the placeholder's: only `address` and `info` describe the statement *(S1)* |
| `vlean comparator --claim CLAIM [--config FILE] [--challenge-from-export FILE]` | builds the challenge module, derives the theorem's address and info and the permitted axioms' addresses from it, verifies the claim from `E` and enforces the axiom list on every opening; the config has the shape of the Lean FRO's Comparator; its `--json` output is the verdict only. The configuration is the project's `comparator.json`, or the file `--config` names *(run in Phase 1 with a file written for the check)*. It must give `challenge_module` and `solution_module` as strings, a `theorem_names` list that is not empty, and `permitted_axioms` as a list of names, which may be empty. The solution module is never read or built: a project with no such module passes *(run)*. Unknown keys draw a warning; `definition_names`, `external_kernels` and `enable_nanoda` are refused. Each name in `theorem_names` must be a theorem and each permitted name an axiom in the export, and every theorem needs an opening with exactly its address and info. Exit code 2 for a configuration or start-up error, 1 for a failed build or export and for any rejection *(read in `crates/vlean-cli/src/comparator.rs` at `47a8e7a`)* |
| `vlean inspect FILE [--depth N] [--full] [--json] [--base FILE]...` | the tree: path, root digest, declaration count, height and first and last name of each node down to depth N; does not authenticate the proof; `--depth` shortens the output and not the work; a publication with a base needs `--base`; a leaf is known there by its place and name, not by its address *(S2)* |
| `vlean prove`, `plan`, `aggregate`, `rearrange` | proving side; not used by quoderat |

Exit codes: 0 success, 1 rejected input or failed check, 2 bad invocation. A failed verification prints only the rejected verdict on stdout, `{"result":"rejected"}`, and the reason as one line of free text on stderr. `vlean comparator` also exits 1 with `rejected` when the project fails to build *(S1)*, and when a permitted axiom is not in the export it was given: `permitted axiom "propext": unknown accepted axiom`, for a claim that `vlean verify` accepts *(Phase 1, at `47a8e7a`, with a claim proved here from `tests/lean/IdProof.ndjson`)*. Read at `47a8e7a` in `crates/vlean-cli/src/main.rs`: every comparator error but a failure to start is printed as `rejected`.

`vlean --version` prints `vlean 0.0.0`, at `47a8e7a` and at a commit with other keys alike, so it cannot name a build. No command prints the embedded keys *(S1)*.

`comparator` and `hash --module` build the user's Lean project with the caller's privileges and no sandbox, as their text says. Building a Lean project runs its code (THREATS T16).

## 6. What "accepted" means

The JSON success object has `result`, `conditional`, `before`, `after`, `initial`, `assumed_axioms_missing_self` and `proven` (DESIGN §10.10, "What verification establishes").

- `conditional` is true exactly when the before root differs from `E`.
- **A conditional claim is not accepted on its own.** When the before root is not `E`, `verify` needs `--initial` naming a publication or list with that root, and rejects without it.
- `initial.basis` is `empty` or `trusted`. With `trusted`, the listed entries were assumed, not proved.
- `proven` lists each opening's address, info digest and actual axiom addresses, with a `premise` flag.

**An unconditional acceptance is: exit 0, `result` accepted, `conditional` false, `initial.basis` empty, `assumed_axioms_missing_self` empty, the expected address in `proven` with `premise` false, and its axioms within the allowed set.** Anything else must be reported as what it is.

To check a theorem, in their words and ours (README; DESIGN §7.6): compute its address from your own export, check the axiom list, verify the path to the proven root, and check that the before root is `E`. The verifier does the last three. The first is the user's, and it is what ties the address to a statement. Their text adds that verification does not validate the meaning of addresses a publisher chose, and that for a claim about one interface the info digest should be compared as well as the address. `vlean comparator` does both comparisons itself.

## 7. The published examples

Produced on 26–27 December 2026 UTC at `f8deaed74`, with the key pins of their PR #75 at `ac2aed39a` (gpu). A verifier must be built with those pins to accept them.

| | Mathlib | Riemann hypothesis |
|---|---|---|
| Declarations | 739,452 (Lean 4.36 Mathlib export, with Init and Std) | 38,906 new, on the Mathlib tree; 170,410 of the export's 209,316 were already there |
| Recording through publication, one RTX PRO 6000 | 2,529.04 s | 1,492.11 s |
| Publication file | `ex/mathlib/Mathlib.vlean.gz`, Git LFS, 142,295,658 bytes | `ex/riemann-hypothesis/riemannHypothesis.vlean.tar.gz`, 7,298,774 bytes |
| Starts from | the empty tree | the Mathlib publication, as its base |
| Standalone claim | — | `riemannHypothesis.vclaim`, 446,898 bytes |

Identifiers, as read:

- Mathlib publication root: `084ec02d5f6f05d4519ba5ab1c796e6074e1bdc65bbf960f19fe5afa51875979`
- SHA-256 of the uncompressed `Mathlib.vlean`: `824c86f34648309ad05ba443fb106603aa1e1b51bc412aecf544efe8258cec60`
- SHA-256 of `Mathlib.vlean.gz` (its LFS object id): `d10b24a9c68a70014c23aa039a1a43d2a9d39a6b1190668b9dbca385e34705d9`
- Address of `riemannHypothesis`: `3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d`, with axioms `Classical.choice`, `Quot.sound`, `propext`
- The three axiom addresses used in `ex/mathlib/README.md`: `060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc`, `194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8`, `76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4`. In that order they are `Classical.choice`, `Quot.sound` and `propext`, derived with `vlean hash` from the example project *(S1; [axioms.md](axioms.md))*.

**Read from the file** at `5be3cca`:

- The claim `riemannHypothesis.vclaim` has SHA-256 `8313b829ed47024aeed228432bfbc2e58aae0002f7df0fdbe6bff27c106debb2`. Its before root is `E` and its after root is `51d792b50e7ea6965e4851446fc3a3353d0885122e46706f6a58ce9d27f3f020`, the root of the two publications joined, not Mathlib's.
- It has four lines: a header of 226 bytes, one set of 230, one opening of 1,125 with a path of ten steps, and the proof of 445,313, which is base64 of about 334 KB. **The proof is 99.6% of the claim**, and it is the same for every claim opened from that publication. Leap's notes say the same from the other side: a claim is about 446 KB for the Riemann hypothesis and for a toy theorem alike.
- The example project pins `leanprover/lean4:v4.36.0` and Mathlib at `v4.36.0`, which its manifest resolves to `fc4f59e577feb1a4956671bc04ac18aaaf8cd842`.
- The verifying keys the verifier embeds are `crates/vlean-join/src/verifying_keys.bin`: 1,100,830 bytes, SHA-256 `06617653cae39c22d6714e5bbeda75b37811c54cc6acead3c641b74635a5f476`. This is a candidate name for a verifier build (D6). Beside it, `crates/vlean-join/tests/join/tests/production_key_pins.json` holds the pins of the four keys as text. It has not changed since `02db6c89` (2026-12-25), 353 commits before `47a8e7a`: many commits share one set of keys *(S1)*.

**Run in Phase 1** at `47a8e7a` ([results](results/phase1-2026-12-31.md)):

- **A published address can be reproduced from a statement written elsewhere.** A project of our own, pinned at Mathlib `v4.36.0`, states the fundamental theorem of algebra under Mathlib's name `Complex.exists_root`, with the imports of Mathlib's own file and `sorry` for the proof. `vlean hash` gives it `00b18f3e4d5565104de3240b16366305609bc9a546b40d9746e59ac056b256aa`, the address of that declaration in the published Mathlib proof, and `vlean comparator` accepts the stored claim against it. The publication was made from a later Mathlib commit than the tag (above), so this holds for this statement and is not a promise for every one.
- The imports matter. The statement was elaborated with the same modules in scope as in Mathlib's file, so that instance search finds the same terms. Addressing is syntactic (§2), and a statement elaborated with fewer imports could differ in a term that means the same.
- Both published files can be had from GitHub at a pinned commit, and what comes is what upstream's README names: `Mathlib.vlean.gz` in 10 s, unpacking to the stated SHA-256, and the Riemann hypothesis archive in 1.6 s.
- `vlean open` for a declaration that is only in a publication's base succeeds without `--base` when the base lies beside the publication as a `.vlean` file: the sibling search of §3. The claim then has the joined root, and is 447,621 bytes where the same declaration opened from Mathlib's own publication is 575,782.

**Measured in S2** at `47a8e7a`, on a laptop ([results](../spikes/s2/RESULTS.md)):

- `Mathlib.vlean` is 374,578,817 bytes unpacked, in 1,478,914 lines: 739,452 leaves, 739,451 nodes, 9 sets, the header and a proof line of 573,546 bytes. Leaf lines are 97% of the file, 493 bytes each on average.
- `riemannHypothesis.vlean` is 19,257,085 bytes unpacked (SHA-256 `86ce4a390b08d61ab0f26b333466133fec4d5d3cf21f42723446c5900568a253`): one `base` record naming Mathlib's root, 8 sets, 38,906 leaves and a proof line of 445,314 bytes. **The proof line of the joined publication is smaller than Mathlib's own.**
- Leaves of Mathlib's tree sit 9 to 22 steps below its root, 21 at the median. The tree is not balanced. Under the joined root, Mathlib's tree is the left child and its leaves are one step deeper.
- In Mathlib's publication every display name and every address is on one leaf. Its nine axiom sets use four axiom addresses: the standard three and `sorryAx`, which only its own leaf rests on. Under the joined root, 1,114 names have two leaves with two addresses, one in each layer.
- `vlean open` for one Mathlib declaration: 14 s, 659 MiB, a claim of 575,911 bytes with an opening of 1,907. Each further selector in the same call: 12.5 ms and about 1,900 bytes. The claim opened for `riemannHypothesis` from its publication is the published claim, byte for byte, in 0.75 s.
- `vlean inspect Mathlib.vlean --json`: 33 s, 1.17 GiB, 370 MB of JSON for 1,478,903 nodes. The digests alone are 47 MB.
- 24,454 of Mathlib's leaves, 3.3%, are inductive types, constructors or recursors.

Other figures (gpu): the two runs cost about $2.30 of GPU time; a CPU aggregation joining the two publications took 37.11 s; the CPU CLI accepted 17 Mathlib addresses under strict publication checking in 943.63 s. The README says both examples run on a CPU.

Their figures for the verifier (vlean#90, merged before `5be3cca`): `vlean verify` on the Riemann hypothesis claim takes 0.02 s and 10 MB now that the keys are embedded, where it took 5.8 s and 725 MB. Ours agree: 0.03 s and 10,372 kB of resident memory at `47a8e7a`, and 5.3 s and 724,960 kB with a binary from before the keys were embedded *(S1)*. Hashing the statement takes 1.1 s. The statement's address depends on 4,535 declarations, an export of 11 MB without proofs, against 352 MB for the full export (leap-notes, `plan.md`).

The Riemann hypothesis statement is Mathlib's `RiemannHypothesis` (`ex/riemann-hypothesis/Challenge.lean`), and the permitted axioms are the standard three (`comparator.json`). The proof is a compact formalisation of Levent Alpöge's, per that example's README.

## 8. What it assumes

- The security target is 100 bits, with SWIRL's production settings. The soundness argument is formalised in Lean and assumes ideal recursive knowledge extraction for the proof system, binding verification keys, and Poseidon2 as an ideal permutation. Its main theorem bounds by q / 2^124 the chance that an adaptive prover, starting from the empty root, gets the verifier to accept a theorem whose statement and dependencies have no joint model in a fixed set-theoretic universe, where q counts permutation queries (README, "Security"). The blog adds its scope: one proof tree from the empty root, with any subset of the three standard axioms. The model of Lean terms is con-leche's.
- By their own statement the bound does not cover concrete protocol errors, wire parsing, or the correspondence between the Rust and Lean encoders.
- The user also trusts Lean's elaborator and `lean4export` for the exported statement (DESIGN §5.4).
- Gaps the authors track in the open: a batch can admit a second declaration under a name that an indirect dependency already uses, which Lean's kernel would refuse (vlean#16, a documented residual); the low-level opening API leaves the axiom policy to its caller (vlean#36); soundness under renaming is still to be proved (vlean#97).
- **One tree, one kernel key.** The kernel key is fixed by the rules, the hashing specification and the pinned addresses of Lean's special declarations, which are Lean 4.36's. A tree cannot mix kernel keys (DESIGN §13 item 8, their decision 82), so each Lean version that changes a pinned declaration needs its own proof of Mathlib.
- The README describes early research code, written mostly by agents under close human supervision, with bugs and breaking changes to be expected. The repository gained more than six thousand commits in its first six weeks.
- No licence at `5be3cca`. vlean#99 merged on 2026-12-31 as `47a8e7a` and put VLean under the Apache License 2.0, the licence of Leap, Lean and con-leche: a `LICENSE` file, a `NOTICE`, a line in the README and a `license` field in every crate. It names `third_party/` as keeping its own licences and does not name the example files.

## 9. What it leaves open

- **Where publications live.** The blog's CI sketch commits statements and keeps the proof "in a separate place". Today Mathlib's publication is a Git LFS object in their repository. Leap's notes say in so many words that where users download vlean and Mathlib's proof is open, and list a place to get them among the things to do before Leap's VLean support lands (leap-notes, `succinct.md` and `plan.md`). Both are put into a cache folder by hand today.
- Finding a base by its root when it is not already on disk.
- Getting one theorem's claim without the whole publication. vlean#94 (open PR) gives each base a local index, the digests of its tree and the record of each name, kept as producer data under the file's SHA-256 in `~/.cache/vlean`: 86 MB for Mathlib, built in about 13 s by reading the whole file once.
- Finding out whether a claim for an address already exists anywhere.
- Checkers other than Lean's kernel.
- What a committed digest means. Their design leaves that to the consumer (DESIGN §7.6).

## 10. Where it is heading

All of this is from open pull requests and branch notes read on 2026-12-31. Treat it as direction, not fact.

- **Leap is the consumer.** Leap (`zksecurity/leap`, Apache-2.0) is a Lean toolchain written in Rust. The blog names native VLean support in Leap as a next step. On its branch `vlean-main` a theorem can take a claim in place of its proof, written `succinct theorem NAME : STATEMENT from "x.vclaim"`, with the path relative to the source file. The theorem then rests on one axiom, `VLean.sound`. Leap's kernel hashes the statement and asks a verifier, a separate process confined with seccomp and Landlock, whether the claim proves that hash. Stock Lean rejects such a theorem (leap#1656, leap#1657).
- **Claims become dependencies.** `leap succinct prove` makes a claim for chosen theorems on the user's CPU, on top of the published Mathlib proof, and `leap succinct open` writes a claim again from what the project has proved. Claims are committed with the sources. A project's own proofs live in `.lake/succinct/`, and Mathlib's proof, its index and `vlean` itself in `~/.cache/leap/succinct/v4.36.0/` (leap-notes, `succinct.md`). vlean#92 lets new theorems be proved on top of a theorem that only a claim proves. For large jobs `leap succinct prove --gpu HOST` runs VLean's prover on another machine over ssh (leap#1669, a draft of 2026-12-31). That machine is set up by a script of vlean#100, which takes Mathlib's proof from the VLean repository through Git LFS.
- **The author's picture of a claim** is a proof with an opening that a server may hand to a light client for cheap verification (vlean#92, his comment of 2026-12-30).
- **Lean versions.** Leap is already on Lean 4.37. Moving VLean there changes seven pinned addresses and one 64-byte commitment in the keys, and needs a new Mathlib proof, about 42 minutes on one rented GPU. Lean 4.38 changes kernel rules and the export format, which is more work. Their recommendation is a list of accepted keys in one verifier, and one library per Lean version (leap-notes, `lean-versions.md`).
- **The branch `leap-succinct`** of VLean carries vlean#92, #93 and #94 together.
- **Later the same day** (read at 14:55 UTC). `main` is `8fa085a3`: three test files changed since `47a8e7a`, nothing in the verifier or its keys. vlean#102, opened at 14:30 UTC, removes the vendored Lean kernel and proves on the stock OpenVM CPU engine. Its notes say the four verification keys come out byte for byte the same, and that the CPU verifier still accepts the published example. If it merges as described, claims and keys are untouched.
- **That evening** (read at 19:21 UTC). vlean#102 merged at 17:18 UTC as `0a94f8e8`. Of the 74 files changed since `47a8e7a` none is the keys file, the published claim or `LICENSE`: each is the same blob as before. `third_party/` is gone and `NOTICE` lost its sentence about it. Not rebuilt here: the spikes still run the binary of `47a8e7a`. vlean#103, opened the same day, adds `vlean wrap`, a zero-knowledge proof that a Join runs from the empty tree to a given root, behind a build feature and with keys of its own. Open, and read from its description only.

What follows for quoderat: the gap it fills is one upstream names; a lookup by address becomes a build-time need once claims are dependencies; formats, keys and addresses will all change within weeks, so records must name their versions and VLean's bytes must stay opaque to us; and an address means little without the toolchain and library revision it came from.

## 11. Not yet known

- Time and memory for `vlean open` with vlean#94, which has not merged.
- What `vlean verify --export` needs to confirm an inductive type, constructor or recursor.
- Which Mathlib commit the published proof was made from.
