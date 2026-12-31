# Phase 0 spikes

One paper check and six experiments. Each experiment is throwaway code under `spikes/<id>/` with a `RESULTS.md` beside it. The result is the deliverable, not the code. When a spike closes a decision, update `DECISIONS.md` in the same commit. When it contradicts `VLEAN.md`, correct that file too.

Ground rules for all of them:

- **Local only.** VLean's files and anything derived from them stay on this machine and a local Bee until D4 closes. No mainnet uploads. On 2026-12-31 Peter allowed the running mainnet node for the Swarm measurements. S3 and S6 put stand-in bytes through it, seeded random data of the same lengths, and nothing of VLean's. That evening Peter closed D4 for one file, the published claim, and S5 uploaded it with VLean's licence and notice.
- **No spending** without asking Peter. Use swarmfs's planning calls, which only answer questions, for every postage estimate.
- **Count chunks.** Every storage figure is given in bytes, in chunks and as the batch depth that holds it, because that is how Swarm charges (DESIGN §4).
- **Record the setting.** Each `RESULTS.md` starts with the machine (CPU, RAM, disk), the OS, and the commit of `vlean`, swarmfs, recordstore and Bee.
- **Order.** S0, then S1, then S2. S6 comes next, because it decides what the tables of S4 must hold. Then S3 and S4, which can run in parallel, and S5 last.

---

## S0 — Paper checks

**Question.** Has anything upstream changed that alters the plan, and what do the storage forms cost before any of them is built?

An hour, with no code beyond a few lines of arithmetic. It exists because VLean changes daily and because the first draft's index turned out, on paper, to cost several times what the files do.

### Protocol

1. Read the state of `zksecurity/vlean`: the head of `main`, and whether #92, #93, #94 and #100 have merged (#99, the licence, merged on 2026-12-31). Read Leap's `lab/ideas/vlean/plan.md` for the line about where users get VLean and Mathlib's proof. Note any answer to our issue.
2. **Choose the commit** the spikes use. `main` if it still accepts the published examples. If #93 has merged, claims are format version 2 and the published claim must be opened again: note which.
3. Repeat the arithmetic of DESIGN §8 with `swarmfs.stamps.suggest_depth` and `overflow_risk`, and with the current price from a node. One table: file or form, bytes, chunks, depth, price for a month and for a year.
4. Update `VLEAN.md` for anything in step 1 that it states otherwise.
5. Read the neighbours listed in CONTEXT §5. For Ix the first reading is done (2026-12-31, CONTEXT §2.2): nothing is published, a reader needs the library's environment to check one theorem, and an address cannot be computed from a statement. So Ix is not a fallback for a public demonstration if D4 does not close. Check only whether a new release has changed any of the three.

### Output

`spikes/s0/RESULTS.md`: the commit chosen and why, the price table, and a line for each decision the reading touches (D4, D8, D9, D13, D18).

**Pass.** We know which VLean we are testing and which storage forms are worth building at all.

---

## S1 — Build and verify

**Question.** Does the published Riemann hypothesis claim verify on an ordinary CPU-only machine, with a binary we built, and how do we name that binary's keys?

**Why it comes first.** Everything else assumes a working verifier. Nothing in `VLEAN.md` has been run.

### Protocol

1. Clone `zksecurity/vlean` outside this repository. Record `HEAD`. Start from the commit the published examples name if `HEAD` no longer accepts them (VLEAN §7).
2. Install the pinned Rust toolchain and build as their README says: `cargo build --release --locked --bin vlean`. Record build wall time, peak memory and binary size.
3. Verify the standalone claim directly, without Lean installed:
   `vlean verify examples/riemann-hypothesis/riemannHypothesis.vclaim --address <address of VLEAN §7> --allow-axiom <a> --allow-axiom <b> --allow-axiom <c> --json`
   Record wall time, peak memory and the full JSON. Check the file's SHA-256 against VLEAN §7 first.
4. **Controls.** Each must exit 1: a wrong address; one axiom left out; `--no-axioms`; one byte flipped in the proof record; the file truncated; a trailing extra line; CR before LF.
5. **Name the keys.** Record what `vlean --version` prints, expected to be `0.0.0`. Record the SHA-256 of `crates/vlean-join/src/verifying_keys.bin` in the checkout. Look for any output that reports the embedded pins. Check out the commit before vlean#75 and confirm that its binary rejects the claim, so that "wrong keys" can be told from "bad claim". Propose the identifier for D6.
6. **Axioms.** With Elan installed, run `vlean hash NAME --module Challenge --project examples/riemann-hypothesis --json` for `propext`, `Classical.choice` and `Quot.sound`. Match them to the three addresses in VLEAN §7. Start `docs/axioms.md`: toolchain, command, name, address.
7. **The comparator, which D15 rests on.** In the example directory run `vlean comparator --claim riemannHypothesis.vclaim --json`, which makes Lake build the challenge statement against Mathlib. Record time and disk. Then `vlean hash riemannHypothesis --module Challenge --project . --json`, and compare its address and info digest with step 3. Record every field of both JSON objects: these are what quoderat's report is made from.
8. **A miss by version.** Change the example's Mathlib pin to a later tag, hash again, and record whether the address changes. This is the case DESIGN §6 must explain to a user.

