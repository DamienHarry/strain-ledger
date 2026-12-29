# Strain Ledger · 应变查验台

Find the exact sample pairs where tensile strain repeats or decreases, before passing a measured curve to a tool such as [YieldTrace](https://github.com/DamienHarry/yieldtrace). Interleaved specimens are checked independently. The report keeps both CSV line numbers and within-specimen sample numbers, so you can inspect the original measurement instead of silently sorting it.

拟合之前先查采样顺序：标记应变回退和重复读数，保留原始行号，不排序、不删点，也不计算屈服强度。

## Try it

Python 3.9+, standard library only. No network use and no changes to the input file.

```sh
python strain_ledger.py examples/synthetic.csv --group-column specimen
python -m unittest -v
```

The sample reports a decrease on specimen A across CSV lines 4 and 6 and an equal-strain pair on lines 6 and 7. Specimen B passes the order check. Exit 0 means every selected curve has at least two samples and strictly increasing strain. Exit 1 still prints the audit; at least one curve is too short or non-increasing. Exit 2 means the input could not be audited.

Input is UTF-8 CSV (BOM accepted). The default columns are `strain,stress_mpa`; override their names when needed. Specimen grouping uses exact text and keeps file order. Stress is checked for finite decimal values, not for a specific unit or monotonicity. Output includes SHA-256 of the exact file bytes. Limits: 32 MiB, 500,000 records, 2,000 selected specimens, and at most 100 reported example pairs per specimen; counts include all detected pairs.

**An order check is not a finding about material quality.** Instrument jitter, unloading, data-preparation errors and other effects can look similar in this report. A pass does not establish a valid elastic fit or justify a proof-stress estimate.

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

All three were also rejected by YieldTrace after extracting only the strain and stress columns in original order. No proof stress was estimated. The measured data are from [Michael Shields, Mendeley Data v2](https://doi.org/10.17632/rd6jm9tyb6.2) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)); see the [measurement paper by B. S. Aakash, JohnPatrick Connors and Michael D. Shields](https://doi.org/10.1016/j.dib.2019.104085). This repo includes only its own synthetic input.

Code: [MIT](LICENSE).
