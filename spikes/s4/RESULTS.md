# S4 — The index at scale: results

Run on 2026-12-31, between 14:00 and 14:40 UTC. Everything here was **run** unless a line says it was read.

The tables were built on this machine from S2's listing of Mathlib's publication and stayed here. **What went onto Swarm was stand-in data**: seeded random bytes the size of a slice of a table, and a catalogue whose every address, reference and digest is seeded random hex. Nothing of VLean's (D4).

## Setting

| | |
|---|---|
| Machine | Intel Core i7-6700HQ, 4 cores and 8 threads, 14 GiB RAM, on a home connection |
| OS | Ubuntu 26.04.1 LTS, Linux 7.0.0-56 |
| Bee, the uploading node | 2.8.5 (`2.8.5-e7eff185`), a light node on mainnet, as in S3 |
| The second node | the public gateway `api.gateway.ethswarm.org` |
| swarmfs | 0.16.0 at `8056ad2` |
| recordstore | 0.26.0 at `58d4505`, with coincurve 21.0.0 for the feed's signature |
| vlean | not used. The listing is S2's, made from the publication at `47a8e7a` |

**What the run used:** 1,331 stamps of the same batch as S3: 517 for the slice and 814 for the catalogue. No xBZZ. With S3's 1,618 that is 2,949 stamps, 0.28% of the batch. Section 8 was measured afterwards and used 775 more: 3,724 in all, 0.36%.

## 1. The sizes

`.venv/bin/python spikes/s4/tables.py spikes/s2/data/mathlib-listing.jsonl --second spikes/s2/data/rh-listing.jsonl --out spikes/s4/data` (22 s, 771 MB at the peak, of which the tables took 6.8 s to build).

| Table, 739,452 rows sorted by key | Row | Bytes | Chunks |
|---|---|---|---|
| `addresses`, wide: address, info, leaf number, set, offset, length, place | 80 | 59,156,160 | 14,557 |
| `addresses`, pointer: address, offset, length, place | 43 | 31,796,436 | 7,825 |
| **`addresses`, prefix: first 8 bytes of the address, offset, length, place** | **19** | **14,049,588** | **3,459** |
| **`names`: first 8 bytes of SHA-256 of the display name, offset, length, place** | **19** | **14,049,588** | **3,459** |
| `names` as text, sorted, with offset, length and place | 55 on average | 40,678,610 | 10,011, and 121 for a sparse top |

Offset and length are those of the leaf's line in the unpacked publication. Place is the leaf's position in the tree: its depth in one byte and its turns from the root in three. The leaf's line holds everything else, and the reader fetches it anyway to make a claim. So the 19-byte row is enough.

No two rows share their 8-byte key, in either table.

**The first draft's form**, one recordstore record per declaration and one per name (`.venv/bin/python spikes/s4/catalogue.py draft spikes/s2/data/mathlib-listing.jsonl`):

| Declarations | Records | Blobs | Blobs a record | Bytes | Stamps as recordstore uploads | Stamps at level 0 | Build and commit, s |
|---|---|---|---|---|---|---|---|
| 10,000 | 20,000 | 48,587 | 2.43 | 8,796,369 | 145,761 | 48,587 | 1.2 |
| 100,000 | 200,000 | 488,466 | 2.44 | 86,357,719 | 1,465,398 | 488,466 | 16.7 |
| 739,452, scaled from the row above | 1,478,904 | 3,611,972 | | 638,573,880 | 10,835,915 | 3,611,972 | |

That is a batch of depth 24, or 23 if every blob went up at level 0. The two tables are 6,918 chunks. The first draft's form costs 1,566 times the stamps for the same information. It was not built at full size.

Two things about recordstore make the count:

- **A record is 2.4 blobs**: its value, its own trie node, and a share of the nodes above.
- **A blob that fits one chunk goes up at redundancy level 1**, which Bee stores as three chunks: the chunk and two copies elsewhere. That is recordstore's own choice, and the reference is still the one computed offline. It triples the stamps.

## 2. One read finds a row

Addresses are hashes, so a row's place can be estimated from its key. But the keys are **not spread over all 256-bit values**. In all 739,452 addresses, and in the info digests too, every group of four bytes is below `0x78000001`. An estimate that assumes the whole range misses every time: the first run of this spike found 1 key in 1,000.

