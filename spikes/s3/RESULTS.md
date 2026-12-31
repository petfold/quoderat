# S3 — Swarm round trip: results

Run on 2026-12-31, between 13:45 and 13:56 UTC. Everything here was **run** unless a line says it was read.

**What went onto Swarm was stand-in data, not VLean's files.** The node used is on mainnet, and nothing of VLean's goes on a public network before D4 closes. So each upload was seeded random bytes of the same length and shape as the file it stands for. What Swarm does with a blob does not depend on what is in it. The real files were addressed offline only (step 2).

## Setting

| | |
|---|---|
| Machine | Intel Core i7-6700HQ, 4 cores and 8 threads, 14 GiB RAM, on a home connection |
| OS | Ubuntu 26.04.1 LTS, Linux 7.0.0-56 |
| Bee, the uploading node | 2.8.5 (`2.8.5-e7eff185`, API 9.3.0), a **light node on mainnet**, 143 peers. Peter allowed its use for this on 2026-12-31 |
| The second node | the public gateway `api.gateway.ethswarm.org`, someone else's node, read-only |
| Postage | one existing batch of depth 20, immutable. Nothing was bought, topped up or diluted |
| swarmfs | 0.16.0 at `8056ad2`, in `.venv` |
| vlean, recordstore | not used |

The runbook asked for a local Bee and a second local node. A development cluster would have needed the port the running node holds, so the running node and a public gateway took their places.

**What the run used:** 1,618 stamps of the batch's 1,048,576 slots, 0.15%. No xBZZ. The stand-ins stay on the network until the batch expires, in 30 days unless it is topped up.

## 1. A claim goes and comes back

`.venv/bin/python spikes/s3/roundtrip.py run`. Each blob is addressed offline with `swarmfs.content_address`, uploaded with `fs.put_blob` at `redundancy=0`, waited for through the second node, read back whole twice through the second node, and compared by SHA-256. "Stamps issued" is the batch's count from `/stamps/{id}/buckets`, after less before.

| Stand-in for | Bytes | Chunks | Reference as predicted | Stamps issued | `put_blob`, s | Second node reads its first byte after, s | First whole read, s | Second, s | Same bytes |
|---|---|---|---|---|---|---|---|---|---|
| the published claim | 446,898 | 111 | yes | 111 | 0.2 | 1.3 | 1.2 | 0.4 | yes |
| Mathlib's proof line | 573,546 | 144 | yes | 144 | 0.2 | 1.1 | 0.6 | 0.2 | yes |
| padded claim 0 | 577,642 | 145 | yes | **4** | 0.1 | 0.8 | 0.4 | 0.2 | yes |
| padded claims 1 to 9, each | 577,642 | 145 | yes | **3** | 0.1 | 0.8–1.2 | 0.4–0.9 | 0.2–1.7 | yes |
| a slice of 4 MiB | 4,194,304 | 1,033 | yes | 1,033 | 0.9 | 8.7 | 3.3 | 1.3 | yes |

- **Identical bytes**, 13 of 13.
- **The reference is predictable offline**, 13 of 13: `content_address` on the bytes gives what Bee returns for `put_blob` at level 0. The stand-in claim is `d4bbc38ccce8e86ba387f3663f3dbec670e5ee25e9555ff712f9750a90dcf69d`.
- `put_blob` returns when the node has the chunks. The network had them a second later for a claim and within 13 s for 1,033 chunks. That is 80 chunks a second or better, from a light node at home.

## 2. A publication

Not uploaded. The compressed Mathlib publication is 35,017 chunks and the unpacked one 92,172: 3.3% and 8.8% of the slots of a batch that is not ours to fill. The 4 MiB slice stands for them above. At its rate the compressed publication would take about seven minutes to upload and the unpacked one about twenty. Those are extrapolations.

What was run on the real files is the offline half: `swarmfs.content_address` on the bytes, nothing sent.

| File | Bytes | Reference it would have at level 0 | Time | Peak memory |
|---|---|---|---|---|
| `riemannHypothesis.vclaim` | 446,898 | `5d8022cb0c46889e1ae13c94d56bbfa42eda29782379c252a8005f7533545371` | 0.1 s | 38 MiB |
| `riemannHypothesis.vlean.tar.gz` | 7,298,774 | `75313632c5fa9a6d087b946555da98bcc5397e18482f374183b1a57381e03b2c` | 1.6 s | 51 MiB |
| `Mathlib.vlean.gz` | 142,295,658 | `13f2c6f348dcfe5f67366ce6a41d28f998a9515ff47f2715e126a27742916e67` | 31 s | 319 MiB |
| `Mathlib.vlean` | 374,578,817 | `0b03060a857bc10671d22e1daae9ff9ce8557c82969a60c28ab3f8a76e29ccf4` | 82 s | 781 MiB |

- Anyone holding one of these files can compute its reference without a node and compare it with a record. That is the point of D7.
- `content_address` and `put_blob` take the whole file as bytes: twice the file in memory at the peak, 4.5 MB a second. That is fine for these sizes on a laptop. **For swarmfs:** a streaming form of both, taking a file object, would lift the limit.

## 3. Range reads

`roundtrip.py read`, then `roundtrip.py cold a`, which uploads a fresh blob of 1 MiB and reads it by range only, so that no reader has its chunks yet. Each read is one request for one range inside one data chunk, one after another.

