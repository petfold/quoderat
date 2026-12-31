# S5 — End to end: results

Run on 2026-12-31, between 14:40 and 15:00 UTC. Everything here was **run** unless a line says it was read or estimated.

**The store was a directory on this machine, not Swarm.** VLean's files may not go on a public network before D4 closes, and the Bee at hand is on mainnet. So the resolver read the real files from a local store in which each is named by the Swarm reference it would have, whole or by range, as from a node. Every verification below is the real `vlean` on the real bytes. What the same reads cost on Swarm is taken from S3 and S4, which measured them with stand-in bytes of the same lengths. Those lines are marked *estimated*.

## Setting

| | |
|---|---|
| Machine | Intel Core i7-6700HQ, 4 cores and 8 threads, 14 GiB RAM, SATA SSD |
| OS | Ubuntu 26.04.1 LTS, Linux 7.0.0-56 |
| vlean | `47a8e7ae`, built in S1; keys file SHA-256 `06617653cae39c22d6714e5bbeda75b37811c54cc6acead3c641b74635a5f476` |
| swarmfs, recordstore | 0.16.0 at `8056ad2`, for references computed offline; 0.26.0 at `58d4505`, for the head |
| Bee | sections 1 to 5: not used, but for one request to the public gateway that was meant to miss (control 9). Section 6: 2.8.5, the home light node on mainnet, to upload, and the public gateway `api.gateway.ethswarm.org` to read |

The resolver is `spikes/s5/resolve.py`, 581 lines. `seed` is the writer side: it fills the store and builds the index as S4 recommends, with a recordstore head of four records, and for each publication the `addresses`, `names` and `claims` tables. `check` is the reader.

## 1. A stored claim

`.venv/bin/python spikes/s5/resolve.py check address=3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d`, the cache empty:

```
accepted     3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d
statement    none: address given by you
axioms       Classical.choice 060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc, Quot.sound 194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8, propext 76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4   (allowed: the standard three)
root         51d792b50e7ea6965e4851446fc3a3353d0885122e46706f6a58ce9d27f3f020, from the empty tree 4eb417df5e6350e323b8fc7a1cdbe1f76c4be3d866b5e0a153ca947f2382ad07
verifier     vlean 47a8e7ae, keys 06617653cae39c22d6714e5bbeda75b37811c54cc6acead3c641b74635a5f476
claim        bzz://5d8022cb0c46889e1ae13c94d56bbfa42eda29782379c252a8005f7533545371   446,898 bytes   sha256 8313b829ed47024aeed228432bfbc2e58aae0002f7df0fdbe6bff27c106debb2   (stored claim)
```

Exit 0. The acceptance is the `vlean` binary's, on this machine, in this run, and it is unconditional as VLEAN §6 defines it. The address was given, so nothing here ties it to a statement.

| Run | Wall time | Requests | Bytes read |
|---|---|---|---|
| cold | 0.11 s, of which `vlean verify` 0.03 | 2: the `claims` table and the claim | 446,974 |
| warm, the claim in the cache | 0.11 s | 0 | 0 |
| by name, `check riemannHypothesis` | 0.11 s | 3 more: two `names` tables and a leaf's line | 43,181 |

*Estimated on Swarm, through a gateway:* 0.2 s for the table and 0.4 to 1.2 s for the claim, so under 2 s once the head is known. Reading the head is 3 to 6 s for the feed, unless the reader kept a root, and about 1 s for its records.

## 2. With a statement

`check riemannHypothesis --project ../vlean/examples/riemann-hypothesis`, the project already built:

```
accepted     3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d   riemannHypothesis
statement    Challenge.lean in this project, compared by vlean comparator
```

and the same four lines below. Exit 0. Here `vlean hash` gave the address from the project's own `Challenge.lean`, and `vlean comparator` accepted the claim against it.

| Step | Seconds |
|---|---|
| `vlean hash` | 69.6, and 44.9 in a second run |
| lookup and fetch | 0.01 |
| `vlean comparator` | 33.9, and 32.3 |
| `vlean verify`, for the report's details | 0.04 |
| **All** | **103.5**, at 3.6 GB of memory |

