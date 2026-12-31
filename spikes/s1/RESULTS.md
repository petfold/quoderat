# S1 — Build and verify: results

Run on 2026-12-31, from 12:31 UTC. Everything here was **run** on the machine below unless a line says it was read.

## Setting

| | |
|---|---|
| Machine | Intel Core i7-6700HQ, 4 cores and 8 threads, 14 GiB RAM, 4 GiB swap, no GPU in use |
| OS | Ubuntu 26.04.1 LTS, Linux 7.0.0-56 |
| vlean | `47a8e7ae6b3e16724cedfbb5407c5fa7fe36cf96` (S0 chose it), checked out at `../vlean` |
| Rust | 1.100.0, the toolchain `rust-toolchain.toml` pins, installed by `rustup toolchain install` in the checkout |
| Lean | 4.36.0 through Elan 4.4.0, the version the example project pins |
| swarmfs, recordstore, Bee | not used in this spike |

Memory is the maximum resident set size that `/usr/bin/time -v` reports for the largest process. Memory and directory sizes are in binary units (MiB, GiB); file sizes are in bytes.

VLean's files stayed in its own checkout. The altered copies the controls need, and the copy of the example project for step 8, are under `~/.local/share/quoderat/spikes/s1/`, outside this repository (D4).

## 1. Checkout

`GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/zksecurity/vlean.git ../vlean` took 19 s and 371 MiB: 216 MiB of history and 155 MiB of files, with the Mathlib publication left as its LFS pointer. `HEAD` is `47a8e7a`, the head of `main`.

## 2. Build

```
cd ../vlean
rustup toolchain install          # reads rust-toolchain.toml: 1.100.0, 27 s, 1.5 GiB
cargo build --release --locked --bin vlean
```

| | |
|---|---|
| Wall time | 4 min 9 s (1,624 s of CPU over 8 threads), crates downloaded in that time |
| Peak memory | 1.08 GiB, the largest single compiler process |
| Result | exit 0, no warnings, 296 packages in the lock file |
| Binary | `target/release/vlean`, 281,555,536 bytes with the debug information its release profile keeps; 27,516,976 stripped; 10,087,563 stripped and gzipped |
| Links against | libc, libm and libgcc only |
| `target/` | 1.8 GiB |

Nothing else was needed: no Lean, no GPU, no extra system package. The README's two lines are the whole recipe.

## 3. The published claim verifies

The file first, with `sha256sum` and `wc -c`: `examples/riemann-hypothesis/riemannHypothesis.vclaim` is 446,898 bytes with SHA-256 `8313b829ed47024aeed228432bfbc2e58aae0002f7df0fdbe6bff27c106debb2`, as VLEAN §7 says.

```
vlean verify examples/riemann-hypothesis/riemannHypothesis.vclaim \
  --address 3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d \
  --allow-axiom 060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc \
  --allow-axiom 194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8 \
  --allow-axiom 76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4 \
  --json
```

Exit code 0, nothing on stderr, 0.03 s of wall time and 10 MiB of peak memory (10,372 kB). Lean was not involved. Standard output, reformatted:

```json
{
  "result": "accepted",
  "conditional": false,
  "before": "4eb417df5e6350e323b8fc7a1cdbe1f76c4be3d866b5e0a153ca947f2382ad07",
  "after": "51d792b50e7ea6965e4851446fc3a3353d0885122e46706f6a58ce9d27f3f020",
  "initial": {"basis": "empty", "trusted": []},
  "assumed_axioms_missing_self": [],
  "proven": [
    {
      "address": "3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d",
      "info": "6baeb7c55e98c23b54fc37744948fba609fcc34f3434572c7152f0f565548dc3",
      "axioms": [
        "060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc",
        "194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8",
        "76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4"
      ],
      "premise": false
    }
  ]
}
```

Against the definition of an unconditional acceptance in VLEAN §6, each condition holds: exit 0; `result` is `accepted`; `conditional` is false; `initial.basis` is `empty`; `assumed_axioms_missing_self` is empty; the address asked for is in `proven` with `premise` false; and its three axioms are the three allowed. The before root is the root of the empty tree.

What this run establishes, in the terms of DESIGN §2: this binary, with the keys of step 5 below, accepted a claim that the declaration at address `3ce705e0…fb3891d` has a derivation from the empty tree under those three axioms. It does not by itself tie that address to a statement. Step 7 does that.