So the writer measures two numbers when it builds a table and states them in the table's record:

- `span`: one more than the first four bytes of the largest key. `0x77fffa15` for Mathlib's `addresses`.
- `reach`: the furthest any row lies from `key / span × rows`. 843 rows for `addresses`, 1,005 for `names`.

The reader reads the rows from `estimate − reach` to `estimate + reach` in one range request. If the key is not among them, it is not in the table. Nothing about VLean's hash is assumed: the writer measures, and a table whose keys are bunched would show a large `reach`.

Counted offline, 1,000 present keys and 1,000 absent ones for each table:

| Lookup in | How | Rows read | Bytes | Chunks at most | Reads | Present found | Absent settled |
|---|---|---|---|---|---|---|---|
| `addresses` | one read, ±843 rows | 1,687 | 32,053 | 9 | 1 | 1,000 | 1,000 |
| `addresses` | one read, ±256 rows | 513 | 9,747 | 4 | 1 | 606 | 620 |
| `addresses` | halving, down to a block of 64 rows | 14 single rows and a block | 1,482 | 15 | 15 | 1,000 | not tried |
| `names` | one read, ±1,005 rows | 2,011 | 38,209 | 11 | 1 | 1,000 | 1,000 |

A row lies 184 rows from its estimate at the median, 606 at the 90th percentile.

## 3. What the reads cost on Swarm

`.venv/bin/python spikes/s4/reads.py upload a`, then `gateway a`, then `node a` 25 minutes later. One fresh stand-in blob of 2 MiB, reference `4648686db110a64ce6e37164692fdfee67f677d8f60b74953822b5d4a0053da0` as predicted offline. Every lookup reads chunks that no reader had asked for before, or so the script assumed. Section 8 corrects that.

| Lookup, cold | Through | Lookups | Requests | Bytes | Median, ms | 90%, ms | Slowest, ms |
|---|---|---|---|---|---|---|---|
| `addresses`, one read | gateway | 8 | 1 | 32,053 | 196 | 378 | 387 |
| the same again, warm | gateway | 8 | 1 | 32,053 | 193 | 219 | 282 |
| `names`, one read | gateway | 8 | 1 | 38,209 | 193 | 194 | 414 |
| a tree path (S6, cut at 16): 17 ranges together, then 1 | gateway | 5 | 18 | 1,364 | 406 | 925 | 925 |
| the same 18 ranges one after another | gateway | 3 | 18 | 1,364 | 3,609 | 3,918 | 3,918 |
| `addresses`, one read | the home light node | 5 | 1 | 32,053 | 1,077 | 1,325 | 1,325 |
| a tree path: 17 ranges together, then 1 | the home light node | 4 | 18 | 1,364 | 1,347 | 1,730 | 1,730 |

- **A cold lookup in either table is one request: 0.2 s through a gateway, 1.1 s through a light node at home.** Halving would be 15 requests in a row. Section 8 takes the two routes apart: the 0.2 s holds on a connection in use, and half of the 1.1 s is Bee reading ahead.
- **A tree path is two round trips when its ranges go out together**: 0.4 s through the gateway against 3.6 s in turn. S6 left this unmeasured.
- The runbook asked for 1,000 present and 1,000 absent lookups through the second node. A cold read needs chunks nobody has read, and each costs a slot of a batch that is not ours. So the 2,000 were counted offline, and 8 of each size were timed.

## 4. The catalogue in recordstore

The records of DESIGN §5 for two publications, one set of keys and *n* claims, with stand-in values (`.venv/bin/python spikes/s4/catalogue.py count`, offline):

| Claims | Records | Blobs | Bytes | Stamps as recordstore uploads | Blobs fetched for one claim, cold | For an absent key | One more claim: new blobs | Its stamps |
|---|---|---|---|---|---|---|---|---|
| 109 | 113 | 271 | 120,457 | 813 | 7.6, at most 9 | 5.8 | 9 | 27 |
| 1,000 | 1,004 | 2,328 | 1,048,386 | 6,984 | 8.4, at most 10 | 6.4 | 8 | 24 |
| 10,000 | 10,004 | 23,338 | 10,429,536 | 70,014 | 9.3, at most 11 | 7.2 | 11 | 33 |

