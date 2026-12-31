# quoderat roadmap

Each phase ends at a gate that decides whether the next is worth building. Phase 0 is days of work, not weeks. Details: [docs/DESIGN.md](docs/DESIGN.md), [docs/SPIKES.md](docs/SPIKES.md).

**Current phase: 0, not started.**

## Phase 0 — Find out whether the slice works

Six spikes with stock tools and throwaway code. Runbook: [docs/SPIKES.md](docs/SPIKES.md). Everything stays on a local Bee (D4).

Owner's tasks:

- [ ] File the VLean issue ([docs/outreach/vlean-issue.md](docs/outreach/vlean-issue.md)); record the link in D4 and D13
- [ ] Create `petfold/quoderat`; claim `quoderat` on PyPI
- [ ] Confirm the licence for this repository (D3)

Spikes:

- [ ] S1 — build `vlean`, verify the published Riemann hypothesis claim on a CPU, name the verifier build
- [ ] S2 — anatomy of a publication: sizes, record counts, the cost of opening one theorem, listing every declaration
- [ ] S3 — Swarm round trip of a publication and a claim: identical bytes, reference predictable offline, time, postage estimate
- [ ] S4 — the index at scale in recordstore: build, size, cold lookups from Swarm, inclusion and absence proofs
- [ ] S5 — end to end: from a name to an accepted claim on a machine with only `vlean` and a Bee node
- [ ] S6 — path-only opening: can a claim be served without the reader downloading the publication?
- [ ] `docs/results/phase0-<date>.md` summarising the six `RESULTS.md` files

**Gate.** All four hold:

1. S1 and S5 pass: the Riemann hypothesis claim, fetched from Swarm by address, is accepted unconditionally on a CPU-only machine, and the wrong-address and tampered-file controls are rejected.
2. S3 and S4 give a storage and lookup cost Peter accepts after seeing the numbers.
3. D4 is closed, or Peter decides to go on with a local-only demo.
4. VLean has not announced its own registry that makes this redundant (D13).

If the gate fails, stop here. The documents and the spike results stay as the record.

## Phase 1 — The resolver

The smallest useful tool, on the pieces Phase 0 proved.

- [ ] Package `quoderat` (Python ≥ 3.11), CI running `pytest`
- [ ] `wire.py`: reader and writer for the line format, tested on hand-written files
- [ ] `vlean.py`: subprocess wrapper, JSON results, timeouts, verifier build identity
- [ ] `swarm.py`: upload at the pinned redundancy level, fetch with length and SHA-256 checks, the local cache
- [ ] `index.py`: the schema S4 settled (D8), read by owner and topic, written by a signer
- [ ] `quoderat mirror`, `pull`, `claim`, `check`, `index`
- [ ] The unconditional-acceptance report of DESIGN §6, and its tests for conditional and trusted-premise results
- [ ] A public mirror of VLean's two published examples, once D4 allows it and Peter approves the postage (D10)
- [ ] README demo, recorded with real output

**Gate.** On a clean machine with `vlean` and a Bee node or gateway, `pip install quoderat` then `quoderat check riemannHypothesis --module Challenge --project . --standard-axioms` prints an unconditional acceptance, with the address computed from the statement, in a time Peter accepts. Every control in THREATS.md T1–T3 fails closed.

Then go back to the VLean authors with the demo (D13).

## Phase 2 — Open without the library

- [ ] The opening table or the upstream hook, whichever S6 chose (D9)
- [ ] `quoderat claim` for any Mathlib declaration without downloading the publication
- [ ] The small upstream change, if VLean wants it: resolve `--base` by root through an external command
- [ ] A second index operator, to show that indexes are replaceable (DESIGN §5)

**Gate.** A claim for a randomly chosen Mathlib declaration is fetched and accepted with less than a megabyte transferred.

## Phase 3 — Generalise (deferred)

Only if Phase 2 found users. This is the design in [docs/PROPOSAL.md](docs/PROPOSAL.md).

- [ ] A checker registry: the triple of checker, statement and witness (DESIGN §9)
- [ ] A second checker type: recordstore's `verify_proof`, then ontodag's `is_below` certificate, reusing ontodag's certificate envelope
- [ ] A plan document in factbond: rung 0 accepts any registered checker; the claim kinds no checker settles
- [ ] The proposal put to an organisation that could carry it, so the larger version does not depend on one person's spare time

## Not planned

Proving. Hosting a prover. On-chain verification. A token. Any change to Bee or to VLean's formats.