The time is Lean and Lake checking the project twice. quoderat and the store add nothing that shows. From a clean checkout the project must be built first: 7 min 24 s and 7.4 GiB in S1. That was not run again.

## 3. A Mathlib theorem with no stored claim

`check irrational_sqrt_two --record`, the cache empty. The resolver found the name in Mathlib's `names` table, found no stored claim, read the leaf's line and its path from the tree file, and wrote the claim itself (DESIGN §8, form (c), padded as form (a)).

```
accepted     0e7f5e3a4c49e72456486d0c5f5567fa5ece3f215f8e5a2a1393d38713168605
statement    none: the index gave this address for the name irrational_sqrt_two; not checked against a statement
axioms       Classical.choice 060a036f…, Quot.sound 194c418f…, propext 76f1e97f…   (allowed: the standard three)
root         084ec02d5f6f05d4519ba5ab1c796e6074e1bdc65bbf960f19fe5afa51875979, from the empty tree 4eb417df5e6350e323b8fc7a1cdbe1f76c4be3d866b5e0a153ca947f2382ad07
verifier     vlean 47a8e7ae, keys 06617653cae39c22d6714e5bbeda75b37811c54cc6acead3c641b74635a5f476
claim        bzz://ac6ea1a00aa52ad4a78cbe6ccbaec98343ac899a77800792283de0ce6921eea8   577,642 bytes   sha256 f44c225c0ce2239543ca499813b15ef59543a4f2aa465095e86ae2fc553b2cb9   (composed from the leaf's line and the tree file, now stored)
```

The axiom lines are shortened here. The script prints them whole. The reference is computed offline. Nothing was uploaded.

| Route | Wall time | Peak memory | Requests | Bytes read |
|---|---|---|---|---|
| composed, the first time | 0.44 s | 42 MB | 27 | 653,135, of which the proof line 573,546 |
| the same name again: the stored claim | 0.11 s | | 5 | 620,901 |
| another declaration, `Real.pi_gt_three`, the proof in the cache | 0.11 s | | 24 | 80,409 |
| by pulling the publication and running `vlean open` | 14.8 s | 675 MB | 3 | 374,611,303 |

- **The second run took path 1**, as the runbook asks.
- **The composed claim is the opened one.** Header, set and proof lines are the same bytes, and so is the opening once the padding is taken out. The proof line starts at byte 4,096.
- **Composing is the route.** It needs 80 KB for a declaration once the proof is in hand, against 375 MB and 675 MB of memory for opening.
- *Estimated on Swarm, through a gateway:* the 27 requests in turn are 5 to 6 s at 0.2 s each. Grouped as they depend on each other they are about seven round trips and the proof: about 2 s. Pulling the publication is 92,172 chunks, minutes at the rate S3 saw.

## 4. Through a base

`check address=4884c4642207dca43527723d69473a01779f411776b4d82f070f19e803428aae --route open --pub 51d792b5…`: `riemannZeta`, which lives in the Mathlib layer, opened under the root of the Riemann hypothesis publication. The resolver took that publication's `base` root from its record, found the publication with that root in the head, and passed its file with `--base`.

Accepted, exit 0, from the empty tree to `51d792b50e7ea6965e4851446fc3a3353d0885122e46706f6a58ce9d27f3f020`. A claim of 447,742 bytes, in 16.3 s and 711 MB, with both publications read: 393,868,514 bytes.

## 5. Controls

Each must fail closed. `A` is the address of `riemannHypothesis` at Mathlib v4.36.0.

