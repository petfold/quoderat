# VLean: the facts this design rests on

Read from `zksecurity/vlean` at commit `5be3cca` (2026-12-30) and from the blog post of 2026-12-27. **Nothing here has been reproduced.** S1 and S2 reproduce it. Where VLean and this file disagree, VLean is right: correct this file and note the commit.

This is a digest in our own words, with pointers. VLean's repository carries no licence (D4), so do not paste its text or code here.

Pointers: `README` is their README.md, `DESIGN §n` their DESIGN.md, `gpu` their docs/gpu-proving.md, `hashing` their docs/hashing.md, `ex/…` their examples directory.

## 1. What VLean proves

A short cryptographic proof that a set of Lean 4 declarations has a typing derivation under Lean's kernel rules, starting from nothing (README; DESIGN §1).

- The kernel's rules are written as purpose-built circuits on OpenVM's proof system. There is no zkVM and no guest program. The prover supplies a derivation as witness tables and the circuit checks each row against one rule (DESIGN §1).
- Three circuits: **Kernel** checks a batch of declarations assuming its imports; **Link** shows the imports are already in the tree and appends the new leaves; **Join** combines proofs recursively and lets the tree be rearranged or pruned (README).
- Input is `lean4export` output, NDJSON, format 3.1.0 (DESIGN §3.3).
- Declared non-goals: zero knowledge, anything above the kernel, `unsafe` and `partial` declarations, on-chain verification for now (the first verifier is native Rust; an EVM wrapper is a later option), and reproducing the C++ kernel's search strategy (DESIGN §2).

## 2. Addresses

An address identifies a declaration by its Lean name and its content, including the addresses of everything it mentions (DESIGN §5.1, §6).

- A digest is eight BabyBear field elements, written as 64 lowercase hex digits. The hash is Poseidon2 over BabyBear (DESIGN §6.1; wire format in §10.10). It is not keccak, so an address is not a Swarm reference.
- **Names are part of the address.** Two declarations with identical bodies and different names have different addresses (DESIGN §6.3).
- **Theorems are addressed by name and statement only.** The proof term is left out, so two proofs of one statement share an address (README; DESIGN §6.3).
- Definitions include their body. Opaque constants keep their value in the address. Members of an inductive block are addressed through the block (DESIGN §6.3).
- Addressing is syntactic. Terms and universe levels are not normalised. Binder names and binder info are dropped (DESIGN §6.2).
- Each declaration also has an **info digest** (its interface) and an **axiom set**: the sorted addresses of the axioms it depends on, transitively. The same statement can appear under two axiom sets, as two leaves with one address. The user picks the leaf whose axioms they accept (DESIGN §6.3–6.4).
- A leaf commits to the triple of address, info digest and axiom-set digest, called the **core** (DESIGN §6.5).

## 3. Roots, publications and bases

- Checked declarations are leaves of a Merkle tree of free shape. A proof has a **before root** and an **after root** and states: if every entry under the before root is valid, so is every entry under the after root (DESIGN §1, §7).
- `E` is the root of the empty tree. A proof from `E` is unconditional. Any other before root is a set of assumptions.
- Proofs compose by replacing a subtree, so a library proved by someone else can be built on without re-proving it (DESIGN §1).
- A **publication** carries one proof, its two roots, and the after layout needed to derive openings. It may reference one **base**, a separately stored subtree, by that base's after root (DESIGN §7.6, §10.10).
- A base is resolved by after root among explicit `--base` files first, then among sibling `.vlean` and `.vlist` files of the referring file. Candidates are checked by recomputing the root. A proof is never selected by filename or display name (DESIGN §10.10, "Layers and openings").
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
- The reader is strict: unknown versions, kinds, records or fields, unused or duplicate sets, non-canonical digests and trailing data are all rejected.
- The display name "is a lookup hint" in their words and proves nothing about identity.

What this means for us: leaves can be listed by reading a publication line by line, and a claim is plain text assembled from a header, sets, openings and a proof. S6 tests whether a claim we assemble is accepted by the stock verifier.

## 5. The command line

From DESIGN §10.10 ("Command line"). All commands accept `--json`.

| Command | Use to us |
|---|---|
| `vlean open PUB SELECTOR... -o CLAIM [--base FILE]...` | extract openings; a selector is a display name, `address=H` or `core=H`; several selectors give one claim with several openings |
| `vlean verify CLAIM --address H... (--no-axioms \| --allow-axiom H... \| --allow-any-axioms)` | check a claim; the core of quoderat's `check` |
| `vlean hash NAME (--export FILE \| --module MOD [--project DIR])` | compute an address from a statement |
| `vlean comparator --claim CLAIM [--config FILE] [--challenge-from-export FILE]` | check a claim against a challenge statement and permitted axioms, in the shape of the Lean FRO's Comparator config |
| `vlean inspect FILE [--depth N] [--full]` | print a publication's tree |
| `vlean prove`, `plan`, `aggregate`, `rearrange` | proving side; not used by quoderat |