`prove` and `verify_proof`, for a present and an absent key: 6 to 8 trie nodes, 4.5 to 10.3 KB as JSON, 0.1 to 0.2 ms each to make and to check.

**On Swarm, at the first set's size** (`catalogue.py push`, then `read`): 113 records went up through `swarm_store` under a throwaway feed in 6.1 s and took **814 stamps**: 813 as counted, and one for the feed's update. Root `f21e1364b068e682acb576ffa4fbe915fd3b3e272ea582102aed95a1cddcc02c`. Read by owner and topic, each time by a store with nothing cached:

| Read | Through the gateway | Through the home light node |
|---|---|---|
| the feed, to the catalogue's root | 3.1 to 5.4 s, four tries | 6.1 to 6.7 s, three tries |
| one claim's record, from a known root | median 2.1 and 2.4 s in two runs, slowest 7.1 and 12.2 s | median 1.2 s, slowest 2.8 s |
| a key that is absent | 6.8 s, one try | not tried |
| every record, 113 of them, by one store | 5.0 and 5.3 s | not tried |

The runbook's step used `local_first_store` to push. `swarm_store` was used instead: it commits and updates the feed in one call, which is all this measures.

**What this shows.**

- **Finding a claim's record costs more than fetching and checking the claim.** The feed and the record take 5 to 8 s cold. The claim itself is a 1 s fetch (S3) and a 0.03 s verification (S1).
- **The catalogue of 109 claims costs more stamps than the claims.** 814 against 577 chunks for the whole first set. Together they are 1,391 and need a batch of depth 18, where the claims alone fit depth 17.
- **Each claim added costs 24 to 33 stamps of catalogue**, for a claim that itself costs 3.
- The feed lookup is slow because finding the newest update means asking for the one after it and waiting for the network to say no.

## 5. A second publication

The Riemann hypothesis publication's own 38,906 leaves, as its own two tables: 739,214 bytes and 184 chunks each. `reach` is 140 rows for `addresses` and 119 for `names`, so a read is 5,339 or 4,541 bytes.

- **No address is in both layers.**
- 1,114 display names are in both, as S2 found. Each is found in both `names` tables, by one read of each. The resolver lists both.
- 1,000 addresses of the second layer: found there, and settled as absent from Mathlib's table, 1,000 of 1,000.
- 1,000 addresses in neither: settled as absent by one read of each table, 1,000 of 1,000.

So a resolver reads one table for each publication it follows, all at once, and the cost is the slowest of them.

## 6. The layout recommended

For D8, which Peter closed that evening by taking this layout:

1. **`addresses` and `names` as 19-byte rows**, as in bold above, with `rows`, `span` and `reach` in the publication's record. One read a lookup.
2. **`names` keyed by SHA-256 of the display name.** A third of the size of names as text, and one read without a sparse top. It cannot list names by prefix. The names are still in the publication, for whoever wants a browser.
3. **Claims in a table too, not one record each.** A sorted file of 76-byte rows: 8 bytes of the address, the claim's reference, its SHA-256 and its length. 4 chunks for 109 claims, 20 for 1,000, 189 for 10,000, read whole or by one range. It is rewritten when claims are added.
4. **recordstore for the head only**: the schema, the keys, and one record for each publication that names its tables. A handful of records: by the counts of section 4 some 45 stamps, and three or four fetches to read one. That is an estimate, not a run.
5. **A reader keeps the last root it resolved** and uses it at once. It asks the feed in the background, or when a lookup misses. The feed is then off the path of every lookup but the first.
6. **A publication's record also names a small file with its header and set lines**, which a composed claim needs (S6).

With 3 and 4 the first set and its whole index are about 626 stamps and fit the smallest batch.

## 7. Everything for every declaration, counted again

| Stored | Chunks |
|---|---|
| Both publications as published | 36,814 |
| Mathlib's publication unpacked, for leaf lines by range | 92,172 |
| The tree file, cut at 16 (S6) | 12,261 |
| `addresses` and `names` for both publications | 7,286 |
| **Together** | **148,533** |

