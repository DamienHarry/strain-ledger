# Strain Ledger · 应变查验台

[中文说明](README.zh-CN.md) · [Ten-reading example](examples/branches.csv) · [See the three paths in YieldTrace](https://damienharry.github.io/DamienHarry/demos/yieldtrace/#branches) · [Measured example](#reproduce-a-measured-example-without-bundling-the-data)

**Eleven decreases. Sixteen readings outside the longest increasing sequence.** Those numbers describe the same 614-reading tensile record. Looking only at adjacent pairs misses how far a reversal reaches.

Strain Ledger checks each specimen in acquisition order. It identifies repeated and decreasing strains, finds every reading that can belong to a longest strictly increasing subsequence, and reports original CSV line numbers. It never reorders the file, chooses a correction or estimates proof stress.

## Try it

Python 3.9+, standard library only. No network use and no changes to the input file.

```sh
python strain_ledger.py examples/synthetic.csv --group-column specimen
python -m unittest -v
```

The sample reports a decrease on specimen A across CSV lines 4 and 6 and an equal-strain pair on lines 6 and 7. Specimen B passes the order check. Exit 0 means every selected curve has at least two samples and strictly increasing strain. Exit 1 still prints the audit; at least one curve is too short or non-increasing. Exit 2 means the input could not be audited.

Input is UTF-8 CSV (BOM accepted). The default columns are `strain,stress_mpa`; override their names when needed. Specimen grouping uses exact text and keeps file order. Stress is checked for finite decimal values, not for a specific unit or monotonicity. Output includes SHA-256 of the exact file bytes. Limits: 32 MiB, 500,000 records, 2,000 selected specimens, and at most 100 reported example pairs per specimen; counts include all detected pairs.

**An order check is not a finding about material quality.** Instrument jitter, unloading, data-preparation errors and other effects can look similar in this report. A pass does not establish a valid elastic fit or justify a proof-stress estimate.

## Which readings can coexist?

```sh
python strain_ledger.py examples/branches.csv --format review --focus-line 8
```

There are 10 readings and 3 longest paths, each retaining 8. Six readings appear in every path. Lines 6–9 vary. **Line 8 belongs to two paths.** The command returns 1 because the original file still has two decreases.

| Middle lines | What they tell you |
| --- | --- |
| 6 → 8 | Line 6 rules out line 9 because both have the same strain. |
| 7 → 8 | Lines 7 and 8 can coexist. |
| 7 → 9 | This is the only longest path without line 8. |

Every path uses lines 2–5 and 10–11. The review gives the maximum possible length if a chosen line is required or excluded, and a list of source lines attaining the required length. Use `--limit 0` to omit examples while keeping the focus. A line outside every longest path can still be a valid measurement. Investigate physical loading, the instrument and the original log.

**To explore sensitivity**, export all readings to a new file and open it in [YieldTrace](https://damienharry.github.io/DamienHarry/demos/yieldtrace/#branches). With the example settings, the two paths through line 8 yield 335.14 and 336.84 MPa. The other yields 315.94 MPa. All three share the same fit. No sorting or interpolation happens in Strain Ledger.

```sh
python strain_ledger.py examples/branches.csv --format order-case > strain-order.json
node ../yieldtrace/order.cjs strain-order.json --keep 8 --counts
```

The second command is optional. It uses a sibling YieldTrace checkout and Node.js 22+. On Windows, use Command Prompt or PowerShell 7.4+ for UTF-8 redirection.

| Mode | Output and exit status |
| --- | --- |
| Default audit | Checks all selected specimens. It includes the file digest, specimen IDs and sample values for flagged pairs. Exit 1 if any order check fails. |
| `--format review` | One specimen, counts and line references. Reading values and specimen names are omitted. Exit 1 on a failed order check. |
| `--format order-case` | One specimen, **all raw readings** and an order summary. Exit 0 means export succeeded even if order is flagged. Keep the file private. |
| `--format yieldtrace` | One strictly increasing specimen for the binary64 Python fit. Invalid handoffs exit 2 with no CSV output. |

For grouped input, pair each single-specimen mode with `--group-column` and exactly one `--only`. The review and order case support up to 50,000 selected rows. [Method, format and limits](docs/order.md).

## Pass a checked curve to YieldTrace

Two distinct decimal strains may collapse to one binary64 number. The
`binary64` section lists collapsed increases, overflow and nonzero values
rounded to zero, alongside the independent decimal-order result. The normal
JSON audit continues to use decimal order for its exit status.

If the input is already in engineering strain fractions and MPa, use
`--format yieldtrace` for a single selected specimen. The command validates
the full curve before printing anything. It rejects a non-increasing curve,
fewer than three samples and the reported precision problems. A failed
handoff exits 2 with empty standard output. No units are converted.

```sh
python strain_ledger.py examples/two-runs.csv --group-column specimen --only R --format yieldtrace > selected.csv
python ../yieldtrace/yieldtrace.py selected.csv --fit-end 0.0015
```

The second command assumes a sibling [YieldTrace](https://github.com/DamienHarry/yieldtrace)
checkout. In this synthetic file the crossing is bracketed by samples 6 and 7,
original lines **10 and 12**. Try specimen Q to see a blocked export. The CSV
includes the selected strain, stress and original record start lines, with
specimen names and notes omitted. It still contains raw measurements. Write
to a new file and keep it private.

## Reproduce a measured example without bundling the data

Download the **[UC Berkeley 2024 teaching CSV](https://stat151a.berkeley.edu/spring-2024/datasets/data.html#aluminum-dataset)** using the aluminum section’s “Link to csv”. The checked derivative’s SHA-256 is `e648e0bf4d4c5ee931245a252b59786c8dee608255fded09919d3d309232073c`. It is an aggregate teaching file, not a hash of the original individual measurements.

```sh
python strain_ledger.py aluminum_dataset.csv --strain-column Strain \
  --stress-column Stress_MPa --group-column filename \
  --only T_020_A_1_001_022_03.csv --only T_020_A_2_002_024_04.csv \
  --only T_020_A_3_003_025_05.csv --limit 1
```

All three specimens are from lot A, tested in uniaxial tension at 20 °C.

- `T_020_A_1_001_022_03` has 614 samples and 11 decreasing pairs. The first decrease is on CSV lines 62107–62108.
- `T_020_A_2_002_024_04` has 645 samples and 9 decreasing pairs. The first decrease is on CSV lines 62720–62721.
- `T_020_A_3_003_025_05` has 630 samples and 14 decreasing pairs. The first decrease is on CSV lines 63367–63368.

All three were also rejected by YieldTrace after extracting only the strain and stress columns in original order. No proof stress was estimated. The measured data are from [Michael Shields, Mendeley Data v2](https://doi.org/10.17632/rd6jm9tyb6.2) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). This repo includes only its own synthetic input.

For the specimen naming scheme and the test setup, read the [paper by B. S. Aakash, JohnPatrick Connors and Michael D. Shields](https://doi.org/10.1016/j.dib.2019.104085) or the [open full text on PubMed Central](https://pmc.ncbi.nlm.nih.gov/articles/PMC6603851/).

### Check how far the reversals reach

```sh
python strain_ledger.py aluminum_dataset.csv --strain-column Strain --stress-column Stress_MPa --group-column filename --only T_020_A_1_001_022_03.csv --format review --limit 1
python check_berkeley.py aluminum_dataset.csv --compare
```

| Lot A specimen | Longest increasing paths |
| --- | --- |
| 1 | One path of 598 readings. 16 outside it, with 11 adjacent decreases. |
| 2 | Two paths of 634 readings. Each leaves 11 outside, with 9 adjacent decreases in the file. |
| 3 | Two paths of 614 readings. Each leaves 16 outside, with 14 adjacent decreases in the file. |

The [reproduction script](check_berkeley.py) first checks the exact file digest. With `--compare` it independently checks lengths and counts by considering every pair of positions within each of 154 specimens. It reads the local file only.

Looking at **strain alone** for the 100 filenames starting with `T_` (65,670 readings), 72 have a repeat or a decrease. In 28 the number of adjacent order issues differs from the number left outside a longest path. In 41 there is more than one longest path.

Of all 154 groups, 153 have complete stress data and can form order cases (127,335 readings). CSV lines 66575–66578 contain `NA` stress in `T_020_C_3_009_047_03.csv`. That blocks the entire 439-reading case. The strain-only survey still counts it. Do not silently discard the missing rows.

[MIT license for the code](LICENSE).