| Reads | Requests | Median, ms | 90%, ms | Slowest, ms |
|---|---|---|---|---|
| second node, 32 bytes, chunks never read before | 20 | 200 | 393 | 404 |
| second node, the same again | 20 | 199 | 261 | 332 |
| second node, 493 bytes (a leaf line), chunks never read before | 20 | 199 | 306 | 358 |
| second node, the first 233 bytes of the 4 MiB slice (a publication's header) | 1 | 190 after a first 1,020 | | |
| uploading node, 32 bytes, minutes after the upload | 18 | 1,247 | 1,823 | 2,376 |
| uploading node, 32 bytes, straight after the upload | 20 | 7 | 1,485 | 1,820 |
| uploading node, the same again | 20 | 3 | 7 | 9 |

- **The header of a stored file is readable without the file**: 233 bytes in 0.2 s, or 1 s with the connection to open.
- **Through the gateway a range read costs 0.2 s, cold or warm.** The request's round trip is the cost. Fetching a chunk the gateway has never seen adds at most 0.2 s more.
- **Through a light node at home a cold range read costs 1.2 s**, and a few milliseconds once the node holds the chunk. Straight after an upload the node still holds most chunks.
- So a lookup of *n* cold range reads in a row is *n* × 0.2 s through a gateway and *n* × 1.2 s through a home light node. Reads that do not depend on each other should go out together. S4 and S5 measure that. S4 section 8, measured later the same day, takes the two routes apart: this machine is 0.2 s from the gateway, the home node fetches each level of a file's tree from peers 0.4 s away, and half of its 1.2 s is Bee reading ahead.

## 4. Whole reads

| Read | Bytes | Seconds |
|---|---|---|
| claim, second node, `/bytes` | 446,898 | 1.6 |
| claim, second node, every chunk checked by swarmfs | 446,898 | 24.8 |
| claim, uploading node | 446,898 | 2.9 |
| padded claim, second node, `/bytes` | 577,642 | 1.6 |
| padded claim, second node, every chunk checked by swarmfs | 577,642 | 32.5 |
| padded claim, uploading node | 577,642 | 3.3 |

- **Checking every chunk through a gateway costs 0.22 s a chunk**, because swarmfs then asks for the chunks one after another: 25 to 33 s for a claim, against 1.6 s unchecked.
- quoderat does not need that check for a claim. It compares the SHA-256 with the record and then runs `vlean verify`, and either one catches a wrong byte. DESIGN §4 said a gateway read is checked chunk by chunk. For claims it should say: read plain, then check.
- **For swarmfs:** the checking reader would be many times faster if it fetched chunks side by side.

## 5. Other redundancy, and a manifest

`roundtrip.py variants`, on the stand-in claim:

| Upload | Reference | Stamps issued on top |
|---|---|---|
| `put_blob`, `redundancy=0` | `d4bbc38c…f69d`, as predicted offline | |
| `put_blob`, swarmfs's default, level 2 | `a80dbf6d0bae37d425c40d9cbffaa7735bb8a07aad4c3c11f2af186c34d5ff2b` | 38 |
| `fs.upload`, level 0 | `8173a8da15f8baa85bf5779744bfb850c1bddc2fe92ac1103c2451b6b9e208e4` | 2 |

The same bytes have three references. Only the first can be computed without a node. At level 2 the claim costs 38 stamps more, a third again. Fewer than its 110 data chunks, so it shares those with the level-0 copy.

## 6. Shared chunks

From the table of step 1: the proof stored alone took 144 stamps. The first padded claim took 4 more and each of the next nine took 3, where a claim is 145 chunks. **Shared chunks are charged once.** The ten claims and the proof together took 175 stamps, as `swarmfs.split` predicts, not 1,594.

The runbook expected two chunks for a second claim. It is three, for the reason S2 found: this proof is longer than 127 chunks.

## 7. Postage

`roundtrip.py price`, planning calls only, at the node's price of 163,415 PLUR per chunk per block (block 50,072,585). S0 had 163,677 that morning.

| Stored | Chunks | Batch depth | xBZZ a month | xBZZ a year |
|---|---|---|---|---|
| (a) the first set: the published claim and 108 padded claims of Mathlib's publication | 577 | 17 | 1.11 | 13.5 |
| Both publications as published | 36,814 | 19 | 4.44 | 54.0 |
| The same with the two tables (guessed rows, until S4) | 64,112 | 20 | 8.88 | 108.1 |
| The same with the tree file and Mathlib's publication unpacked: every declaration served | 168,545 | 20 | 8.88 | 108.1 |
| (b) every opening of Mathlib's publication, alone | 345,089 | 21 | 17.77 | 216.2 |

The sizes are S2's and S6's measurements. A batch is bought whole, so the price belongs to the depth and not to the chunks.

## What S3 settles

**Pass.** Identical bytes. The offline reference matches at level 0. The header is readable without fetching the file.

| For | What S3 gives |
|---|---|
| D7, redundancy level | Confirmed on mainnet: level 0 with `put_blob` gives a reference computable offline, and level 2 or a manifest gives another. Peter closed it that evening: level 0. |
| D9, form (a) | Shared chunks are charged once. A further padded claim of Mathlib's publication costs 3 stamps. |
| D10, the public mirror | The price table above. The first set fits the smallest batch. Everything for every declaration is one batch of depth 20. |
| DESIGN §4, fetching | Read a claim plain through a gateway and check SHA-256, then `vlean verify`. Chunk-by-chunk checking costs twenty times the read. |
| S4, S5 | A range read is 0.2 s through a gateway and 1.2 s cold through a home light node, so the number of reads in a row is what a lookup costs. |

Not done: uploading a file of a publication's size, a read from a second node of our own, and anything with VLean's real bytes on the network. The last waits for D4.
