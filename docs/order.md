# Reading the order review

[Try a ten-reading curve](../README.md#which-readings-can-coexist) · [Algorithm](../order_review.py) · [Independent tests](../test_order.py)

A path preserves both input order and strictly increasing strain. Distinct source lines count as distinct choices, even for identical coordinates. Stress is validated but never used to rank observations.

For an exaggerated example, strain values 3, 4, 5, 0, 1, 2 contain one adjacent decrease. A strictly increasing path can use at most three readings. The first three and the last three are equally long. This is why the count of adjacent issues and the minimum number outside an increasing path answer different questions.

## Membership

Map equal decimal strains to equal integer ranks. Never subtract two measured decimal strings to decide order. A finite decimal context could round two close values together.

For each index i use two Fenwick tree passes to compute the maximum lengths ending at i and starting at i. Each tree query excludes equal ranks. Along with length, store the number of ways to attain it and one neighbor that attains it. On a tie add the counts. With n readings the passes take O(n log n) tree operations and O(n) storage. Counts are capped as described below.

- The longest path through i has length `left[i] + right[i] − 1`. Concatenating the two witnesses realizes this bound.
- When that length equals the global maximum L, the reading can occur at position `left[i]`. Otherwise its membership is `never`.
- If the position has one eligible reading it occurs `always`. Removing it leaves a path of length L − 1 and no longer solution. Other eligible readings occur `sometimes`. Excluding one of those leaves the maximum unchanged.
- For an eligible reading, the number of longest paths through it is the product of the two counts. Each compatible prefix and suffix has a unique concatenation. A path contains exactly one reading at each position.

The report uses one-based specimen sample numbers and physical CSV record start lines. Quoted fields can span lines and other specimens can intervene. The row named by `--focus-line` must be the start of a selected record. Its witness may be shorter than L when the chosen line belongs to no global optimum.

## Output

`strain-review/1` includes order status, adjacent issue counts, binary64 warnings, a summary and at most `--limit` examples of each membership type. Use `--limit 0` to minimize output. A focus keeps its own witness regardless of this limit. Counts and line numbers can still identify an experiment.

The summary includes `samples`, `retained`, `outside`, `paths`, `always`, `sometimes` and `never`. The following checks are useful.

```text
samples = retained + outside
samples = always + sometimes + never
never ≤ outside
```

Counts of paths use decimal strings. A count of 2⁴⁰⁹⁶ or more appears as null. Classification and maximum lengths remain exact because they use the sizes of the eligible positions, independently of the path counts.

## Passing measurements onward

`strain-order/1` contains exactly `format`, `summary` and `rows`. Each row is an array with its integer start line, decimal engineering strain string and decimal stress string in MPa. No unit conversion takes place. The case includes every selected measurement in acquisition order, even when a reading belongs to no longest path. Treat the JSON as raw data.

The viewer recomputes the order summary. Agreement verifies those counts only. It cannot authenticate a dataset or detect a changed stress value that leaves order unchanged. Keep the original default audit with its file digest if source provenance matters.

Both review modes select at most 50,000 samples from one specimen. The interactive case has additional limits shared with [YieldTrace](https://github.com/DamienHarry/yieldtrace). It requires a path count below 2⁴⁰⁹⁶, no more than 600,000 compatible links between adjacent eligible positions, at most 48 coefficient digits after leading zeros and a decimal power between −36 and 36 after allowing for the fractional part. Keep the file within 8 MiB. Exceeding a case-specific limit still allows a membership review.

## Reproduce the tests

```sh
python -m unittest -v
```

The subset test enumerates every increasing subset of short sequences, then independently checks membership, required and excluded lengths, counts and witnesses for every input position. Set `STRAIN_CASES=18000` in the environment to expand the deterministic set. [Measured checks](../README.md#check-how-far-the-reversals-reach) require a separately downloaded teaching file.
