"""Reproduce the strain-only survey in README.md with a local teaching CSV.

Download directions, data attribution, licensing and the expected numbers
are in README.md. This script never downloads data or fits material properties.
"""
import argparse
import csv
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path

from order_review import review
from strain_ledger import decimal, order_report, read_data


DIGEST = "e648e0bf4d4c5ee931245a252b59786c8dee608255fded09919d3d309232073c"


def quadratic(values):
    """Independent check. Extend every earlier smaller observation."""
    length, count = [], []
    for i, x in enumerate(values):
        best, paths = 0, 1
        for j in range(i):
            if values[j] < x:
                if length[j] > best:
                    best, paths = length[j], count[j]
                elif length[j] == best:
                    paths += count[j]
        length.append(best + 1)
        count.append(paths)
    longest = max(length)
    return longest, sum(n for k, n in zip(length, count) if k == longest)


def survey(data, compare=False):
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError("This check needs the exact 2024 Berkeley teaching CSV listed in README.md")
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    rows, missing = {}, {}
    # Reading fieldnames consumes the header before we look up line_num.
    if "Strain" not in reader.fieldnames:
        raise ValueError("Strain column missing")
    start = reader.line_num + 1
    for row in reader:
        name, x, y = row["filename"], row["Strain"], row["Stress_MPa"]
        decimal(x, start, "strain")
        if y == "NA":
            missing.setdefault(name, []).append(start)
        else:
            decimal(y, start, "stress")
        rows.setdefault(name, []).append([start, x, y])
        start = reader.line_num + 1

    totals = dict(specimens=0, readings=0, flagged=0, pairs_differ_from_outside=0,
                  several_longest_paths=0, always=0, sometimes=0, never=0)
    examples = {}
    handoffs = 0
    size = 0
    for name, group in rows.items():
        values = [Decimal(x) for _, x, _ in group]
        pairs = sum(a >= b for a, b in zip(values, values[1:]))
        # The only field used for ordering is strain. Missing stress in one
        # specimen is reported separately and blocks that entire handoff.
        summary = review(group, limit=0)["summary"]
        if compare and quadratic(values) != (summary["retained"], int(summary["paths"])):
            raise ValueError("Independent order check failed for " + name)
        if name.startswith("T_"):
            totals["specimens"] += 1
            totals["readings"] += len(group)
            totals["flagged"] += pairs > 0
            totals["pairs_differ_from_outside"] += pairs != summary["outside"]
            totals["several_longest_paths"] += int(summary["paths"]) > 1
            for role in ("always", "sometimes", "never"):
                totals[role] += summary[role]
        if name.startswith("T_020_A_"):
            examples[name] = {"pairs": pairs, **summary}
        if name not in missing:
            if review(group, case=True)["summary"] != summary:
                raise ValueError("Case summary mismatch for " + name)
            handoffs += 1
            size += len(group)
        else:
            try:
                order_report(data, "Strain", "Stress_MPa", "filename", {name}, case=True)
            except ValueError as err:
                if f"line {missing[name][0]}: stress" not in str(err):
                    raise
            else:
                raise ValueError("Unexpected export with missing stress")
    return {"all_specimens": len(rows), "all_readings": sum(map(len, rows.values())),
            "quadratic_checked": len(rows) if compare else 0,
            "tension_strain_only": totals, "examples": examples, "missing_stress_lines": missing,
            "complete_cases": handoffs, "complete_readings": size}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--compare", action="store_true", help="Also check every group in quadratic time")
    args = parser.parse_args()
    try:
        print(json.dumps(survey(read_data(args.csv), args.compare), indent=2))
    except (ValueError, OSError, csv.Error) as error:
        parser.exit(2, f"check_berkeley: {error}\n")
