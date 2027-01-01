# CLAUDE.md — quoderat

quoderat makes machine-checked proofs retrievable by what they prove. Version 0 does one thing: it stores [VLean](https://github.com/zksecurity/vlean) publications and claims on Ethereum Swarm, and resolves a Lean declaration's address to a claim that the `vlean` verifier accepts on the user's own machine. It is transport and index. It verifies nothing itself.

The name is *quod erat*, "which was". Euclid's proofs end *quod erat demonstrandum* and his constructions *quod erat faciendum*. The store is for things already shown or already done.

## Read first

1. [docs/DESIGN.md](docs/DESIGN.md) — what quoderat is, the trust statement, the pieces
2. [docs/VLEAN.md](docs/VLEAN.md) — the VLean facts the design rests on, and where each was read
3. [docs/CONTEXT.md](docs/CONTEXT.md) — what upstream is building, the prior work, and what the review of 2026-12-31 changed
4. [docs/SPIKES.md](docs/SPIKES.md) — Phase 0: a paper check and six experiments that decide whether to build
5. [ROADMAP.md](ROADMAP.md) — phases and gates
6. [docs/DECISIONS.md](docs/DECISIONS.md) and [docs/THREATS.md](docs/THREATS.md)
7. [docs/PROTOCOL.md](docs/PROTOCOL.md) — what a reader fetches, checks, runs and may say; the code follows it, and a change to one is a change to the other

[docs/PROPOSAL.md](docs/PROPOSAL.md) is the larger idea this is the first slice of. It is context, not the task.

## Where we are

**Phase 1, begun on 2026-12-31. Phase 0 ran that day and Peter opened its gate that evening** ([docs/results/phase0-2026-12-31.md](docs/results/phase0-2026-12-31.md)): "yes, start Phase 1 now". Phase 1 is built and tested against local files and the one claim that is on Swarm ([docs/results/phase1-2026-12-31.md](docs/results/phase1-2026-12-31.md)): `quoderat check`, `claim`, `pull`, `index`, `axioms` and `mirror`, 299 tests that need nothing and 12 that need `vlean` and a node. A review of the code that night found ways for a report to be wrong: a crash that ended with the exit status of a rejection, a valid claim reported as `rejected` on the comparator's word alone, a timeout that left the build running. Each is closed and tested ([results](docs/results/phase1-2026-12-31.md) §10, THREATS T19). A second review, of the writer's side, found ways for a mirror to be wrong before it is pushed: a claim filed under another verifier's keys, rows lost when two runs wrote one directory, a file sent after it had changed since the count. Each of those is closed and tested too (THREATS T20), and a third and a fourth pass over the fixes themselves found sixteen smaller things, closed as well but for one that is the interpreter's own (T19). The first set was built with it on local disk, 307 claims in 1,189 chunks, each accepted by `vlean`; the fundamental theorem of algebra was checked from a statement of our own ([examples/exists-root](examples/exists-root)); the controls of T1 to T3 held. `quoderat mirror push --upload` has run against a stand-in node on the loopback, and the gate's check passed through it; it has never been run against a Bee node. Its public mirror waits for the rest of D4, and every upload is asked for again (D10). What is left before the Phase 1 gate: that mirror, then the gate's run on a clean machine. S0, S1, S2, S6, S3, S4 and S5 are done: [spikes/s0/RESULTS.md](spikes/s0/RESULTS.md), [spikes/s1/RESULTS.md](spikes/s1/RESULTS.md), [spikes/s2/RESULTS.md](spikes/s2/RESULTS.md), [spikes/s6/RESULTS.md](spikes/s6/RESULTS.md), [spikes/s3/RESULTS.md](spikes/s3/RESULTS.md), [spikes/s4/RESULTS.md](spikes/s4/RESULTS.md), [spikes/s5/RESULTS.md](spikes/s5/RESULTS.md). The spikes test VLean at `47a8e7a`, cloned to `../vlean` and built there. On 2026-12-31 that binary accepted the published Riemann hypothesis claim unconditionally, rejected 28 altered versions of it, and `vlean comparator` accepted the claim against the example's Lean statement. S2 listed all 739,452 leaves of the Mathlib publication, opened claims from it (14 s and 659 MiB for one declaration) and took every node's digest from `vlean inspect`. S6 found that the stock verifier accepts claims assembled outside `vlean open`: copied, padded, and composed from the digests `vlean inspect` prints. S3 ran the round trip on Swarm mainnet with stand-in bytes: references as computed offline, identical bytes back, shared chunks charged once. S4 built the two tables: one range read of 32 to 38 KB finds any address or name, in 0.2 s through a gateway on an open connection. A recordstore record for each claim proved costly and slow, so S4 recommends a table for claims too (D8). S5 ran the resolver of DESIGN §6 as one script against a store on local disk: the stored claim, a claim composed for a Mathlib theorem, and the statement path were each accepted by `vlean`, and every control failed closed. Peter found the storage and lookup cost reasonable on 2026-12-31, which is gate condition 3. The same evening he closed D4 for one file, the published Riemann hypothesis claim. It went onto Swarm with VLean's `LICENSE` and `NOTICE` (116 chunks, references in [spikes/s5/RESULTS.md](spikes/s5/RESULTS.md) §6), and S5's resolver fetched it back through a gateway: `vlean` accepted it by address and from the statement, and the controls failed closed. The index was still on local disk. Everything else of VLean's stays off public networks: the publications, claims made from them and the tables. D7, D9, D8, D6 and D15 are closed as well: redundancy level 0; padded claims for the first set with the tree file to follow for the whole publication; sorted tables for the declarations and the claims, with recordstore for the head only; a verifier named by the SHA-256 of its keys file with a commit, and tested with a probe claim; with a statement, `vlean comparator` gives the verdict. D5 and D17 too: Python calling `vlean` as an external binary, with the read path written down as a protocol. D11, D14 and D16 as well: a statement's identity is VLean's address; only claims from the empty tree are reported as accepted; the first set is the published claim and the declarations of Mathlib's two theorem lists, 307 claims built and verified on local disk (S6 step 7). D18 is closed too: evidence only. So is D13's plan: upstream was told of the upload in a comment on our issue, and we go back with a demo after Phase 1. D10's plan as well: the first mirror on Peter's existing batch, a feed key of its own, no name yet, nothing bought, and every upload asked for again. Every decision has now been put to him and closed, or closed as a plan. The package is in `src/quoderat`, with its tests in `tests/`; the spikes stay as the record of Phase 0. Every VLean fact was read from its repository at commit `5be3cca` (2026-12-30; on 2026-12-31 `main` gained its licence as `47a8e7a`, three test files as `8fa085a3`, and as `0a94f8e8` the removal of the vendored Lean kernel, which left the keys file and the published claim unchanged), from its blog post of 2026-12-27, and from the open pull requests of `zksecurity/vlean` and `zksecurity/leap`. None has been reproduced. S1 reproduces the basics first.

The documents were written on 2026-12-31 and revised the same day after a second reading of upstream. The first commit is the handoff as written; the second is the revision. [docs/CONTEXT.md](docs/CONTEXT.md) §4 lists what changed and why. Entries in DECISIONS.md marked *proposed* are recommendations, not decisions.

Done:

- `github.com/petfold/quoderat` exists and is public.
- The licence is BSD-3-Clause (D3, closed by Peter on 2026-12-31).
- The VLean issue is filed: [zksecurity/vlean#101](https://github.com/zksecurity/vlean/issues/101) (2026-12-31; text in [docs/outreach/vlean-issue.md](docs/outreach/vlean-issue.md)). A comment of the same evening tells them that the published claim is on Swarm, how to check it, and what Phase 0 measured (D13). No answer yet. Read it before each spike: the answer bears on D4, D5, D6, D9 and D13.

Waiting on the owner (Peter):

- whether a small index for the one public claim goes out first: the published claim, the two publications' records and the verifier's record, about 36 new stamps, built on local disk and rehearsed (D10, [results](docs/results/phase1-2026-12-31.md) §8). It needs a key for the feed, which does not exist yet;
- the rest of D4, and then his word on uploading the first set (D10). Before recommending either, read again what was published in his name: [docs/outreach/vlean-issue.md](docs/outreach/vlean-issue.md) and the issue itself. Our comment there says: "The two publications, and everything made from them, are only on my disk and stay there until you answer question 1.";
- claiming `quoderat` on PyPI (free on PyPI, crates.io and npm on 2026-12-31).

This is a side project. Prefer the smallest thing that does the job. Phase 1's list and its gate are in [ROADMAP.md](ROADMAP.md). Do not start Phase 2 before the Phase 1 gate.

## Hard rules

- **quoderat verifies nothing.** An acceptance is the `vlean` binary exiting 0 with `"result":"accepted"`, on this machine, in this run. Never report a claim as accepted on the strength of the index, a cached flag, a filename, a display name or a Swarm reference.
- **Report exactly what was accepted.** Print the address, the axiom addresses, the before and after roots and the verifier with its keys. If `conditional` is true or `initial.basis` is not `empty`, say so on the same line and never print `accepted`: that is not an unconditional proof. Never print "true" or "proved". What a statement means is the user's to establish (DESIGN §2).
- **The index is untrusted.** Names are lookup hints. Anyone who needs to rely on a result computes the address from their own statement (`vlean hash`, or `vlean comparator` with a challenge file).
- **A miss is not a verdict.** An address belongs to a build: another Lean version, toolchain or Mathlib commit gives the same source another address. Never report "no claim found" as "not proved" (DESIGN §6, THREATS T15).
- **No VLean source or artefacts in this repository, and nothing of theirs on a public network beyond what D4 allows.** D4 allows one file: the published claim for `riemannHypothesis`, on Swarm with their `LICENSE` and `NOTICE` (Peter, 2026-12-31). The publications, claims opened or composed from them, tables built from their listings and VLean's source stay on this machine. Their repository took the Apache License 2.0 on 2026-12-31 (vlean#99, merged as `47a8e7a`). Whether that covers the published example files is asked in vlean#101. The rest of D4 is Peter's to close, and until he does nothing more of theirs goes out. Call `vlean` as an external binary built from their checkout. A spike that needs a public node puts stand-in bytes through it (see Stack).
- **Not a registry of results.** No titles, authors, reviews or anything else about what a statement means. Palomar and QED do that (D18).
- **Never reimplement VLean's hashing or proof checking.** Addresses, set digests, tree nodes and verification come from the `vlean` binary. quoderat may read and write the documented line format (VLEAN.md §4) and nothing deeper.
- **Name the verifier.** Every stored record names the verifier keys it was produced and checked with, by the SHA-256 of the keys file, and a VLean commit that carries them (D6, closed by Peter on 2026-12-31). A claim verifies only under a binary with matching embedded keys. When a claim is rejected, run the probe claim for its keys before reporting: if the probe is rejected too, the keys do not match and the report is `no result`, never `rejected`. A writer files a claim only with a verifier whose keys are the ones its publication's record names (THREATS T20).
- **Bytes on Swarm are reproducible.** Upload as a bare blob (`put_blob`), never as a manifest, at redundancy level 0, named in the call since swarmfs defaults to 2 (D7, closed by Peter on 2026-12-31). Record each upload with the reference, the byte length, the chunk count and the SHA-256. Peter's rule: what can be reproduced is stored without redundancy. A coded copy is only for a file that could not be made again, and it sits beside the plain one under a reference of its own.
- **Storage is paid by the chunk.** Give every size in chunks and batch depth as well as bytes. Do not store a record as its own blob where a row in a file will do (DESIGN §4).
- **Treat every fetched file as hostile input.** Check length and SHA-256 against the index record before use, cap sizes, and run `vlean` with a timeout that ends everything the run started. A record, a claim, a publication and the verifier's own JSON are each brought to the documented shape where they enter; a field that is not of its type is absent.
- **A fault is not a verdict.** Exit status 1 is the verifier's rejection and nothing else. A failure of our own, or input in a shape nobody foresaw, is `no result` and status 2, never a traceback (THREATS T19). `vlean comparator` answers `rejected` for more than a bad claim, so its word alone is never reported as a rejection: `vlean verify` must reject the claim file too.
- **The tests do not leave the loopback.** A guard in `tests/conftest.py` fails any unit test that asks for another host.
- **Ask before spending.** Buying, topping up or diluting a postage batch spends xBZZ. Ask Peter first. The same goes for any upload to Swarm mainnet.
- **No secrets in the repo.** It is public. Feed signer keys and batch ids stay in the environment.
- **Spikes are throwaway.** Code lives in `spikes/<id>/`, the deliverable is `spikes/<id>/RESULTS.md`, and a spike that closes a decision updates DECISIONS.md in the same commit.

## Stack

- **Python ≥ 3.11**, as in the sibling repos. A library plus a small CLI. Standard library where it suffices. The read path is specified as a protocol, so that it can be written again in another language (D5 and D17, closed by Peter on 2026-12-31).
- **swarmfs** (0.16.0 at writing) for Swarm I/O: `fsspec.filesystem("bzz", stamp="auto", redundancy=0)`, `fs.put_blob` and `fs.read_reference` for files named by their bytes, `swarmfs.content_address` for references computed offline, and `swarmfs.stamps` (`suggest_depth`, `overflow_risk`, the `plan_*` calls) for postage questions that spend nothing. `fs.upload` returns a manifest reference and is not used to name a file. A range read should carry the header `Swarm-Lookahead-Buffer-Size: 0`, which swarmfs cannot send yet: without it Bee fetches 256 KiB for any range and waits for it (S4 §8).
- **recordstore** (0.26.0 at writing) for the catalogue: `put`, `get`, `commit`, `prove` and `verify_proof`, `swarm_store(topic, signer=…)` to publish and `swarm_store(topic, owner=…)` to follow, `local_first_store` for disk now and Swarm in the background. It writes 2.4 blobs a record and sends each small blob at redundancy level 1, three stamps, so neither the listing of every declaration nor the list of claims goes in it (DESIGN §5, S4). Feed signing needs `coincurve`: `uv pip install --python .venv/bin/python coincurve`.
- **vlean**, an external binary from `zksecurity/vlean`, built with the Rust toolchain its `rust-toolchain.toml` pins (1.100.0 at `5be3cca`). Pass `--json` on every call. Their Mathlib publication needs Git LFS.
- **Bee** for Swarm. Readers need a node or a gateway URL and no stamp. Writers need a usable postage batch. For a local node, follow what `../swarmblk/CLAUDE.md` and `../dappdata` do today, and check the current Bee release before pinning anything. A Bee that answers on `localhost:1633` may be a mainnet node, as it was on the spike machine on 2026-12-31 (Bee 2.8.5, light mode): reading its `/chainstate` is fine, and an upload through it is a mainnet upload. On 2026-12-31 Peter allowed the spikes to use that running node. Apart from the one claim D4 allows, only stand-in bytes go through it: seeded random data with the lengths and shapes of the real files, as `spikes/s3/roundtrip.py` makes them. Count the stamps each run uses and report them. bee-factory, which `../dappdata/CLAUDE.md` describes, is the way to a node that is not on mainnet, and it wants the same port.

Sibling checkouts are expected beside this one: `../swarmfs`, `../recordstore`, `../ontodag`, `../factbond`. Spikes that hash or talk to Bee run in a virtual environment with the first two installed from their checkouts: `uv venv .venv && uv pip install --python .venv/bin/python -e ../swarmfs -e ../recordstore`, then `.venv/bin/python spikes/…`. The system Python lacks swarmfs's keccak dependency.

## Environment

| Variable | Meaning |
|---|---|
| `QUODERAT_VLEAN` | path to the `vlean` binary; default `vlean` on `PATH` |
| `QUODERAT_BEE_URL` | Bee API; default `$BEE_API_URL`, then `http://localhost:1633` |
| `QUODERAT_BATCH` | postage batch for uploads; default `auto` (swarmfs picks the usable batch with the longest life) |
| `QUODERAT_INDEX` | owner address and topic of the index feed to follow |
| `QUODERAT_SIGNER` | private key of the index feed, writers only; never logged |
| `QUODERAT_HOME` | local cache; default `~/.local/share/quoderat`. Fetched claims and tables, pulled publications under `publications/`, and the last root of each feed followed |

Unit tests need no network and no `vlean` binary. Integration tests need `QUODERAT_VLEAN` and a running Bee, and skip cleanly without them.

## Layout

```
src/quoderat/
  cli.py        check, claim, pull, index, axioms, mirror
  vlean.py      the only place that runs the vlean binary; parses its JSON; names the keys
  wire.py       reader and writer for the line format of VLEAN.md §4; none of VLean's hashing
  swarm.py      fetch by reference from a node, a gateway or a directory; length and SHA-256 checks; the cache; upload
  index.py      the head of records and the tables of DESIGN §5, read by owner and topic or from a directory
  resolve.py    selector to claim to report: the index, the cache, open on demand
  pull.py       a publication into the local cache, checked against its record
  mirror.py     the writer's side: an index built in a directory, counted, and pushed only when told to
tools/          small scripts that are not part of the package
spikes/s0 … s6/ throwaway code, each with RESULTS.md
tests/          hand-written files in the documented format and a stand-in verifier; no VLean artefacts (D4)
docs/
```

## Working agreements

- A decision is open until Peter, or a spike result Peter has seen, closes it. Code that embodies a decision names its D-number.
- Numbers go in `RESULTS.md` with the command that produced them, the machine, and the commit of every tool.
- When VLean's behaviour differs from VLEAN.md, VLean is right: fix the document in the same commit and note the commit you observed it at.
- **Look upstream before each spike.** VLean and Leap change daily. Read the head of `zksecurity/vlean`'s `main` and the state of the pull requests named in VLEAN.md §10, as S0 does, and do not build on something that has not merged.
- Mark what was read apart from what was run. A figure taken from upstream's notes is theirs until a spike repeats it.
- Keep the README claim honest. The line a reader sees first must say what was checked and by what, in the terms of DESIGN §2.
