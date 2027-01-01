# Threats

What can go wrong, what stops it, and what is left over. The design's one defence is in DESIGN §2: nothing quoderat fetches is trusted, and the `vlean` verifier decides. Most entries below are ways that defence could be weakened by accident.

T1 to T3 are the ones Phase 1's gate tests directly. Add new entries at the end. Do not renumber.

---

## T1 — The index points a name at the wrong declaration
**How.** A malicious or mistaken index maps `riemannHypothesis` to the address of some other, easy theorem that has a valid claim. The easy way to do it needs no forgery at all: publish a library in which a theorem *named* `riemannHypothesis` states something trivial. Its name is genuine and its claim verifies. Only its address differs from the real one.
**Effect if undefended.** The user sees "accepted" for a theorem they did not ask about.
**Defence.** The address has a provenance (DESIGN §6). With a statement, `vlean comparator` derives the address from the user's own project and the claim must open that address. With provenance `index`, the report's `statement` line says that nothing ties the address to a statement.
**What does not help.** Claims of format version 2 (vlean#93) carry the exact name, checked against the address. That stops a mislabelled leaf. It does not stop a same-named theorem with another statement.
**Observed (S5, 2026-12-31).** With an index that gave another declaration for the name, and a statement given, `vlean comparator` rejected the claim. With the name alone, the verifier accepted the other declaration's claim, as it must. The report's first line then read `accepted`, that declaration's address, and the name the user had typed. The first line no longer carries a name that comes from the index alone (DESIGN §6).
**Observed (Phase 1, 2026-12-31).** With the package, the real verifier and three poisoned copies of the first set. The name `Complex.exists_root` listed at the address of `irrational_sqrt_two`, and the statement given: `accepted`, for the address computed from the statement, and the index's word for the name was never used. The row for that address made to lead to the other declaration's claim: `no result`, the claim does not open this address, and the comparator was not run. The claim removed: a miss that names where the name is published. The name alone: `accepted` for the other declaration's address, with no name on the first line and the statement line saying the index gave the address.
**Residual.** A user who looks things up by name and ignores the `statement` line can be misled. The README demo must show the `computed` path, not the name-only path.

## T2 — A conditional claim passed off as a proof
**How.** A claim whose before root is not the empty tree, or that rests on trusted premises, is shown as "accepted".
**Defence.** Two layers. `vlean verify` rejects such a claim unless it is given `--initial`, and quoderat never passes that flag (D14). And `accepted` is printed only for an unconditional acceptance as VLEAN §6 defines it, read from the verifier's JSON.
**Residual.** None, if the tests cover a claim with another before root and a JSON result with a trusted basis. They must.
**Observed (Phase 1, 2026-12-31).** They do. With a stand-in verifier: exit 0 with `conditional` true, with a `trusted` basis, with `assumed_axioms_missing_self`, with the address as a premise, with the address absent and with an axiom outside those allowed each gives `no result` whose first line names the condition, and `accepted` is not printed. With the real verifier: the published claim with its before root replaced is not handed to the verifier, and the verifier, given it directly, rejects it for want of `--initial`.

## T3 — Substituted or damaged files
**How.** A gateway, a cache or a bad index record supplies bytes other than those recorded.
**Defence.** Swarm references are derived from content, and through a gateway swarmfs can check every chunk against its address. On top of that, length and SHA-256 are checked against the index record before use, and the verifier rejects a damaged claim anyway. S3 measured the chunk check at 0.22 s a chunk, so claims are read plain and left to the other two checks. A claim composed from a tree file (DESIGN §8) has the verifier as its one check, and a rejection there is reported as bad index data, not as a rejected declaration.
**Residual.** Denial of service only.
**Observed (S5, 2026-12-31).** With the published claim on Swarm, a stand-in node that answered with one byte changed, one byte more or one byte fewer got `no result` each time: by the SHA-256, the size cap and the length. A record with another SHA-256 than the bytes Swarm returned got `no result` too. A damaged cache file was first used unchecked, which the run caught, and is now hashed like any fetched file.
**Observed (Phase 1, 2026-12-31).** The same controls pass against the package, over HTTP from a stand-in node and with the real verifier. A node that served another table of the right length was caught by the SHA-256. That run found a fault: the reader then asked the feed for a newer index and reported the feed's error, as if the claim were missing. A failed read is now reported as one, and the feed is asked only after a clean miss. A claim damaged in the middle of its proof, with a record that matches the damage, passes every check of ours and is rejected by the verifier; the probe is accepted, so the report is `rejected`.

## T4 — Verifier mismatch
**How.** A claim was produced under one set of embedded keys and is checked with a binary built from another commit. It is rejected, and the user concludes the theorem failed. This will be common: each Lean version that changes a pinned declaration has its own keys, and Lean 4.37 already does (VLEAN §10).
**Defence.** Every record names its keys (D6). The resolver compares them with the local binary before verifying and says `no result: verifier keys do not match` instead of `rejected`. A probe claim recorded with each set of keys tells a binary that has them from one that has not.
**Residual.** The binary does not say which keys it has: `vlean --version` prints `vlean 0.0.0`. Until upstream prints the pins, the name of a build rests on the commit the user states and on the probe.
**Observed (S1, 2026-12-31).** A binary built from before the last change of keys rejected the published claim with the same exit code and the same output as a damaged claim; only the reason on stderr differed. So the probe is also what sorts a rejection from a mismatch of keys (D6).
**Observed (Phase 1, 2026-12-31).** The probe is built. With a stand-in verifier that rejects everything, the probe included, the report is `no result: verifier keys do not match`. With the real verifier and a claim damaged in its proof, the probe is accepted and the report is `rejected`. Where the binary's keys are known from its checkout and differ from the record's, the verifier is not run at all. Not observed: the real verifier of other keys against the package, since only one build is on this machine.

## T5 — A soundness bug in VLean
**How.** The circuits, the proof system or the encoders accept something they should not. VLean is early research code and says to expect bugs. Its soundness argument excludes wire parsing and the correspondence between its Rust and Lean encoders, and covers one proof tree from the empty root under the three standard axioms. Its authors track open gaps in public (VLEAN §8).
**Effect.** A claim for a false statement verifies. quoderat would store and serve it like any other.
**Defence.** None inside quoderat, by design. The report names the verifier and its keys so a later advisory can be matched to past results. Records are keyed by keys, so claims made under a withdrawn set can be found and re-checked.
**Keep in proportion.** When the Riemann hypothesis proof was certified in November 2026, it had passed Lean's kernel and several independently written ones, two of them with a proof of their own soundness. That habit has a reason: in July 2026 a proof of `False` passed Lean's kernel and, through an unrelated bug, a week-old build of the main independent kernel as well (lean4#14576). A VLean claim is one young checker with cryptographic assumptions, among them a hash, Poseidon2, that is younger and less studied than the standard ones. It is a cheap first answer, not a replacement for several kernels.
**An acceptance is only as good as its checker's version.** The record that a verifier with certain keys accepted a claim stays true after a defect is found in that verifier. What it is worth changes. So the catalogue's record for a set of keys can carry advisories, and the resolver prints one beside any acceptance made under those keys.
**Later.** An independent cross-check by kernel replay for chosen theorems, and in the general design a standing bond that anyone exhibiting an accepted claim of falsehood can collect (PROPOSAL.md).

## T6 — The statement does not mean what the reader thinks
**How.** A definition the statement mentions is subtly not the intended one. The address is right, the claim is valid, and the conclusion drawn from it is wrong.
**Defence.** None possible here. The report never says "true" or "proved". The README says what an address commits to and what it does not.
**Residual.** The whole of it. This is the limit every proof checker has, and the first of the four questions the Lean community asks of any formal proof (CONTEXT.md).

## T7 — The bytes are gone
**How.** A postage batch expires, or nodes drop the chunks.
**Effect.** Claims and publications cannot be fetched. Nothing false is asserted.
**Defence.** Records carry SHA-256 and other sources, so a file obtained elsewhere can be recognised. Level-0 storage lets anyone holding a file re-upload it to the same reference. The owner tops up batches (D10).
**Residual.** Availability is best effort, and the README says so.

## T8 — Hostile input to the verifier
**How.** A crafted file exploits a parsing bug in `vlean`, which by its authors' statement is outside their soundness bound. Their own review of vlean#93 found that a claim could make the reader do quadratic work before the proof is checked, and that a publication's label could make `open` search without bound. Both were fixed in that pull request, which shows the kind of bug to expect.
**Defence.** Size caps from the index record, a timeout, and no elevated privileges. Never run `vlean` on fetched files as root. Leap runs its verifier as a separate process that gives up files and network, with seccomp and Landlock, before it reads a claim. A long-running service should do the same, and the command-line tool should consider it.
**Residual.** A memory-safety bug in a Rust dependency is unlikely but not impossible.
**Observed (Phase 1, 2026-12-31).** The timeout stopped `vlean` and not what `vlean` had started. A check that reached the build timeout reported `no result`, and the Lake build went on for half an hour on every core until it was stopped by hand ([results](results/phase1-2026-12-31.md) §10). Each run now has a session of its own, and a timeout or an interrupt ends everything in it.

## T9 — VLean's formats change
**How.** A new wire or hash version, new key pins, changed commands. Their README promises breaking changes, and three are in sight: claims of format version 2, which make today's claims unreadable to new binaries (vlean#93); new keys for Lean 4.37 and new rules for 4.38; and a proposal to take names out of addresses, which would change every address (vlean#97).
**Effect.** Stored claims stop verifying under new binaries. Addresses change with the hash version.
**Defence.** Records carry `wire.version`, `hash_version` and the keys, and index keys carry the hash version. Publications are the durable objects: a claim can be opened again from its publication without proving anything. `vlean.py` is the only module that knows the command line, and `wire.py` the only one that knows the format.
**Residual.** A re-mirror of claims after each breaking change, until VLean stabilises. Do not build ahead of what upstream has merged.

## T10 — The index feed key is stolen
**How.** An attacker publishes a new index version.
**Effect.** The same as T1 and T3: wrong hints, wasted fetches.
**Defence.** The index was never trusted. Readers can pin an index root they have used before.
**Residual.** Denial of service until the owner publishes under a new key.
**As built (Phase 1).** The key is read from the environment and from nowhere else, and it is in no message the push prints, including the error when signing fails. A push checks the key's shape before it sends anything. A reader checks the signature of every feed update it uses, through recordstore, and keeps the root it last resolved for a day. So a node or a gateway cannot move the feed either: a stand-in node that served an update pointing elsewhere under the owner's old signature, or with none, was refused.

## T11 — Licence
**How.** VLean's files are mirrored publicly, or its code copied here, without permission.
**Defence.** D4 and the hard rule in CLAUDE.md. `.gitignore` excludes VLean's file types. vlean#99 merged on 2026-12-31; the rule stands until Peter closes D4.

## T12 — References that cannot be reproduced
**How.** A file is uploaded at a redundancy level other than 0, or as a manifest instead of a bare blob. Its reference then cannot be recomputed from the bytes, and two honest mirrors of one file disagree.
**Defence.** D7. The upload path names the level explicitly, uses `put_blob`, and checks the returned reference against `swarmfs.content_address`.
**Observed (Phase 1, 2026-12-31).** Against a stand-in node that records what it is sent: every file of an index went up as a bare blob with level 0 named, and the head's blobs as recordstore sends them, level 1 for a blob of one chunk, whose reference is the chunk's own all the same. A node made to name another reference for one file stopped the push at that file, and the feed was not moved. Not yet observed against Bee with the package; S3 observed it with the same swarmfs call.

## T13 — Oversized or endless downloads
**How.** An index record names a huge object, or a gateway streams without end.
**Defence.** Read the header by range first. Cap every fetch at the recorded length. Refuse records above a configured ceiling without an explicit flag.
**As built (Phase 1).** Every fetch stops one byte past the recorded length, and a record above the ceiling is refused before any request: 16 MiB for claims and tables, 2 GiB for a publication, both raised only by `--max-bytes`. Claims and tables are small and are read whole, so the header is not read by range first.

## T14 — What a reader reveals
**How.** Fetching a claim tells the serving node which theorem the reader is checking.
**Effect.** Minor for mathematics. It could matter for someone checking a claim about unreleased work.
**Defence.** None in v0. A reader who cares pulls the whole publication and opens locally.

## T15 — A miss that looks like "not proved"
**How.** The user's build gives their statement another address than the publisher's build gave it: another Lean version, another toolchain, another Mathlib commit. The index has nothing under that address.
**Effect.** The user concludes that no proof exists, or that the published one is of something else. Upstream has met this already: one declaration under the Riemann hypothesis statement has another address in the published Mathlib proof than at the Mathlib tag (VLEAN §2).
**Defence.** Every publication record carries its `origin`. On a miss, the resolver looks the name up and prints both origins side by side (DESIGN §6). It never prints a miss as a verdict.
**Residual.** The `origin` is the publisher's word. Naming the definition that differs waits for the statement store of DESIGN §9.
**Observed (S1, 2026-12-31).** The example's own `Challenge.lean`, built under Lean 4.37.1 and Mathlib `v4.37.1`, has the address `301a57de…2416d6` and not the published `3ce705e0…fb3891d`. `vlean hash` gives no warning, and `vlean comparator` with the published claim answers `rejected`. So the stock tools show this miss as a rejection, and the resolver must look up the address before it runs the comparator.
**Observed (S2, 2026-12-31).** The two builds also meet under one root. The Riemann hypothesis publication was built at another Mathlib revision than its Mathlib base, and 1,114 display names are in both layers with another address in each. `vlean open` by such a name returns the top layer's leaf and does not mention the other. A lookup by name must show every address the name has.
**Observed (Phase 1, 2026-12-31).** The other way round as well: a statement of the fundamental theorem of algebra, written in a project of our own at Mathlib `v4.36.0`, has the published address, and its claim is accepted (VLEAN §7). And a second way to mistake a miss was found and closed: a table that could not be fetched was reported like an address that is not there. The report now says that part of the index could not be read. A miss also names the publications that were not looked in because they are not in the reader's cache.

## T16 — The statement's project is code
**How.** `quoderat check --module … --project DIR` has `vlean` build the project with Lake. A Lean build runs the project's build script and its metaprograms with the user's privileges, and VLean says it uses no sandbox for this.
**Effect.** Checking someone else's challenge project can run their code.
**Defence.** The intended use is the user's own statement in a project that depends on Mathlib and nothing unknown. The documentation says to treat any other project as code. `--export FILE` takes an export made elsewhere and builds nothing.
**Residual.** A user who points the tool at a stranger's project. The claim itself is inert data, and checking it by address runs nothing but the verifier.

## T17 — A publication fetched on the index's word
**How.** `quoderat pull` fetches a publication from an address that an index record names. The index is untrusted, so the address may be anything: a file on the reader's machine, a service inside their network, an archive built to write outside its directory or to fill the disk.
**Defence.** On an index's word only `https` addresses are fetched; a reader who wants another source names it with `--from`. The fetch stops at the recorded length. The file is kept only if its length and SHA-256 are the record's. It is unpacked as a stream to no more than the length the record gives for the plain file. From an archive the one member is found by its file name and read as bytes: nothing is extracted to a path the archive names. The result is kept only if its SHA-256 is the record's and its header is a publication header with the root asked for. The cached copy is hashed again before every use.
**Residual.** The index still chooses which `https` address a reader who runs `pull` will contact, and that server learns the reader's address. The claim that `vlean open` makes from the file goes to the verifier like any other, so a bad publication costs time and disk and cannot produce an acceptance.
**Observed (Phase 1, 2026-12-31).** A source that served one byte changed, one more or one fewer, a page of HTML, a gzip file that unpacks to 50 MB where the record says less, an archive without the named member, and a record filed under another root were each refused, with nothing left on disk. Records naming a `file:`, plain-path, `http:` and `ftp:` address were refused before any request.
**Found by review (2026-12-31), and closed.** Two ways round "https only". An `https` server could send the reader on to an `http:` or `ftp:` address, such as a service on the reader's own machine, and the fetch followed. It now follows only to another `https` address. And `quoderat pull ROOT --from ''` read the index's address under the rules for the reader's own copy, any scheme and local paths included: an empty `--from` is now refused before anything is opened. A file that began as gzip and went on as noise, and an archive with a malformed sparse-file header, ended the command with a traceback: both are now a failed pull.

## T18 — Text that pretends to be the report
**How.** The report quotes text from the index and from the verifier: a declaration's name, a publication's origin, the address of a source, the reason for a rejection. Anyone can run an index, and a claim's content can reach the verifier's message. Such text can carry a line break followed by `accepted` and an address, or terminal control codes that move the cursor up and write over the lines above, or characters that reverse the direction of the text.
**Effect.** A person reading a `no result` sees a line that says `accepted`. The exit code and the JSON output are right, and the person is misled all the same.
**Defence.** Every line the command prints as text goes through one function. It shows each character that is not printable as an escape, and a line break inside quoted text continues the line with an indent, so only quoderat's own words start a line in the first column (PROTOCOL §9). On a terminal the command also breaks long lines itself and indents what follows, because a terminal wraps a long line wherever its width falls. Text from an index record is shown with its white space closed up and cut to a fixed length, and a root or an address is shown only if it is 64 hexadecimal digits. The JSON output encodes the same text as strings. A script should read the JSON, never the text.
**Residual.** The word `accepted` can still appear inside an indented line of quoted text. Characters that look alike are not told apart, and some printable characters show as blanks: a name is a hint, and an address is hexadecimal. Output that does not go to a terminal is written one line a line, so a report saved to a file or sent through a pager is wrapped by whatever shows it later. A value of 64 hexadecimal digits is never cut, so on a terminal narrower than the value its last digits begin a row: digits, which spell none of the report's words.
**Observed (Phase 1, 2026-12-31).** Found by reading the code, not by an attack: until then such text went to the terminal as it came. With an index whose names, origins, sources and verifier record carried a forged line, cursor codes and a direction override, and a stand-in verifier whose message carried the same: no output of `check`, `index show`, `index names` or `pull` had a line in the first column that quoderat did not write, and no character that a terminal acts on. The same tests fail with the function switched off.
**Found by review (2026-12-31), and closed.** The indent held for line breaks and not for wrapping. Quoted text padded with spaces to the width of the terminal put its next words at the start of a row: a stored claim whose header gave, as its before root, a run of spaces and then `accepted` and an address showed a `no result` with a row that read like an acceptance. Roots that are not 64 hexadecimal digits are now refused where the claim is read, and the command wraps its own lines on a terminal. A second review (2027-01-01) found two faults in that wrapping, both closed: on an 80-column terminal it cut every claim's reference in two, and it took its width from standard output's terminal, or from `COLUMNS`, also for text written to the error stream, so that on a narrower terminal quoted text began a row after all.

## T19 — A fault that reads as a verdict
**How.** The command ends with status 1 when the verifier rejects a claim. Python ends with status 1 too when an exception escapes. So anything that makes the command fail in a way nobody foresaw looks, to a script, like a rejection: an index record with a number where a list belongs, a claim with a line nested a hundred thousand deep, a verifier that prints bytes that are not text, a gateway that answers with something that is not HTTP, a cache directory that cannot be written. An index is anybody's, so its owner can cause this at will. A second way to the same end: `vlean comparator` answers `rejected` for a statement, a project or a list of axioms it cannot use, as well as for a bad claim.
**Effect.** A script that reads the exit status, or a person who sees `rejected`, takes a fault or a problem with their own setup for the verifier's rejection of a claim. No fault can produce an acceptance: that needs the verifier's own JSON, read strictly.
**Defence.** Each kind of input is brought to its documented shape where it enters: index records (PROTOCOL §3), the lines of a claim and of a publication, the verifier's JSON, the answer of a node, the reader's own project files. What is left is caught at the top: a failure nobody foresaw is reported as `no result`, says that it is a fault and no verdict, and ends with status 2. A rejection on the statement path needs `vlean verify`'s rejection of the claim file as well as the comparator's (PROTOCOL §8).
**Residual.** A command that a signal stops ends with 128 plus the signal's number, and one that is killed outright with whatever the system gives it: neither is one of the three. A script should read `result` in the JSON form. The verifier runs in a session of its own, so that a timeout can end a build it started; the command therefore ends that session itself when it is told to end, on an interrupt, a hang-up, `TERM` and `QUIT`. Killed outright, it leaves the verifier running.
**Observed (review, 2026-12-31).** An independent review of the code found more than twenty places where input of an unforeseen shape ended `check`, `pull` or `index show` with a traceback and status 1, and reproduced the comparator's answer with the real binary: `rejected` for an export that lacks a permitted axiom, where the claim was never read. Each is now a test. Its fuzzing run, which puts 20 odd values in every field of the publication record and the keys record and runs eight commands on each, was run again after the changes: see [the results](results/phase1-2026-12-31.md) §10.

**Found by a second review (2027-01-01), and closed.** A report that could not be written, to a full disk or a closed pipe, ended with status 120: the interpreter's own, from its last flush, and none of the three. It is `no result` and status 2 now, and notes that cannot be written change nothing.

## T20 — A mirror that is wrong before it is pushed

**How.** The writer's own mistakes, which need no attacker. A claim checked by one build of the verifier and filed under a record that names another's keys. Two runs on one directory, the second writing over the head the first wrote. A file that changes on disk between the count and the upload. A node that stores the feed's update and answers with an error.

**Effect.** A reader whose verifier has the recorded keys rejects the misfiled claim, finds that the probe passes, and reports `rejected` for a claim that is good (D6). Rows vanish from an index with nothing said. Postage is spent on bytes that are in no plan. The operator is told that the feed did not move when readers already follow the new head.

**Defence.** A claim is filed only by a verifier whose keys are the record's, and a record with claims keeps its keys. The head is read again under a lock before it is written, and a run that finds it moved writes nothing and says so. Each file is compared with the plan before it is sent. After the feed's update is sent, an error is reported as not knowing, with what the feed answers now. The writer refuses an address, a commit or an origin that its own reader would drop. The feed's key and the batch's id are taken out of every message.

**Residual.** The writer's check is its care for readers and nothing a reader relies on: a reader runs the verifier again. The head's blobs go up as deferred uploads and the feed's update does not, so whether the update can reach the network before the head does is not known until a push to a real node. On a file system without locks, only the second reading of the head stands between two writers.

**Found by review (2027-01-01).** Each of these was reproduced against stand-ins on the loopback by a second review, and is now a test ([results](results/phase1-2026-12-31.md) §10).