| # | Case | Printed | Exit | As written |
|---|---|---|---|---|
| 1 | the index gives another declaration's claim for `A`; a statement is given | `rejected … by vlean comparator: missing opening for the statement of "riemannHypothesis" (address 3ce705e0…` | 1 | yes |
| 2 | the index gives another declaration for the name; no statement | `accepted 4aba957b…b761`, then `statement none: the index gave this address for the name riemannHypothesis; not checked against a statement` | 0 | yes, see below |
| 3 | the claim's bytes do not match the recorded SHA-256 | `no result the claim: the SHA-256 of the fetched bytes does not match the record` | 2 | yes |
| 4 | a stored claim whose before root is not the empty tree | `no result the stored claim does not start from the empty tree: its before root is 084ec02d…` | 2 | yes |
| 4b | the same file given to `vlean verify` by hand, without `--initial` | `nonempty initial root requires --initial; …` and `{"result":"rejected"}` | 1 | yes |
| 5 | the statement built at Lean 4.37.1 and Mathlib v4.37.1 | `no result no claim for 301a57de…16d6, the address your build gives riemannHypothesis` / `the name is published at 3ce705e0…891d, built from Lean 4.36.0 and mathlib v4.36.0` / `your project pins Lean 4.37.1 and mathlib v4.37.1` / `an address covers every definition under the statement; rebuild at the published revisions to compare` | 2 | yes, with the hash replayed |
| 6 | a claim recorded under other keys | `no result verifier keys do not match: the publication is recorded under keys ffffffff…, this verifier has 06617653…` | 2 | yes, by the record |
| 7 | `vlean` missing | `no result the vlean binary is missing: /nonexistent/vlean` | 2 | yes |
| 7b | `vlean` given 0.001 s | `no result vlean verify did not finish in 0.001 s` | 2 | yes |
| 8 | the index gives the published claim for another address | `rejected 4aba957b…b761` / `by vlean verify: requested address missing: 4aba957b…b761` / `this is the verifier's answer about this claim file, not about the statement` | 1 | yes |
| 9 | before section 6's upload: the stored claim asked of the public gateway, where nobody had put it: `check address=A --claims-from https://api.gateway.ethswarm.org` | `no result fetch failed: 5d8022cb…5371 from https://api.gateway.ethswarm.org: HTTP Error 404: Not Found`, after 4.2 s | 2 | yes |
| + | an inductive type by name, `Nat` | `no result this kind of declaration needs your export` | 2 | DESIGN §6 |
| + | a name the index does not have | `no result the index has no declaration named …. That is a miss, not a verdict` | 2 | |
| + | an address the index does not have | `no result no claim for …` / `a miss is not a verdict on the statement` | 2 | |
| + | a name in both layers, `ENNReal.exists_mem_Ico_zpow` | `no result the index has 2 declarations named …; choose one by address:` and both, each with its publication's root | 2 | DESIGN §5 |

Notes on four of them:

- **2 showed a fault in the report's shape.** As DESIGN §6 drew it, the first line carries the name. With a poisoned index that line read `accepted 4aba957b…b761 riemannHypothesis`, for the address of `NeZero.ne._simp_1`. The second line said the name came from the index, but a reader stops at the first. The script now leaves the name off the first line when it comes from the index alone. DESIGN §6 is changed to match.
- **4** has S1's control file as its claim, the published claim with the before root replaced. The resolver reads the header itself and does not hand such a claim to the verifier.
- **5** replays the output of `vlean hash` that S1 recorded for that project. The project's build was 7 GiB and S1 removed it. The resolver's part is the lookup and the report, and those ran.
- **6** compares the keys named in the record with the local verifier's. The second line of defence, S1's probe claim, needs a claim made under other keys or a second binary, and neither was at hand.

## 6. The published claim, from Swarm

Run on 2026-12-31 from 19:21 to 19:27 UTC. That evening Peter closed D4 for one file, VLean's published claim for `riemannHypothesis`: "option 1. So go ahead with the Riemann". Upstream was read first. vlean#101 had no answer and no objection. `main` was `0a94f8e8`, where the claim, the keys file and `LICENSE` are the same blobs as at `47a8e7a`.

`.venv/bin/python spikes/s5/publish.py --upload` with the three files sent each through the home node with `put_blob` at redundancy level 0 (D7), and read each back whole through the public gateway.