### Output

`spikes/s1/RESULTS.md`: the build recipe that worked, timings, the JSON, the control table, the keys identifier, the axiom table, the comparator run. D6 closed or narrowed. D15 confirmed or dropped.

**Pass.** Step 3 returns an unconditional acceptance as VLEAN §6 defines it, all controls are rejected, and we can name the keys.

---

## S2 — Anatomy of a publication

**Question.** What is in a publication, what does opening one theorem cost today, and can we list every declaration?

### Protocol

1. Fetch the Mathlib publication with Git LFS and unpack it as `examples/mathlib/README.md` says. Check both SHA-256 values of VLEAN §7. Record compressed and uncompressed sizes.
2. Stream the file once in Python, line by line. Count records by `k`. Record the size of the `proof` record, the number of `set` records, and the distribution of line lengths for `leaf`.
3. From the same pass, write a listing: leaf number, byte offset and length of the line, display name, address, info digest, axiom addresses. Count distinct names and distinct addresses, names with more than one address, and addresses with more than one core.
4. Time `vlean open Mathlib.vlean NAME -o x.vclaim` for 1, 10 and 1,000 selectors. Record wall time, peak memory and output size. The slope gives bytes per extra opening; the intercept is the proof.
5. Look at one claim: path length, and how the sizes split between proof, opening and sets. Sample path lengths over 1,000 random declarations. Depth decides the size of every form in DESIGN §8.
6. Unpack the Riemann hypothesis publication. Open `riemannZeta` from it with `--base` pointing at Mathlib, as their README shows. Then try without `--base` and note the error. Open `riemannHypothesis` itself, which is in the top layer, and note whether the base was needed.
7. **The digest tree.** `vlean inspect Mathlib.vlean --depth 2 --json`, then at a depth equal to the tree's height. Record time, memory, output size and node count. For ten leaves, check that the sibling digests along the path in the `inspect` output are the ones in the opening `vlean open` writes. This says whether form (c) of DESIGN §8 can be built from stock output.

### Output

`spikes/s2/RESULTS.md` with the numbers above, and `spikes/s2/data/listing.jsonl` (ignored by git). Inputs for D8 and S6.

**Pass.** A complete listing exists, and we know the time, memory and bytes to open one theorem.

---

## S6 — Path-only opening

**Question.** Can a reader get an accepted claim for any Mathlib declaration without downloading the publication, and in which of the forms of DESIGN §8?

**Why it matters.** Without this, an uncached theorem costs a 142 MB download, and quoderat offers little over a file on GitHub. With it, the cost is the proof plus a kilobyte or two. It decides what Phase 1 stores and what Phase 2 builds, so it runs before S3 and S4.

### Protocol

1. Open 1,000 declarations in one `vlean open` call. Split the resulting claim into its lines: header, sets, openings, proof.
2. **Copied.** For ten of the openings, assemble a single-opening claim by hand: the header unchanged, the one set that opening uses renumbered to id 0, the opening with its `set` field updated, the proof line unchanged. Follow the strictness rules of VLEAN §4 exactly. Run stock `vlean verify` on each with the opening's address.
3. **Padded.** Take the ten claims of step 2 and pad each opening line with spaces inside the JSON object until the proof line starts at byte 4,096, or 8,192 if the opening is too long. Verify each again. Confirm with `swarmfs.split` that all ten now share every chunk but their own: the first, the root, and for a proof longer than 127 chunks the node between them, which S2 found is the case for Mathlib's.
4. **Composed.** For ten other leaves, write the opening line from parts: the leaf's fields from its line in the publication, the set from the publication's `set` record, and the path from the `inspect` digests of S2 step 7. Verify each. Compare byte for byte, after parsing, with what `vlean open` writes for the same leaf.
5. Measure: the opening's size by depth, the time for batch opening at 1,000 and 10,000 selectors, and from these the time to build each form for all of Mathlib.
6. Store the proof, the ten padded claims and a digest tree for a slice of the publication on the local Bee. Fetch one claim cold by each route, verify, and record bytes and chunks transferred.
7. For anything rejected: record why, and write the upstream request precisely, in a form that can be pasted into an issue.

### Output

`spikes/s6/RESULTS.md`: for each of the three forms, accepted or not, its size, build time and bytes per theorem. A recommendation for D9.

**Pass.** Ten copied claims are accepted by the stock verifier. Padding and composing each get a clear yes or no. A clear rejection with a precise upstream request also closes the spike.

---

## S3 — Swarm round trip

**Question.** Do a publication and a claim go to Swarm and come back byte-identical, with a reference we can predict offline, and what would a year of storage cost?

### Setup

A local Bee, set up the way `../swarmblk` and `../dappdata` do it today. A second local node if that is cheap, so reads do not come from the uploader's own store.

### Protocol

