# A statement of your own: the fundamental theorem of algebra

This small Lean project states one theorem and proves nothing. It is the input to

```sh
quoderat check Complex.exists_root --module Challenge --project . --standard-axioms
```

which has `vlean` compute the address of the statement in `Challenge.lean`, finds a claim for that address, and has `vlean comparator` and `vlean verify` decide. The report's `statement` line then names this file, and the address on its first line is one you computed, not one an index handed you.

## What was run

On 2026-12-31, on one laptop, with VLean at `47a8e7a` and an index on local disk: `vlean hash` gave the statement the address `00b18f3e4d5565104de3240b16366305609bc9a546b40d9746e59ac056b256aa`, which is the address of `Complex.exists_root` in VLean's published Mathlib proof, and the check ended in `accepted` after 16.6 s, having fetched 604,611 bytes ([results](../../docs/results/phase1-2026-12-31.md) §5). That run used a Mathlib that was already built.

Not yet run: this project from a clean checkout, where `lake update` writes the manifest. The run above had a manifest that pins Mathlib at the tag `v4.36.0` and its eight dependencies at the revisions Mathlib's own manifest names there, which is what `lake update` resolves from this `lakefile.toml`. A clean checkout needs Lean's toolchain and Mathlib's build cache first, about 10 GiB:

```sh
lake update          # resolves Mathlib at v4.36.0 and fetches its build cache
lake build           # a few seconds once the cache is there; the warning about `sorry` is expected
```

The index that holds the claim is not public yet (see the main [README](../../README.md)).

## Why the file looks the way it does

A VLean address covers a declaration's name, its statement, and everything the statement mentions. So the theorem has Mathlib's name for it, `Complex.exists_root`, and Mathlib's statement, word for word. The imports are Mathlib's too: addressing is by the elaborated term, and a statement elaborated with other modules in scope can come out as another term that means the same and has another address.

An address also belongs to a build. This project pins Lean 4.36.0 and Mathlib `v4.36.0`, the revisions VLean's published proof names. Under another Lean or another Mathlib the same file has another address, and `quoderat check` then reports a miss, which is not a verdict on the theorem.

Building a Lean project runs its code. Read a challenge before you build it, this one included.

## Licence of this example

The statement and the import list in `Challenge.lean` are from Mathlib, which is under the Apache License 2.0. The rest of this directory is under this repository's licence.