Exit codes: 0 success, 1 rejected input or failed check, 2 bad invocation. A failed verification prints only the rejected verdict on stdout and the reason on stderr.

## 6. What "accepted" means

The JSON success object has `result`, `conditional`, `before`, `after`, `initial` and `proven` (DESIGN §10.10).

- `conditional` is true exactly when the before root differs from `E`.
- `initial.basis` is `empty` or `trusted`. With `trusted`, the listed entries were assumed, not proved.
- `proven` lists each opening's address, info digest and actual axiom addresses, with a `premise` flag.

**An unconditional acceptance is: exit 0, `result` accepted, `conditional` false, `initial.basis` empty, the expected address in `proven`, and its axioms within the allowed set.** Anything else must be reported as what it is.

To check a theorem, in their words and ours (README; DESIGN §7.6): compute its address from your own export, check the axiom list, verify the path to the proven root, and check that the before root is `E`. The verifier does the last three. The first is the user's, and it is what ties the address to a statement.

## 7. The published examples

Produced on 26–27 December 2026 UTC at `f8deaed74`, with the key pins of their PR #75 at `ac2aed39a` (gpu). A verifier must be built with those pins to accept them.

| | Mathlib | Riemann hypothesis |
|---|---|---|
| Declarations | 739,452 (Lean 4.36 Mathlib export, with Init and Std) | 38,906 new, on the Mathlib tree |
| Recording through publication, one RTX PRO 6000 | 2,529.04 s | 1,492.11 s |
| Publication file | `ex/mathlib/Mathlib.vlean.gz`, Git LFS, 142,295,658 bytes | `ex/riemann-hypothesis/riemannHypothesis.vlean.tar.gz`, 7,298,774 bytes |
| Starts from | the empty tree | the Mathlib publication, as its base |
| Standalone claim | — | `riemannHypothesis.vclaim`, 446,898 bytes |

Identifiers, as read:

- Mathlib publication root: `084ec02d5f6f05d4519ba5ab1c796e6074e1bdc65bbf960f19fe5afa51875979`
- SHA-256 of the uncompressed `Mathlib.vlean`: `824c86f34648309ad05ba443fb106603aa1e1b51bc412aecf544efe8258cec60`
- SHA-256 of `Mathlib.vlean.gz` (its LFS object id): `d10b24a9c68a70014c23aa039a1a43d2a9d39a6b1190668b9dbca385e34705d9`
- Address of `riemannHypothesis`: `3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d`, with axioms `Classical.choice`, `Quot.sound`, `propext`
- The three axiom addresses used in `ex/mathlib/README.md`: `060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc`, `194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8`, `76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4`. Which is which is not stated there; S1 finds out.

Other figures (gpu): the two runs cost about $2.30 of GPU time; a CPU aggregation joining the two publications took 37.11 s; the CPU CLI accepted 17 Mathlib addresses under strict publication checking in 943.63 s. The README says both examples run on a CPU.

The Riemann hypothesis statement is Mathlib's `RiemannHypothesis` (`ex/riemann-hypothesis/Challenge.lean`), and the permitted axioms are the standard three (`comparator.json`). The proof is a compact formalisation of Levent Alpöge's, per that example's README.

## 8. What it assumes

- The security target is 100 bits. The soundness argument is formalised in Lean and assumes ideal recursive knowledge extraction for the proof system, binding verification keys, and Poseidon2 as an ideal permutation (README, "Security").
- By their own statement the bound does not cover concrete protocol errors, wire parsing, or the correspondence between the Rust and Lean encoders.
- The user also trusts Lean's elaborator and `lean4export` for the exported statement (DESIGN §5.4).
- The README describes early research code, written mostly by agents under close human supervision, with bugs and breaking changes to be expected.
- No licence file and no `license` field in the Cargo manifests at `5be3cca`.

## 9. What it leaves open

- Where publications live. The blog's CI sketch commits statements and keeps the proof somewhere else. Today Mathlib's publication is a Git LFS object in their repository.
- Finding a base by its root when it is not already on disk.
- Getting one theorem's claim without the whole publication.
- Checkers other than Lean's kernel.
- What a committed digest means. Their design leaves that to the consumer (DESIGN §7.6).

## 10. Not yet known (S1, S2)

- The uncompressed size of `Mathlib.vlean`, its record counts, and the size of its proof record.
- Time and memory for `vlean open` on one, ten and a thousand selectors.
- How a built binary reports its embedded key pins, and so how we name a verifier build (D6).
- Build time and requirements for the CLI on an ordinary machine.
- Whether a claim assembled outside `vlean open` is accepted (S6).