| File | From `zksecurity/vlean` | Bytes | Chunks | Reference | SHA-256 |
|---|---|---|---|---|---|
| `riemannHypothesis.vclaim` | `examples/riemann-hypothesis/`, the same blob at `47a8e7a` and `0a94f8e8` | 446,898 | 111 | `5d8022cb0c46889e1ae13c94d56bbfa42eda29782379c252a8005f7533545371` | `8313b829ed47024aeed228432bfbc2e58aae0002f7df0fdbe6bff27c106debb2` |
| `LICENSE` | the top directory, the same blob at both | 11,358 | 4 | `4078476166da0461707487c39b408ce63d37661b3a8d3552f989fca8e34fa048` | `c95bae1d1ce0235ecccd3560b772ec1efb97f348a79f0fbe0a634f0c2ccefe2c` |
| `NOTICE` | the top directory at `0a94f8e8` | 262 | 1 | `90323821822c716443ef17685e31c85ce5db5950cd7de236e4a5a79d6ce6823d` | `8fd4449598248aaa52a7030ee43fbcbcdad7ccb825092d924e111712fd132ae3` |

- **116 chunks and 116 stamps, as counted offline**, from a batch of depth 20. No xBZZ was spent. Each reference came out as computed offline.
- `put_blob` took 0.1 s. The gateway returned the whole claim 2.4 s later and the other two within a second, every byte the same.
- The licence and the notice go with the claim because the Apache License 2.0 asks that of whoever passes the work on. The notice is the one upstream has today. At `47a8e7a` it had one more sentence, about a `third_party/` directory that vlean#102 has since removed.
- The copy lasts as long as the batch does: 30 days from that evening, longer if the batch is topped up. It cannot be withdrawn before.
- The claim was checked under the keys named in the setting above, which `47a8e7a` carries and `0a94f8e8` has unchanged (D6).

**The resolver, with the claim's bytes from Swarm.** `check address=3ce705e0… --claims-from https://api.gateway.ethswarm.org`, the local cache emptied first:

```
accepted     3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d
statement    none: address given by you
axioms       Classical.choice 060a036f…3bbc, Quot.sound 194c418f…27c8, propext 76f1e97f…9bc4   (allowed: the standard three)
root         51d792b50e7ea6965e4851446fc3a3353d0885122e46706f6a58ce9d27f3f020, from the empty tree 4eb417df5e6350e323b8fc7a1cdbe1f76c4be3d866b5e0a153ca947f2382ad07
verifier     vlean 47a8e7ae, keys 06617653cae39c22d6714e5bbeda75b37811c54cc6acead3c641b74635a5f476
claim        bzz://5d8022cb0c46889e1ae13c94d56bbfa42eda29782379c252a8005f7533545371   446,898 bytes   sha256 8313b829ed47024aeed228432bfbc2e58aae0002f7df0fdbe6bff27c106debb2   (stored claim, fetched from https://api.gateway.ethswarm.org)
```

| Run | Printed | Seconds | Fetched from Swarm | Exit |
|---|---|---|---|---|
| by address, through the gateway | `accepted`, as above | 1.62, and 1.69 a second time | 1 request, 446,898 bytes | 0 |
| by address, through the home node, a minute after it uploaded the file | `accepted` | 2.88 | 1 request | 0 |
| by name from the index, through the gateway | `accepted 3ce705e0…` with no name beside it, then `statement none: the index gave this address for the name riemannHypothesis; not checked against a statement` | 1.75 | 1 request | 0 |
| by address again, the claim now in the local cache | `accepted`, the last line ending `(stored claim, from the local cache)` | 0.04 | nothing | 0 |
| from the statement: `check riemannHypothesis --project ../vlean/examples/riemann-hypothesis --claims-from …` | `accepted 3ce705e0… riemannHypothesis`, then `statement Challenge.lean in this project, compared by vlean comparator` | 78.9: `vlean hash` 45.4, the fetch 1.9, `vlean comparator` 31.6, `vlean verify` 0.03. 3.4 GB at the peak | 1 request | 0 |

Every `accepted` here is `vlean` exiting 0 with `"result":"accepted"`, not conditional, from the empty tree, in that run.

**By hand, with no quoderat:**

