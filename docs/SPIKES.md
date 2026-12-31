# Phase 0 spikes

Six experiments. Each is throwaway code under `spikes/<id>/` with a `RESULTS.md` beside it. The result is the deliverable, not the code. When a spike closes a decision, update `DECISIONS.md` in the same commit. When it contradicts `VLEAN.md`, correct that file too.

Ground rules for all six:

- **Local only.** VLean's files and anything derived from them stay on this machine and a local Bee until D4 closes. No mainnet uploads.
- **No spending** without asking Peter. Use swarmfs's `plan_*` calls, which only answer questions, for every postage estimate.
- **Record the setting.** Each `RESULTS.md` starts with the machine (CPU, RAM, disk), the OS, and the commit of `vlean`, swarmfs, recordstore and Bee.
- **Order.** S1 first. S2 and S3 can run in parallel. S4 needs S2's listing. S5 needs S1, S3 and S4. S6 needs S2.

---

## S1 — Build and verify

**Question.** Does the published Riemann hypothesis claim verify on an ordinary CPU-only machine, with a binary we built, and how do we name that binary?

**Why it comes first.** Everything else assumes a working verifier. Nothing in `VLEAN.md` has been run.

### Protocol

1. Clone `zksecurity/vlean` outside this repository. Record `HEAD`. Start from the commit the published examples name if `HEAD` no longer accepts them (VLEAN §7).
2. Install the pinned Rust toolchain and build as their README says: `cargo build --release --locked --bin vlean`. Record build wall time, peak memory and binary size.
3. Verify the standalone claim directly, without Lean installed:
   `vlean verify examples/riemann-hypothesis/riemannHypothesis.vclaim --address <address of VLEAN §7> --allow-axiom <a> --allow-axiom <b> --allow-axiom <c> --json`
   Record wall time, peak memory and the full JSON.
4. **Controls.** Each must exit 1: a wrong address; one axiom left out; `--no-axioms`; one byte flipped in the proof record; the file truncated; a trailing extra line.
5. **Name the build.** Find how the binary reports its embedded key pins or version (their DESIGN §10.5; try `--version` and `--json` output). Propose the identifier for D6.
6. **Axioms.** With Elan installed, produce an export containing `propext`, `Classical.choice` and `Quot.sound` and run `vlean hash` on each. Match them to the three addresses in VLEAN §7. Start `docs/axioms.md`: toolchain, export command, name, address.
7. **Optional, heavier.** `vlean comparator --claim riemannHypothesis.vclaim` in the example directory, which makes Lake build the challenge statement against Mathlib. Record time and disk. Then `vlean hash riemannHypothesis --module Challenge --project .` and compare with the address of step 3.

### Output

`spikes/s1/RESULTS.md`: the build recipe that worked, timings, the JSON, the control table, the verifier identifier, the axiom table. D6 closed or narrowed.

**Pass.** Step 3 returns an unconditional acceptance as VLEAN §6 defines it, all controls are rejected, and we can name the build.

---

## S2 — Anatomy of a publication

**Question.** What is in a publication, what does opening one theorem cost today, and can we list every declaration?

### Protocol

1. Fetch the Mathlib publication with Git LFS and unpack it as `examples/mathlib/README.md` says. Check both SHA-256 values of VLEAN §7. Record compressed and uncompressed sizes.
2. Stream the file once in Python, line by line. Count records by `k`. Record the size of the `proof` record, the number of `set` records, and the distribution of line lengths for `leaf`.
3. From the same pass, write a listing: display name, address, info digest, axiom addresses. Count distinct names and distinct addresses, names with more than one address, and addresses with more than one core.
4. Time `vlean open Mathlib.vlean NAME -o x.vclaim` for 1, 10 and 1,000 selectors. Record wall time, peak memory and output size. The slope gives bytes per extra opening; the intercept is the proof.
5. Look at one claim: path length, and how the sizes split between proof, opening and sets. Sample path lengths over 1,000 random declarations.
6. Unpack the Riemann hypothesis publication. Open `riemannZeta` from it with `--base` pointing at Mathlib, as their README shows. Then try without `--base` and note the error. Open `riemannHypothesis` itself, which is in the top layer, and note whether the base was needed.
7. `vlean inspect Mathlib.vlean --depth 2 --json`: record what it gives that the line listing does not.

### Output

`spikes/s2/RESULTS.md` with the numbers above, and `spikes/s2/data/listing.jsonl` (ignored by git). Inputs for D8 and S6.

**Pass.** A complete listing exists, and we know the time, memory and bytes to open one theorem.

---

## S3 — Swarm round trip

**Question.** Do a publication and a claim go to Swarm and come back byte-identical, with a reference we can predict offline, and what would a year of storage cost?

### Setup

A local Bee, set up the way `../swarmblk` and `../dappdata` do it today. A second local node if that is cheap, so reads do not come from the uploader's own store.

### Protocol

