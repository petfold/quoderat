# CLAUDE.md — quoderat

quoderat makes machine-checked proofs retrievable by what they prove. Version 0 does one thing: it stores [VLean](https://github.com/zksecurity/vlean) publications and claims on Ethereum Swarm, and resolves a Lean declaration's address to a claim that the `vlean` verifier accepts on the user's own machine. It is transport and index. It verifies nothing itself.

The name is *quod erat*, "which was". Euclid's proofs end *quod erat demonstrandum* and his constructions *quod erat faciendum*. The store is for things already shown or already done.

## Read first

1. [docs/DESIGN.md](docs/DESIGN.md) — what quoderat is, the trust statement, the pieces
2. [docs/VLEAN.md](docs/VLEAN.md) — the VLean facts the design rests on, and where each was read
3. [docs/SPIKES.md](docs/SPIKES.md) — Phase 0: six experiments that decide whether to build
4. [ROADMAP.md](ROADMAP.md) — phases and gates
5. [docs/DECISIONS.md](docs/DECISIONS.md) and [docs/THREATS.md](docs/THREATS.md)

[docs/PROPOSAL.md](docs/PROPOSAL.md) is the larger idea this is the first slice of. It is context, not the task.

## Where we are

**Phase 0, not started (2026-12-31).** No code exists. Nothing in these documents has been run. Every VLean fact was read from its repository at commit `5be3cca` (2026-12-30) and its blog post of 2026-12-27, and none has been reproduced. S1 reproduces the basics first.

Waiting on the owner (Peter):

- filing the VLean issue ([docs/outreach/vlean-issue.md](docs/outreach/vlean-issue.md)), which opens D4 and D13;
- creating `petfold/quoderat` and claiming `quoderat` on PyPI (free on PyPI and crates.io on 2026-12-31).

This is a side project. Prefer the smallest thing that answers a spike's question. Do not start Phase 1 before the Phase 0 gate.

## Hard rules

- **quoderat verifies nothing.** An acceptance is the `vlean` binary exiting 0 with `"result":"accepted"`, on this machine, in this run. Never report a claim as accepted on the strength of the index, a cached flag, a filename, a display name or a Swarm reference.
- **Report exactly what was accepted.** Print the address, the axiom addresses, the before and after roots and the verifier build. If `conditional` is true or `initial.basis` is not `empty`, say so on the same line: that is not an unconditional proof. Never print "true" or "proved". What a statement means is the user's to establish (DESIGN §2).
- **The index is untrusted.** Names are lookup hints. Anyone who needs to rely on a result computes the address from their own statement (`vlean hash`, or `vlean comparator` with a challenge file).
- **No VLean source or artefacts in this repository, and nothing of theirs on a public network, until D4 closes.** Their repository has no licence. Call `vlean` as an external binary built from their checkout. Spikes use a local Bee only.
- **Never reimplement VLean's hashing or proof checking.** Addresses, set digests, tree nodes and verification come from the `vlean` binary. quoderat may read and write the documented line format (VLEAN.md §4) and nothing deeper.
- **Name the verifier.** Every stored record names the VLean commit it was produced and checked with. A claim verifies only under a binary with matching embedded keys.
- **Bytes on Swarm are reproducible.** Upload with the redundancy level named explicitly (D7), and record it with the reference, the byte length and the SHA-256.
- **Treat every fetched file as hostile input.** Check length and SHA-256 against the index record before use, cap sizes, and run `vlean` with a timeout.
- **Ask before spending.** Buying, topping up or diluting a postage batch spends xBZZ. Ask Peter first. The same goes for any upload to Swarm mainnet.
- **No secrets in the repo.** It will be public. Feed signer keys and batch ids stay in the environment.
- **Spikes are throwaway.** Code lives in `spikes/<id>/`, the deliverable is `spikes/<id>/RESULTS.md`, and a spike that closes a decision updates DECISIONS.md in the same commit.

## Stack

- **Python ≥ 3.11**, as in the sibling repos. A library plus a small CLI. Standard library where it suffices.
- **swarmfs** (0.16.0 at writing) for Swarm I/O: `fsspec.filesystem("bzz", stamp="auto")`, `fs.upload`, `fs.download`, `fs.open`, and `swarmfs.content_address` for references computed offline.
- **recordstore** (0.26.0 at writing) for the index: `put`, `get`, `commit`, `prove` and `verify_proof`, `swarm_store(topic, signer=…)` to publish and `swarm_store(topic, owner=…)` to follow, `local_first_store` for disk now and Swarm in the background.
- **vlean**, an external binary from `zksecurity/vlean`, built with the Rust toolchain its `rust-toolchain.toml` pins (1.100.0 at `5be3cca`). Pass `--json` on every call. Their Mathlib publication needs Git LFS.
- **Bee** for Swarm. Readers need a node or a gateway URL and no stamp. Writers need a usable postage batch. For a local node, follow what `../swarmblk/CLAUDE.md` and `../dappdata` do today, and check the current Bee release before pinning anything.

Sibling checkouts are expected beside this one: `../swarmfs`, `../recordstore`, `../ontodag`, `../factbond`.

## Environment

| Variable | Meaning |
|---|---|
| `QUODERAT_VLEAN` | path to the `vlean` binary; default `vlean` on `PATH` |
| `QUODERAT_BEE_URL` | Bee API; default `$BEE_API_URL`, then `http://localhost:1633` |
| `QUODERAT_BATCH` | postage batch for uploads; default `auto` (swarmfs picks the usable batch with the longest life) |
| `QUODERAT_INDEX` | owner address and topic of the index feed to follow |
| `QUODERAT_SIGNER` | private key of the index feed, writers only; never logged |
| `QUODERAT_HOME` | local cache; default `~/.local/share/quoderat` |

Unit tests need no network and no `vlean` binary. Integration tests need `QUODERAT_VLEAN` and a running Bee, and skip cleanly without them.

## Layout (planned)

```
src/quoderat/
  cli.py        mirror, pull, claim, check, index
  vlean.py      the only place that runs the vlean binary; parses its JSON; names the build
  wire.py       reader and writer for the line format of VLEAN.md §4; no hashing
  swarm.py      upload, fetch, range reads through swarmfs; length and SHA-256 checks; the cache
  index.py      the recordstore schema of DESIGN §5 and its queries
  resolve.py    selector to claim: index, cache, open on demand
spikes/s1 … s6/ throwaway code, each with RESULTS.md
tests/          hand-written files in the documented format; no VLean artefacts (D4)
docs/
```

## Working agreements

- A decision is open until Peter, or a spike result Peter has seen, closes it. Code that embodies a decision names its D-number.
- Numbers go in `RESULTS.md` with the command that produced them, the machine, and the commit of every tool.
- When VLean's behaviour differs from VLEAN.md, VLean is right: fix the document in the same commit and note the commit you observed it at.
- Keep the README claim honest. The line a reader sees first must say what was checked and by what, in the terms of DESIGN §2.