```sh
curl -s -o rh.vclaim https://api.gateway.ethswarm.org/bytes/5d8022cb0c46889e1ae13c94d56bbfa42eda29782379c252a8005f7533545371
sha256sum rh.vclaim
vlean verify rh.vclaim --address 3ce705e034b7e6c30f5148f80d350c7f2eecde4e1f9bc0570b772d183fb3891d --json \
  --allow-axiom 060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc \
  --allow-axiom 194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8 \
  --allow-axiom 76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4
```

gave 446,898 bytes with the SHA-256 above, and `vlean` at `47a8e7a` exited 0 with `"result":"accepted"`, `"conditional":false` and an empty initial basis.

**Controls, with the claim on Swarm.** `B` is the address of `NeZero.ne._simp_1`.

| # | Case | Printed | Exit |
|---|---|---|---|
| 10 | the index gives the claim on Swarm for `B`; the claim is fetched through the gateway | `rejected 4aba957b…b761` / `by vlean verify: requested address missing: 4aba957b…b761` / `this is the verifier's answer about this claim file, not about the statement` | 1 |
| 11 | the record's SHA-256 is not that of the bytes Swarm returns | `no result the claim: the SHA-256 of the fetched bytes does not match the record` | 2 |
| 12 | a node that lies: `liar.py … flip` answers with one byte changed | `no result the claim: the SHA-256 of the fetched bytes does not match the record` | 2 |
| 13 | it answers with one byte more (`grow`) | `no result fetch refused: 5d8022cb…5371 is larger than the 446,898 bytes its record allows` | 2 |
| 14 | it answers with the last byte missing (`shrink`) | `no result the claim: 446,897 bytes fetched, the record says 446,898` | 2 |
| 15 | the cache file damaged by one byte | not used: the claim is fetched again, and `accepted` | 0 |
| 16 | an address the index does not have | `no result no claim for 0000…0001` / `a miss is not a verdict on the statement` | 2 |

Control 15 found a fault first. The cache gave back a file by its name without hashing it, and the report said `fetched from` the gateway when the bytes came from the cache. Both are fixed in the script: a cache file is checked like any other, and the last line says where the bytes came from in that run.

**What this run did not do:**

- **The index stayed on local disk.** The resolver took the claim's reference, length and SHA-256 from its local `claims` table, then fetched the bytes from Swarm. Reading tables from Swarm was measured in S4 with stand-in bytes. The real tables are built from VLean's publications, which D4 still holds back.
- A claim composed for a Mathlib theorem (section 3) and the path through a base (section 4) did not run from Swarm. They need the publications' data there.
- One machine did both the upload and the reading. The gateway was the second node.

## What S5 settles

| For | What S5 gives |
|---|---|
| The question | From an address to an accepted stored claim: 0.11 s from the local store, and 1.6 s with the claim fetched from Swarm through a gateway (section 6). With the index read from Swarm as well, about 3 s by estimate: the head 1 s, the `claims` table 0.2 to 0.8 s, the claim 1.6 s. The earlier estimate of under 2 s was too low. From a statement: 104 s, all of it Lean. From a name with no stored claim: 0.44 s here by composing, 2 to 6 s estimated on Swarm. |
| Gate 1 of the roadmap | **Met, with the index on local disk** (section 6). The published claim, fetched from Swarm through a gateway, was accepted unconditionally, by address and from the statement, and the wrong-address and altered-bytes controls failed closed. |
| D9 | Composing works inside a resolver. It beats opening by 14 s and 630 MB of memory, and by 375 MB of download. |
| D8 | The layout S4 recommends carries every path here: a head of four records and three tables for each publication. |
| D14, D15 | Hold as designed. The resolver checks the before root itself. `vlean hash` runs first and the comparator after. |
| DESIGN §6 | One change: no name on the first line when the name comes from the index alone. |

For Phase 1: the leaf's line is read twice when the selector is a name, and the requests of a lookup should go out in groups. Both are in the estimates above.

Not done: any of this over Swarm with VLean's bytes; the statement path from a clean checkout; the probe test for other keys.