One batch of depth 20, which holds 226,135 at 1% risk: 108 xBZZ a year at S3's price. The tables add 7.9% to the unpacked publication. S3's table had guessed 168,545.

## 8. Why the gateway was faster, and what Bee reads ahead

Peter asked, on seeing section 3, why a public gateway beat his own node. Measured the same day between 15:10 and 15:30 UTC. `spikes/s4/lookahead.py upload b` put a fresh stand-in of 3 MiB on Swarm at 15:18: reference `4f2bdea9664343eb9a1f40e42abadf3ea1b589cca6941ca3516520b446571ab3`, as predicted offline, 775 chunks and 775 stamps. `gateway b` ran 30 s later and `node b` four minutes later, when the node no longer held what it had uploaded. `held b` and `idle b` followed. Each test has chunks of its own, placed so that nothing one read fetches can serve another. The connection times are `curl -w` against the gateway's `/health`. The node's own figures are its `/pingpong/{peer}` and the `bee_retrieval_retrieve_chunk_time` histogram in its `/metrics`.

**This machine is 0.2 s from the gateway, and its node is 0.4 s from its peers. For one read the gateway needs one exchange with us. The node needs up to three with its peers, one after another, and Bee waits for 256 KiB it was not asked for.**

| What | ms |
|---|---|
| Gateway: opening a TCP connection | 220, 223, 233 |
| Gateway: `GET /health` on an open connection, which reads nothing from Swarm | 200, 200, 201, 202 |
| Gateway: one chunk by its address, never asked for before | 194, 195, 196, 246, 319, 1,201 |
| Gateway: a table read of 32,053 bytes, never asked for before | 185, 187, 208, after a first of 367 |
| Home node: `/pingpong` to 12 of its 143 peers | median 400, from 238 to 1,134 |
| Home node: one chunk by its address, not held | median 592 of 6, from 397 to 1,439; median 402 for 9 chunks of section 3's slice |
| Home node: every retrieval since it started, 193,211 of them | 2% under 0.25 s, 84% from 0.25 to 0.5 s, 13% from 0.5 to 1 s, 1% longer |
| Home node: 32 bytes, its first read of the file: the root, an intermediate chunk and a data chunk to fetch | 1,108 |
| Home node: 32 bytes more, the root and the intermediate chunk now held | 494 |
| Home node: a table read of 32,053 bytes, not held, as Bee serves it by default | 1,018 and 1,432; section 3 had a median of 1,077 |
| Home node: the same with read-ahead off | 407, 462, 567, 1,061 |
| Home node: a table read it holds, read-ahead off | 2 |
| Home node: one chunk it holds | 1 |

- **The gateway's 0.2 s is mostly the journey.** Half its cold reads took as long as `/health`, which reads nothing. The others took 0.05 to 0.12 s more, or far longer (below). It walks the file's tree of chunks on its own side, and whatever that costs it is small beside the trip from here. I did not look inside the gateway.
- **The home node walks the tree from here.** Each chunk it lacks is an exchange with a peer, 0.4 s or more over this line, and the levels of a file's tree come one after another. Counting levels fits every figure in the table. That is my reading of the times: the node does not say which chunks it fetched.
- **A light node is not slow for being light.** It is slow for what it does not hold. What it holds it serves in a millisecond or two, a hundred times faster than the gateway. A full node at home would hold its own neighbourhood's chunks and fetch the rest the same way.
- **Not every cold read through the gateway is quick.** Of 8 cold reads of 4 KB or less, two took 1.2 and 1.3 s and one took 20 s. Bee asks another peer when the first has not answered within a second (`pkg/retrieval` at v2.8.5, read on 2026-12-31), which fits the first two. The 20 s I cannot explain.

**Bee reads ahead.** Bee 2.8.5 answers `GET /bytes` through a buffer of 256 KiB for a file of up to 10 MB and 512 KiB for a larger one (`pkg/api/bzz.go` at v2.8.5, read the same day). The request header `Swarm-Lookahead-Buffer-Size: 0` turns it off.

