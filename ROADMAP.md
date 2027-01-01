# quoderat roadmap

Each phase ends at a gate that decides whether the next is worth building. Phase 0 is days of work, not weeks. Details: [docs/DESIGN.md](docs/DESIGN.md), [docs/SPIKES.md](docs/SPIKES.md). What upstream is doing, and why the plan was revised on 2026-12-31: [docs/CONTEXT.md](docs/CONTEXT.md).

**Current phase: 1, begun on 2026-12-31.** Phase 0 ran that day, and Peter opened its gate that evening.

## Phase 0 — Find out whether the slice works

One paper check and six spikes with stock tools and throwaway code. Runbook: [docs/SPIKES.md](docs/SPIKES.md). Everything stays on a local Bee (D4).

Owner's tasks:

- [x] Create `petfold/quoderat` (2026-12-31)
- [x] Confirm the licence for this repository (D3): BSD-3-Clause (2026-12-31)
- [x] File the VLean issue: [vlean#101](https://github.com/zksecurity/vlean/issues/101) (2026-12-31), recorded in D4 and D13
- [ ] Claim `quoderat` on PyPI

Spikes, in the order they run:

- [x] S0 — paper checks: upstream's state, the VLean commit to test, the storage forms priced in chunks ([results](spikes/s0/RESULTS.md), 2026-12-31)
- [x] S1 — build `vlean`, verify the published Riemann hypothesis claim on a CPU, name the verifier's keys, run the comparator ([results](spikes/s1/RESULTS.md), 2026-12-31: passed)
- [x] S2 — anatomy of a publication: sizes, record counts, the cost of opening one theorem, listing every declaration, the digest tree ([results](spikes/s2/RESULTS.md), 2026-12-31: passed)
- [x] S6 — path-only opening: is a claim we assemble accepted, when copied, when padded and when composed from tree digests? ([results](spikes/s6/RESULTS.md), 2026-12-31: passed, yes to all three)
- [x] S3 — Swarm round trip of a publication and a claim: identical bytes, reference predictable offline, shared chunks charged once, time, postage ([results](spikes/s3/RESULTS.md), 2026-12-31: passed, with stand-in bytes on mainnet; a file of a publication's size was not uploaded)
- [x] S4 — the index: two sorted tables and a small catalogue, cold lookups from Swarm, against the first draft's form ([results](spikes/s4/RESULTS.md), 2026-12-31: one read a lookup; claims should leave the catalogue; the bound on latency is Peter's to set)
- [x] S5 — end to end: from a name or a statement to an accepted claim on a machine with only `vlean` and a Bee node ([results](spikes/s5/RESULTS.md), 2026-12-31: every path accepted and every control failed closed, from a store on local disk; then, with D4 closed for it, the published claim was fetched from Swarm and accepted, the index still local)
- [x] `docs/results/phase0-<date>.md` summarising the `RESULTS.md` files ([phase0-2026-12-31.md](docs/results/phase0-2026-12-31.md))

**Gate.** All five hold:

1. S1 and S5 pass: the Riemann hypothesis claim, fetched from Swarm by address, is accepted unconditionally on a CPU-only machine, and the wrong-address and tampered-file controls are rejected. *Met on 2026-12-31, with the index on local disk ([S5 §6](spikes/s5/RESULTS.md)).*
2. S6 gives at least one way to serve a claim for a Mathlib declaration without the publication. Without one, quoderat adds little to a file on GitHub, and the project stops or waits for upstream. *Met on 2026-12-31: padded claims and the tree file. The first set was built and verified on local disk ([S6 step 7](spikes/s6/RESULTS.md)).*
3. S3 and S4 give a storage and lookup cost Peter accepts after seeing the numbers. *Accepted on 2026-12-31.*
4. D4 is closed, or Peter decides to go on with a local-only demo. *Closed for one file, the published claim, on 2026-12-31. Open for the rest, and Peter decided to go on: Phase 1 is built against local files, and its mirror waits.*
5. Neither VLean's authors nor Ix's have shipped lookup of claims by address that is open to other publishers (D13). A download location for their own Mathlib proof does not count. *Holds, read on 2026-12-31 at 21:22 UTC: the heads of VLean, Leap and Ix.*

Every open decision was put to Peter that evening and closed, or closed as a plan (D10, D13).

**Passed on 2026-12-31, about 21:40 UTC.** Peter was shown the five conditions as they stood and three choices: start Phase 1 now, built and tested against local files and the one claim on Swarm, with the public mirror waiting for upstream's answer; wait for that answer before building; or stop. He answered: "yes, start Phase 1 now". That is the second branch of condition 4: the work goes on with what is local, and the mirror waits for the rest of D4.

If the gate fails, stop here. The documents and the spike results stay as the record.

## Phase 1 — The resolver

The smallest useful tool, on the pieces Phase 0 proved.

- [x] Package `quoderat` (Python ≥ 3.11), CI running `pytest`: 298 tests with hand-written files, a stand-in verifier and a stand-in node, and 12 more that use the real `vlean` and the one claim on Swarm. Three independent passes over the code found ways for a report to be wrong and for a mirror to be wrong before it is pushed, and each is closed and tested ([results](docs/results/phase1-2026-12-31.md) §10)
- [x] `docs/PROTOCOL.md`: what a reader fetches and checks, with no reference to our code (D17)
- [x] `wire.py`: reader and writer for the line format, tested on hand-written files
- [x] `vlean.py`: subprocess wrapper, JSON results, timeouts, the keys of the local binary
- [x] `swarm.py`: upload at redundancy level 0 as bare blobs (D7), fetch with length and SHA-256 checks, the local cache
- [x] `index.py`: the head in recordstore and the tables beside it (D8), read by owner and topic or from a directory. For the first set the tables are `claims` and `claim_names`; `addresses` and `names` wait for Phase 2, when the unpacked publication they point into is stored (DESIGN §5)
- [x] `quoderat check`, `claim`, `pull`, `index`, `axioms` and `mirror`. `mirror push` counts what an upload would take. With `--upload` it has run against a stand-in node on the loopback and never against Bee: the upload is the next item
- [x] The unconditional-acceptance report of DESIGN §6, its tests for conditional and trusted-premise results, and the report for a miss
- [ ] A public mirror, once D4 allows it and Peter approves the postage (D10): both published examples, and the first set of claims (D16). Built and checked on local disk on 2026-12-31: 307 claims and 4 tables in 1,189 chunks, about 1,223 stamps with the head and the feed, which fit a batch of depth 17 and fit Peter's batch as it stood that night ([results](docs/results/phase1-2026-12-31.md))
- [ ] README demo, recorded with real output, on a theorem that upstream does not ship as a claim. In the README as recorded against the first set on local disk, for the fundamental theorem of algebra; to be recorded again against the public mirror

**What is left before the gate.** The public mirror, which waits for the rest of D4 and for Peter's word on the upload. Then the gate's own run on a clean machine, against that mirror.

**Gate.** On a clean machine with `vlean`, Lean and a Bee node or gateway, `pip install quoderat` then `quoderat check NAME --module Challenge --project . --standard-axioms`, for one of the theorems in the first set, prints an unconditional acceptance, with the address computed from the statement, having fetched less than a megabyte, in a time Peter accepts. `quoderat claim NAME -o x.vclaim` writes a file that stock `vlean verify` accepts. Every control in THREATS.md T1–T3 fails closed.

Then go back to the VLean authors with the demo (D13).

## Phase 2 — Every declaration

- [ ] The digest tree (D9, closed on 2026-12-31), or upstream's index in its place if they document one before this is built
- [ ] `quoderat claim` for any Mathlib declaration without downloading the publication
- [ ] The small upstream change, if VLean or Leap wants it: a base or a claim resolved by root or address through an external command or a URL
- [ ] A reader in Rust, only if upstream would use it (D5)
- [ ] A publication for a second Lean version, when upstream makes one, to show that the index spans versions
- [ ] A second index operator, to show that indexes are replaceable (DESIGN §5)

**Gate.** A claim for a randomly chosen Mathlib declaration is fetched and accepted with less than a megabyte transferred.

## Phase 3 — Generalise (deferred)

Only if Phase 2 found users. This is the design in [docs/PROPOSAL.md](docs/PROPOSAL.md).

- [ ] Claims for registry entries: a Palomar or QED entry names a claim, or the index names the entry (D18)
- [ ] A second succinct checker in the same store: Ix, once it can show one theorem of a large library without the library and its proofs are published as files (DESIGN §9, CONTEXT §2.2)
- [ ] A checker registry: the triple of checker, statement and witness (DESIGN §9)
- [ ] The statement behind an address: the part of an export that an address depends on, stored beside its claim (DESIGN §9)
- [ ] A second checker type: recordstore's `verify_proof`, then ontodag's `is_below` certificate, reusing ontodag's certificate envelope
- [ ] A plan document in factbond: rung 0 accepts any registered checker; the claim kinds no checker settles
- [ ] The proposal put to an organisation that could carry it, so the larger version does not depend on one person's spare time

## Not planned

Proving. Hosting a prover. On-chain verification. A token. Any change to Bee or to VLean's formats. Verifying conditional claims (D14).