1. **Claim, 447 KB.** Compute `swarmfs.content_address` on the bytes. Upload with `put_blob` at `redundancy=0`. The references must be equal. Read it back through the second node with `read_reference` and compare SHA-256.
2. **Publication, 142 MB compressed.** The same. If holding the whole file in memory for `content_address` or `put_blob` is a problem, find or write the streaming form and note it for swarmfs.
3. **The uncompressed publication**, if S2 shows it is within reason. Same again.
4. Time each upload to full sync, not to local acceptance, and each cold and warm download.
5. **Range read.** Read only the first line of the stored publication with `read_reference(ref, 0, n)`. Record time and how many chunks were fetched. This is the header check of DESIGN §4.
6. **Repeat step 1 at the swarmfs default redundancy** and confirm that the reference differs. That is the reason for D7. Repeat it with `fs.upload` and confirm that a manifest reference differs too.
7. **Shared chunks.** Upload two of S6's padded claims of one publication, one after the other. Record the batch's use before, between and after. The second must add two chunks, not a hundred and eleven. If it adds more, form (a) of DESIGN §8 costs what whole claims cost, and D9 must know.
8. **As a gateway.** Read the claim through the second node with `allow_gateway=True` and chunk verification on. Record the time against step 1.
9. **Postage.** With the planning calls only, bring S0's price table up to date with measured sizes.

### Output

`spikes/s3/RESULTS.md`: reference equality, timings, the range-read cost, whether shared chunks are charged once, the price table. D7 closed. Numbers for D10.

**Pass.** Identical bytes; the offline reference matches at level 0; the header is readable without fetching the file.

---

## S4 — The index at scale

**Question.** Can the index of DESIGN §5 answer a cold lookup for any Mathlib declaration in one or two fetches, at a storage cost near that of the publication itself?

### Protocol

1. **Arithmetic first.** From S2's listing, compute the size and chunk count of the `addresses` and `names` tables at two or three row layouts, and of the first draft's form: one recordstore record per declaration and one per name.
2. **Build the tables** from S2's listing: fixed-width rows sorted by address, and names sorted with a sparse top. Record build time and bytes. Local Bee only.
3. **Cold lookups through the second node**, 1,000 random present addresses and 1,000 absent ones: fetches per lookup, median and p95 latency. The same for names. Try the estimate-then-read search for addresses against a plain binary search.
4. **The catalogue.** Put the records of DESIGN §5 for both publications and a thousand claims in recordstore, push it with `local_first_store`, and read it cold through `swarm_store(topic, owner=…)`. Record blobs, bytes, push time and lookup latency. `prove(key)` and `verify_proof` for a present and an absent key: proof size and time.
5. **The first draft's form, small.** Build it in recordstore at 10,000 and 100,000 declarations only. Record blobs per record and time per record, and extrapolate to 740,000. Run the full size only if step 1 says it is affordable.
6. **A second publication.** Add the Riemann hypothesis publication's own tables. Look up an address that is in both layers and one that is in neither. This is the shape every later publication takes.

### Output

`spikes/s4/RESULTS.md`: the size table, cold lookup cost by form, the catalogue's figures, the row layout recommended. D8 closed.

**Pass.** Cold lookup p95 under a bound Peter sets after seeing the numbers, and a store size that S3's price table makes acceptable.

---

## S5 — End to end

**Question.** On a machine that has only `vlean`, a Bee node and a short script, how long is it from a name to an accepted claim?

### Protocol

Write the resolver of DESIGN §6 as one script. No package, no polish.

1. **Cached claim.** Catalogue lookup by address, fetch the Riemann hypothesis claim, check length and SHA-256, run `vlean verify`, print the report of DESIGN §6. Record total wall time cold and warm, and bytes transferred.
2. **With a statement.** The same from `--module Challenge --project DIR`: `vlean hash`, lookup, fetch, `vlean comparator`, `vlean verify`, report. Record the time with the project already built and from a clean checkout.
3. **Uncached claim.** Pick a Mathlib theorem with no cached claim. Find its publication through the `addresses` table. Get the claim by whichever route S6 recommended, and by pulling the publication and opening it. Verify, upload the claim, record it. Run again and confirm the second run takes path 1.
4. **Through a base.** Open `riemannZeta` from the Riemann hypothesis publication. It lives in the Mathlib layer, so the resolver must pull that publication's base by root and pass it explicitly.
5. **Controls**, each of which must fail closed:
   - the index maps the name to another declaration's address and claim, and the user gave a statement: `rejected`, from the comparator;
   - the same, with the address taken from the index: `accepted`, and the report says the address came from the index;
   - the claim's bytes do not match the recorded SHA-256: `no result`;
   - a claim whose before root is not the empty tree: `no result`, and `vlean verify` is seen to reject it when run by hand without `--initial`;
   - the statement built at another Mathlib revision: `no result`, with the two origins printed as in DESIGN §6;
   - a claim made under other keys: `no result: verifier keys do not match`, not `rejected`;
   - `vlean` missing or timing out: `no result`, exit 2.

### Output

`spikes/s5/RESULTS.md`: the timings, the control table, the reports as printed.

**Pass.** Path 1 completes in a time Peter accepts, and every control behaves as written.