| Through the home node | ms |
|---|---|
| A table read, not held, by default | 1,018 and 1,432 |
| Afterwards, the chunk 40 places after the read's start | 2: held |
| Afterwards, the chunks 100 and 140 places after | 414 to 607: not held |
| A table read, not held, read-ahead off | 407, 462, 567, 1,061 |
| Afterwards, the chunk after the read's end | 404: not held |
| A table read whose own 9 chunks the node holds, by default, the first time | 1,066, and 1,045 in a first try elsewhere |
| The same again, by default | 4 |
| The same, read-ahead off | 2 |

- **A read of 9 chunks fetches 64 and waits for them.** That doubled the home node's time: 0.5 s with read-ahead off against 1.0 to 1.4 s. Even a read whose chunks the node already held took a second, for the rest of the 256 KiB.
- **Section 3 said every lookup read chunks no reader had asked for. Not quite**: an earlier read's 256 KiB could have covered some. The gateway's figures stand, since held or not changes little there. The node's were all above a second, as cold reads are, and this run gives the same.
- Through the gateway the header's effect cannot be seen from here. A tree path of S6 with read-ahead off took 398 and 1,432 ms through the gateway and 925 and 1,375 ms through the node, two samples each: no clear change from section 3.

**A read of 32 KB does not fit TCP's first flight.** `idle b`, through the gateway, bytes it had served before:

| Read of 32,053 bytes | ms |
|---|---|
| On a connection in use | 202 to 206, and 332 and 448 once each |
| The first after 1 to 5 s idle | 403, 403, 403, and 406 after a read of 32 bytes |
| 32 bytes after 5 s idle | 201 |
| The first request of a new connection | 841 in one run; 5,866 in another, which looks like a lost DNS query and was not checked |

- **So 0.2 s holds on a connection in use.** The first table read on an idle connection takes two round trips, 0.4 s. A command that starts, looks one thing up and exits opens a connection first: 0.84 s here. Section 3's medians came from connections in use.

**For the design:**

- Every range read sends `Swarm-Lookahead-Buffer-Size: 0`. A lookup is a few short reads far apart, and reading ahead helps none of them.
- A lookup keeps one connection open and sends what it can together. Section 3 already showed that for the tree path.
- The times are this machine's: a home line 0.2 s from the gateway. A reader near the network would see less by both routes.

## What S4 settles

The pass is Peter's to give: the runbook leaves the bound on a cold lookup to him. He gave it on 2026-12-31, before section 8 was measured: "Cost and lookup cost looks reasonable."

| For | What S4 gives |
|---|---|
| The question | Yes. A cold lookup for any Mathlib declaration, by address or by name, is one fetch of 32 to 38 KB: 0.2 s through a gateway on a connection in use and 0.4 s on an idle one; 1.1 s through a home light node, or 0.5 s with Bee's read-ahead turned off (section 8). The two tables are 6,918 chunks beside a publication of 92,172. |
| D8, the index schema | The layout of section 6. The main change from DESIGN §5: claims move from recordstore records to a table. |
| DESIGN §5 | Addresses are not spread over all values, so the estimate needs `span` and `reach` from the writer. |
| D17, the read path as a protocol | A lookup is one range request and a scan of fixed rows. The catalogue read is the part that needs recordstore's trie, and it shrinks to a few records. |
| S5 | Cold, a cached claim is: the feed 3 to 6 s unless a root is kept, the head 1 s, the `claims` table 0.2 s, the claim 1 s, `vlean verify` 0.03 s. |

**For recordstore and swarmfs**, found on the way:

- recordstore sends every one-chunk blob at redundancy level 1, three stamps each. For an index of many small records a level-0 option would cut the postage to a third.
- A `get` walks the trie one fetch at a time: 8 or 9 round trips for a key among a hundred.
- `swarmfs.stamps.overflow_risk` raises `OverflowError` for very large counts, such as 10.8 million chunks at depth 24. `catalogue.py` sums in logarithms instead.
- swarmfs has no way to send `Swarm-Lookahead-Buffer-Size` with `bytes_get` or a range read. Without it Bee fetches 256 KiB for any range and waits for it (section 8).
- S3's chunk-checked read took 0.22 s a chunk. That is one round trip a chunk from this machine, the chunks fetched in turn.

Not done: the catalogue at 1,000 claims on Swarm (counted offline only), the first draft's form at full size, and anything with VLean's real tables on the network. The last waits for D4.
