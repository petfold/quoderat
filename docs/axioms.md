# Axiom addresses

The addresses VLean gives to Lean's standard axioms, derived with `vlean hash` in spike S1 on 2026-12-31. Anyone can derive them again with the commands below, and anyone who relies on one should.

An axiom's address commits to its name and its type. quoderat never takes one from the index: a lying index could offer the address of another axiom under a familiar name ([DESIGN §2](DESIGN.md)). When a user gives a statement, `vlean comparator` derives these addresses from the user's own project by name. This table is for the other case, an address given with no statement, where the user has to say which axioms they allow.

## Lean 4.36.0, Mathlib `v4.36.0`

Run with `vlean` built from `47a8e7a` (hash version 6, keys `06617653…f476`), Lean 4.36.0, and VLean's example project, which pins Mathlib at `v4.36.0` (`fc4f59e577feb1a4956671bc04ac18aaaf8cd842`):

```
cd vlean/examples/riemann-hypothesis
lake exe cache get
vlean hash NAME --module Challenge --project . --json
```

| Name | Address | Info digest |
|---|---|---|
| `propext` | `76f1e97f01a1cc483784e2a96c6400c27505e1087211bd60446b46330b1e9bc4` | `271be46a3b5208b96581f9f6688c33361a3345cf13f2b8920682b4fb4d7e60f6` |
| `Classical.choice` | `060a036f61da9c9d1e07c555315561cf5d99b2a846b8d9f2670066a346c33bbc` | `617a066f1f5df354346bdc493d2ade2d1241d58d08e265d74482eeb1524addd3` |
| `Quot.sound` | `194c418f2ddc888028cf4061091a7188025ab09736d184bb490a0b512f7427c8` | `04a8e0575b3a96f376ccf8e92f4e04e01d1da2af6c164bbf17175b0a4b093b14` |

These are the three addresses that VLean's own README for the Mathlib example allows.

**Never allow this one:**

| Name | Address | Info digest |
|---|---|---|
| `sorryAx` | `3efe3ed51b7b0704095b5aa803138e8e3e7433e066d6df8748f6d9fd69f2286e` | `775f2b3f0dfae318029826071170a693060d73356d035e8344efe337119c36af` |

It is what a proof by `sorry` rests on. A challenge file states its theorem with `sorry`, so `vlean hash` on a challenge lists this address among the theorem's axioms. That list describes the placeholder, not any claim ([S1 results](../spikes/s1/RESULTS.md), step 7).

## Other versions

An address belongs to a build, so derive these again in a project that pins the version in question.

S1 did that for **Lean 4.37.1 with Mathlib `v4.37.1`** (`58f6e1abecd1`), in a copy of the same project: all four addresses and info digests above came out the same. That is an observation about two versions, not a promise about a third. The statement hashed beside them, `riemannHypothesis`, did change its address ([S1 results](../spikes/s1/RESULTS.md), step 8).