1. **Claim, 447 KB.** Compute `swarmfs.content_address` on the bytes. Upload with `redundancy=0`. The references must be equal. Download through the second node and compare SHA-256.
2. **Publication, 142 MB compressed.** The same. If reading the whole file into memory for `content_address` is a problem, find or write the streaming form and note it for swarmfs.
3. **The uncompressed publication**, if S2 shows it is within reason. Same again.
4. Time each upload to full sync, not to local acceptance, and each cold and warm download.
5. **Range read.** Open the stored publication with `fs.open` and read only its first line. Record time and how many chunks were fetched. This is the header check of DESIGN §4.
6. **Repeat step 1 at the swarmfs default redundancy** and confirm that the reference differs. That is the reason for D7.
7. **Postage.** With `plan_*` only, estimate batch depth, amount and price for one year of: both publications; plus the index of S4; plus the opening table of S6 at its projected size.

### Output

`spikes/s3/RESULTS.md`: reference equality, timings, the range-read cost, the price table. D7 closed. Numbers for D10.

**Pass.** Identical bytes; the offline reference matches at level 0; the header is readable without fetching the file.

---

## S4 — The index at scale

**Question.** Can recordstore hold the index of DESIGN §5 for all of Mathlib, with lookups fast enough when read cold from Swarm?

### Protocol

1. **Synthetic first.** Generate keys and values in the shape of DESIGN §5 with random 64-hex addresses, at 10,000, 100,000 and 800,000 declarations. For each size record build time, commit time, peak memory, store bytes and blob count.
2. Local lookups: `get` by address and by name, median and p95 over 1,000 random keys.
3. Push the largest store to the local Bee with `local_first_store`. Record push time and bytes.
4. **Cold lookups** from the second node through `swarm_store(topic, owner=…)`: fetches per lookup, median and p95 latency, for a present key and an absent one.
5. `prove(key)` and `verify_proof` for a present and an absent key: proof size and time.
6. **Real keys.** Repeat steps 3 to 5 with S2's listing. Local Bee only.
7. Try the two obvious schema variants and compare: one record per declaration with the name inside it and a separate `name/` key, against names folded into a single prefix. Say which is smaller and which is faster.

### Output

`spikes/s4/RESULTS.md`: the table by size, cold lookup cost, proof sizes, the schema recommendation. D8 closed.

**Pass.** Cold lookup p95 under a bound Peter sets after seeing the numbers, and a store size that S3's price table makes acceptable.

---

## S5 — End to end

**Question.** On a machine that has only `vlean`, a Bee node and a short script, how long is it from a name to an accepted claim?

### Protocol

Write the resolver of DESIGN §6 as one script. No package, no polish.

1. **Cached claim.** Index lookup by address, fetch the Riemann hypothesis claim, check length and SHA-256, run `vlean verify`, print the report of DESIGN §6. Record total wall time cold and warm, and bytes transferred.
2. **Uncached claim.** Pick a Mathlib theorem. Pull the publication, open, verify, then upload the claim and record it. Run again and confirm the second run takes path 1.
3. **Through a base.** Open `riemannZeta` from the Riemann hypothesis publication. It lives in the Mathlib layer, so the resolver must pull that publication's base by root and pass it explicitly.
4. **Controls**, each of which must fail closed:
   - the index maps the name to another declaration's address and claim, and the user gave `--export`: address mismatch;
   - the same, with the address taken from the index: accepted, and the report says the address came from the index;
   - the claim's bytes do not match the recorded SHA-256: `no result`;
   - a claim whose before root is not the empty tree: `accepted conditionally`, exit 1;
   - `vlean` missing or timing out: `no result`, exit 2.

### Output

`spikes/s5/RESULTS.md`: the three timings, the control table, the reports as printed.

**Pass.** Path 1 completes in a time Peter accepts, and every control behaves as written.

---

## S6 — Path-only opening

**Question.** Can a reader get an accepted claim for any Mathlib declaration without downloading the publication?

**Why it matters.** Without this, an uncached theorem costs a 142 MB download. With it, the cost is the proof plus one record. It decides Phase 2.

### Protocol

1. Open 1,000 declarations in one `vlean open` call. Split the resulting claim into its lines: header, sets, openings, proof.
2. For ten of the openings, **assemble a single-opening claim by hand**: the header unchanged, the one set that opening uses renumbered to id 0, the opening with its `set` field updated, the proof line unchanged. Follow the strictness rules of VLEAN §4 exactly.
3. Run stock `vlean verify` on each assembled claim with the opening's address. This is the whole test.
4. If accepted: measure the opening record's size, extrapolate the table for all declarations, and time batch opening at 1,000 and 10,000 selectors to project the time to build the full table.
5. Store the 1,000 openings and the proof in a recordstore on the local Bee under the keys of DESIGN §8. Fetch one cold, assemble, verify. Record bytes transferred.
6. If rejected: record why, and write the upstream request precisely, in a form that can be pasted into an issue.

### Output

`spikes/s6/RESULTS.md`: accepted or not, sizes, projected build time and storage, bytes per theorem. A recommendation for D9.

**Pass.** Ten assembled claims are accepted by the stock verifier, and the projected table is affordable in Peter's judgement. A clear rejection with a precise upstream request also closes the spike.