Upstream's figures for this step were 0.02 s and 10 MB (VLEAN §7). Ours agree.

## 4. Controls

```
python3 spikes/s1/controls.py
```

The script writes each variant outside this repository and runs the same `vlean verify … --json` on it. Rows expected to exit 1 are the controls. Three rows are not controls and are marked so.

| # | Variant | Exit expected | Exit | `result` | Reason on stderr | As expected |
|---|---|---|---|---|---|---|
| 0 | as published | 0 | 0 | accepted | | yes |
| 1 | wrong address: last digit changed | 1 | 1 | rejected | requested address missing: 3ce7…8910 | yes |
| 2 | wrong address: the info digest given as the address | 1 | 1 | rejected | requested address missing: 6bae…8dc3 | yes |
| 3 | axiom 1 of 3 left out of the allowed list | 1 | 1 | rejected | axiom outside allowlist: 060a…3bbc | yes |
| 4 | axiom 2 of 3 left out of the allowed list | 1 | 1 | rejected | axiom outside allowlist: 194c…27c8 | yes |
| 5 | axiom 3 of 3 left out of the allowed list | 1 | 1 | rejected | axiom outside allowlist: 76f1…9bc4 | yes |
| 6 | `--no-axioms` | 1 | 1 | rejected | axiom outside allowlist: 060a…3bbc | yes |
| 7 | `--allow-any-axioms` (not a control) | 0 | 0 | accepted | | yes |
| 8 | proof: one bit flipped in its first byte | 1 | 1 | rejected | proof line 4: CODEC_VERSION mismatch, expected: 3, actual: 2 | yes |
| 9 | proof: one bit flipped in its middle byte | 1 | 1 | rejected | proof line 4: root STARK: WhirError(MerkleVerify) | yes |
| 10 | proof: one bit flipped in its last byte | 1 | 1 | rejected | proof line 4: root STARK: WhirError(QueryPhasePoWInvalid) | yes |
| 11 | proof: last byte dropped | 1 | 1 | rejected | proof line 4: failed to fill whole buffer | yes |
| 12 | truncated: final LF missing | 1 | 1 | rejected | line 4: missing LF | yes |
| 13 | truncated: cut at half its length | 1 | 1 | rejected | line 4: missing LF | yes |
| 14 | truncated: no proof line | 1 | 1 | rejected | end of file after line 3: missing proof | yes |
| 15 | trailing: a blank line | 1 | 1 | rejected | invalid record on line 5, column 0: EOF while parsing a value | yes |
| 16 | trailing: the proof line a second time | 1 | 1 | rejected | line 5: data after proof | yes |
| 17 | trailing: an `empty` record | 1 | 1 | rejected | line 5: data after proof | yes |
| 18 | trailing: one byte after the last LF | 1 | 1 | rejected | line 5: missing LF | yes |
| 19 | CR before every LF | 1 | 1 | rejected | line 1: unexpected CR before LF | yes |
| 20 | CR before the last LF only | 1 | 1 | rejected | line 4: unexpected CR before LF | yes |
| 21 | a byte order mark first | 1 | 1 | rejected | invalid record on line 1, column 1: expected value | yes |
| 22 | opening: one digit of the first sibling digest changed | 1 | 1 | rejected | line 3: opening root mismatch | yes |
| 23 | opening: direction of the first step turned | 1 | 1 | rejected | line 3: opening root mismatch | yes |
| 24 | opening: another address written in, and asked for | 1 | 1 | rejected | line 3: declaration preimage mismatch | yes |
| 25 | set: one axiom removed, the other two allowed | 1 | 1 | rejected | line 3: opening root mismatch | yes |
| 26 | set: emptied, with `--no-axioms` | 1 | 1 | rejected | line 3: opening root mismatch | yes |
| 27 | header: one digit of the after root changed | 1 | 1 | rejected | line 3: opening root mismatch | yes |
| 28 | header: before root replaced by Mathlib's root | 1 | 1 | rejected | nonempty initial root requires --initial; use vlean aggregate with the base proof to produce an unconditional publication | yes |
| 29 | header: version 2 | 1 | 1 | rejected | line 1: missing or unsupported vlean header | yes |
| 30 | opening padded with spaces so that the proof starts at byte 4,096 (not a control) | 0 | 0 | accepted | | yes |

**All 28 controls were rejected**: the seven the runbook names and 21 more. Each run took between 2 and 34 ms.

What the resolver must take from this:

