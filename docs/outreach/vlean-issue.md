# Issue for zksecurity/vlean

Status: drafted 2026-12-31, not yet filed. When filed, put the link here and in DECISIONS.md (D4, D13).

**Title:** Licence, and a content-addressed home for publications

---

Thanks for VLean. Two questions and an offer.

**1. Licence.** I could not find a licence file or a `license` field in the Cargo manifests (at `5be3cca`). Could you add one? I would like to build on the CLI and mirror the published examples, and would rather not guess what is allowed.

**2. Where publications live.** The blog suggests committing only statements and keeping the proof elsewhere, and bases are resolved by after root among local files. Is a registry or hosting scheme planned?

**The offer.** I work on Ethereum Swarm tooling ([swarmfs](https://github.com/petfold/swarmfs), [recordstore](https://github.com/petfold/recordstore)). Swarm is content-addressed storage, so "fetch a base by its root" is a natural fit. I am starting a small layer outside VLean, `quoderat`:

- publications stored on Swarm and found by after root;
- an index from declaration address to a cached `.vclaim`, so checking one theorem needs no library download;
- nothing trusted: every answer is checked by `vlean verify`, called as an external binary.

It needs no change to VLean. Later, a way to resolve `--base` by root through an external command would let it plug in cleanly. Would you consider a PR for that once there is a demo?

If you already have something planned here, I would rather fit in with it than duplicate it.