- **A rejection says little on stdout.** It is `{"result":"rejected"}` and nothing else. The reason is one line of free text on stderr, sometimes with the file's path in it. The report of DESIGN §6 has to capture stderr and print it as the verifier's reason.
- **Exit 1 with `rejected` covers different things**: a wrong address, an axiom outside the list, a damaged file, and a claim that starts from a tree other than the empty one (row 28). D14 already reports the last as `no result`; the resolver must read the header's before root itself and not rely on the exit code.
- **Row 7:** with `--allow-any-axioms` the verdict is still `accepted`, and the axioms each opening uses are in `proven`. That flag is never to be passed on a user's behalf.
- **Row 30 is a first answer for S6.** A claim whose opening line is padded with spaces inside the JSON object, so that the proof line starts on a 4,096-byte boundary, is accepted by the stock verifier. Form (a) of DESIGN §8 rests on this. S6 repeats it on claims of its own and checks the shared chunks.

## 5. Naming the keys

**The binary does not say which keys it has.** `vlean --version` prints `vlean 0.0.0`. The help of all nine commands was read and none prints the keys or a digest of them. `vlean inspect` refuses a claim.

**What the checkout has**, read with `sha256sum` and `git log`:

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `crates/vlean-join/src/verifying_keys.bin` | 1,100,830 | `06617653cae39c22d6714e5bbeda75b37811c54cc6acead3c641b74635a5f476` | the keys the verifier embeds, in the tree since `c1e8cf75` (2026-12-29, vlean#90) |
| `crates/vlean-join/tests/join/tests/production_key_pins.json` | 911 | `e403ded996871e2e890e664b17ba61513df8cdf1613d1b4a111d0e30a7d85996` | the pins of the four keys (kernel, Link and the two Join keys) as text, which tests compare the keys with |

The pins file last changed at `02db6c89` on 2026-12-25. It is the same file at `ac2aed39`, which upstream names for the pins, at `f8deaed7`, where the examples were made, and at every commit of `main` since: 353 commits by `git rev-list --count`. So **many commits share one set of keys**, and a commit alone names them poorly.

**A verifier with other keys**, to tell "wrong keys" from "bad claim". The commit before vlean#75 merged is `1d5665a7` (2026-12-21), where the pins file is another (`9fbd46fa…`). Built in a separate worktree with the same two commands (6 min 31 s beside other work, a binary of 272,214,248 bytes that also calls itself `vlean 0.0.0`), and given the published claim with the flags of step 3:

```
exit code 1
stdout    {"result":"rejected"}
stderr    "…/riemannHypothesis.vclaim" proof line 4: root key pair at 1
```

It took 5.3 s and 708 MiB (724,960 kB), because that commit derives its keys on every run. Embedding them came with vlean#90.

So wrong keys and a bad claim give **the same exit code and the same standard output**. Only the reason differs: `root key pair at 1` here, against `root STARK: WhirError(…)` and the like for a damaged proof (step 4, rows 8 to 11). That text is not a documented interface, and one direction was tried: an older verifier on a newer claim.

**For D6.** The observations support the leaning, with one addition:

- *Name* a verifier by the SHA-256 of its keys file together with a commit that carries it: `keys 06617653…f476, vlean 47a8e7a`. The same hash means the same keys. A different hash need not mean different keys, since the file's layout could change.
- *Test* with a probe: a claim known to verify under those keys. The published claim is one (SHA-256 `8313b829…debb2`), and no smaller one can exist, because every claim carries the same 445 KB proof. A binary that accepts the probe has the keys, whatever it calls itself.
- *New:* **use the probe to sort rejections.** When the verifier rejects a fetched claim, run the probe for the keys that claim's record names. If the probe is accepted, the rejection is about the claim: `rejected`. If the probe is rejected too, the keys do not match: `no result`. That costs 30 ms and needs no reading of stderr.

## 6. The three axioms

With Elan on the path, in `../vlean`, after `lake exe cache get` in the example project (step 7 has its cost):

```
vlean hash propext          --module Challenge --project examples/riemann-hypothesis --json
vlean hash Classical.choice --module Challenge --project examples/riemann-hypothesis --json
vlean hash Quot.sound       --module Challenge --project examples/riemann-hypothesis --json
```

| Name | Address | In VLEAN §7's list |
|---|---|---|
| `propext` | `76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4` | the third |
| `Classical.choice` | `060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc` | the first |
| `Quot.sound` | `194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8` | the second |

Each prints `kind` (`axiom`), `address`, `info`, `axioms` (the axiom itself) and `core`. The first call took 57 s, 14 of them Lean building `Challenge`. The next two took 6.5 s each. Peak memory was 3.2 GiB. [docs/axioms.md](../../docs/axioms.md) has the table with the info digests.

## 7. The comparator

**Cost of the first run.** The README says that Lake builds the statement on the first run. Left to itself Lake would compile the part of Mathlib that the statement imports. Not tried. Mathlib's prebuilt files were fetched first, as Lean users do:

```
cd ../vlean/examples/riemann-hypothesis
lake exe cache get      # 7 min 24 s; .lake grows to 7.4 GiB; ~/.cache/mathlib grows by 0.5 GiB
```

The Lean 4.36.0 toolchain was already installed, at 3.1 GiB.

**The run**, in that directory:

```
$ vlean comparator --claim riemannHypothesis.vclaim --json
{"result":"accepted"}                                   # exit 0, 30.8 s, 3.5 GiB peak

$ vlean comparator --config comparator.json --claim riemannHypothesis.vclaim
Theorem riemannHypothesis 3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d axioms=[Classical.choice,Quot.sound,propext]
Result: accepted                                        # exit 0, 30.4 s
```

On stderr it prints `Challenge build sandbox: disabled`, the toolchain and exporter it uses, and Lake's own lines. The half minute is Lake checking 6,533 build jobs, the export, and the hashing. The verification inside it is the 30 ms of step 3.

So, on this machine and in this run, `vlean` built the statement in `Challenge.lean` (Mathlib's `RiemannHypothesis`, at Mathlib `v4.36.0` under Lean 4.36.0), derived its address and the addresses of the three permitted axioms from that project, and accepted the claim from the empty tree for exactly that address. That is the `computed` provenance of DESIGN §2. What `RiemannHypothesis` says is Mathlib's definition to read.

**The statement hashed on its own:**

```
$ vlean hash riemannHypothesis --module Challenge --project . --json      # exit 0, 41 s, 3.5 GiB peak
{"kind":"theorem",
 "address":"3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d",
 "info":"6baeb7c55e98c23b54fc37744948fba609fcc34f3434572c7152f0f565548dc3",
 "axioms":["060a036f…c33bbc","194c418f…7427c8","3efe3ed51b7b0704095b5aa803138e8e3e7433e066d6df8748f6d9fd69f2286e","76f1e97f…1e9bc4"],
 "core":"0deac6ca0c06fcf828bb7d1e0af9caf00687eeed43a269c3200dc3b551c401c8"}
```

`address` and `info` are those of step 3. **`axioms` and `core` are not the claim's.** The challenge proves its statement with `sorry`, so the hash of the challenge lists a fourth axiom, `3efe3ed5…f2286e`, which `vlean hash sorryAx` confirms is `sorryAx`, and its core is the core of that placeholder. From a challenge file the resolver may take `address` and `info` and nothing else.

**How it fails**, each with `--json`:

| Case | Exit | stdout | Reason on stderr |
|---|---|---|---|
| `propext` left out of `permitted_axioms` | 1 | `{"result":"rejected"}` | opening "riemannHypothesis" 3ce7…891d uses axiom "propext" 76f1…9bc4 outside permitted_axioms |
| a claim with one bit of the proof flipped | 1 | `{"result":"rejected"}` | proof line 4: root STARK: WhirError(MerkleVerify) |
| a claim with another address written in | 1 | `{"result":"rejected"}` | line 3: declaration preimage mismatch |
| a challenge module that does not exist | 1 | `{"result":"rejected"}` | error: unknown module `Nope`; lake build failed (exit status: 1) |
| a claim file that does not exist | 2 | nothing | No such file or directory |

**A build that fails is reported as `rejected`**, with exit code 1, like a claim that fails. The resolver must not pass that on as a rejection of the claim.

**For D15.** Confirmed: the comparator accepts the published claim against the statement, its JSON is the verdict alone, and `vlean verify --json` supplies the details. Three things to add to the decision:

- Take only `address` and `info` from `vlean hash` on a challenge.
- Run `vlean hash` before the comparator. If it succeeds the project builds, and a later `rejected` from the comparator is about the claim. Print the comparator's reason from stderr in any case.
- The cost on the user's side: half a minute and 3.5 GiB of memory for each run, 7.4 GiB of disk for Mathlib's build and 3.1 GiB for the toolchain.

One point for Phase 1 that D15 leaves open: which axiom flags the detail run of `vlean verify` gets. Never `--allow-any-axioms` (step 4, row 7). The addresses can come from `vlean hash` on each permitted name in the user's project, at 6.5 s a name, as in step 6.

## 8. A miss by version

A copy of the example project, outside both repositories, with two lines changed: `lean-toolchain` to `leanprover/lean4:v4.37.1`, and the Mathlib pin in `lakefile.toml` to `v4.37.1`, which is commit `58f6e1abecd1`. `Challenge.lean` is the same file. `lake update` fetched that Mathlib and its prebuilt files in 4 min 47 s (7.7 GiB). Then `vlean hash NAME --module Challenge --project . --json`, with the same `vlean`:

| | Lean 4.36.0, Mathlib `v4.36.0` | Lean 4.37.1, Mathlib `v4.37.1` |
|---|---|---|
| `riemannHypothesis`, address | `3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d` | `301a57de1e6bd0d428d273e853f079f73fca3cdd4aa2f0593155fd112f2416d6` |
| `riemannHypothesis`, info | `6baeb7c55e98c23b54fc37744948fba609fcc34f3434572c7152f0f565548dc3` | `5f1fcc1a19b3f7bb042bdf014adfc37136e91c2d0f0ec063404add4666422a81` |
| `propext` | `76f1e97f…1e9bc4` | the same |
| `Classical.choice` | `060a036f…c33bbc` | the same |
| `Quot.sound` | `194c418f…7427c8` | the same |
| `sorryAx` | `3efe3ed5…f2286e` | the same |

**The same source has another address.** The four axioms keep theirs, with the same info digests.

- `vlean hash` does not object to the newer Lean. It exits 0 with no warning and gives the other address. Nothing tells the user that their build is not the publisher's.
- `vlean comparator` in that project, given the published claim, exits 1 with `{"result":"rejected"}` and the reason `missing opening for the statement of "riemannHypothesis" (address 301a57de…2416d6, info 5f1fcc1a…422a81)`. `vlean verify` with that address says `requested address missing`.
- So the stock tools answer `rejected` where the fact is that the user's build differs from the publisher's. This is THREATS T15 as it happens, and it will be the common case: Mathlib's master is two Lean versions past the published proof (S0).
- The resolver avoids it by its order of work. It looks up the address that its own `vlean hash` gave, finds no claim, and reports a miss with the publication's origin beside the user's pins (DESIGN §6). It never hands the comparator a claim for another address.
- Which definition under the statement changed is not known. Finding it needs the addresses of the statement's closure on both sides (DESIGN §9).

The first hash in the new project took 94 s, with Lean building `Challenge` under the new toolchain. The axioms took 5.6 s each.

## What S1 settles

**Pass.** Step 3 returned an unconditional acceptance as VLEAN §6 defines it. All 28 controls were rejected. The keys have a name and a test.

| Decision | What S1 gives |
|---|---|
| D6, naming a verifier build | Narrowed here, and closed by Peter that evening as proposed. Name: SHA-256 of the keys file with a commit that carries it. Test: a probe claim. New: run the probe to tell a rejection from a mismatch of keys (step 5). The binary itself reports nothing, so the request in vlean#101 for a way to print the pins stands. |
| D14, only claims from the empty tree | Supported: the verifier refuses a claim with another before root unless `--initial` is given (step 4, row 28). |
| D15, the comparator gives the verdict | Confirmed, with three additions (step 7). Peter closed it that evening with them. |
| D9, padded claims | A first yes: padding inside the opening line is accepted (step 4, row 30). S6 does it properly. |
| THREATS T15, a miss that looks like "not proved" | Observed. The stock tools say `rejected` for a miss by version (step 8). |

What a new user needs, from these runs: for a claim and an address, a 371 MiB clone, a 1.5 GiB Rust toolchain, four minutes of building and 1.8 GiB of build output, and then 30 ms a claim. For a statement, also Lean (3.1 GiB) and Mathlib's build (7.4 GiB), and half a minute a run.

VLEAN.md was corrected in the same commit where these runs differ from what was read: the flags of `verify`, what `hash` prints for a challenge, the comparator's exit code on a failed build, and which axiom has which address.

Not done here, and left for later spikes: `vlean open` and the publications (S2), a claim of our own making (S6), and anything on Swarm (S3).
