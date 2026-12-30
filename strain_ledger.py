"""Audit stress–strain CSV sample order before fitting a tensile curve."""
import argparse
import csv
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import io
import json
import math
import sys
import os
from pathlib import Path
import re
import stat

MAX_BYTES = 32 * 1024**2
MAX_GROUPS = 2000
MAX_ROWS = 500000
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?")


@dataclass
class Curve:
    sample_count: int = 0
    duplicates: int = 0
    decreases: int = 0
    issues: list = field(default_factory=list)
    previous: tuple = (0, "")

    collapsed: int = 0
    unrepresentable: int = 0
    first_numeric_issue: dict = field(default_factory=dict)

    def append(self, line, raw, stress, limit):
        current = decimal(raw, line, "strain")
        self.sample_count += 1
        if any(not math.isfinite(float(x)) or (x and not float(x)) for x in (current, stress)):
            self.unrepresentable += 1
            if not self.first_numeric_issue:
                self.first_numeric_issue = {"kind": "overflow_or_underflow", "csv_line": line}
        if self.sample_count > 1:
            old_line, old = self.previous
            prior = Decimal(old)
            if (current > prior and math.isfinite(float(prior))
                    and float(current) == float(prior)):
                self.collapsed += 1
                if not self.first_numeric_issue:
                    self.first_numeric_issue = {"kind": "collapsed_increase",
                                                "previous_csv_line": old_line, "csv_line": line}
            if current <= prior:
                same = current == prior
                self.duplicates += same
                self.decreases += not same
                if len(self.issues) < limit:
                    self.issues.append({
                        "kind": "equal_strain" if same else "decreasing_strain",
                        "previous_csv_line": old_line, "csv_line": line,
                        "previous_sample": self.sample_count - 1, "sample": self.sample_count,
                        "previous_strain": old, "strain": raw,
                    })
        self.previous = (line, raw)

    def report(self):
        return {"samples": self.sample_count, "equal_pairs": self.duplicates,
                "decreasing_pairs": self.decreases, "first_issues": self.issues,
                "binary64": {"collapsed_increases": self.collapsed,
                             "unrepresentable_samples": self.unrepresentable,
                             "first_issue": self.first_numeric_issue or None},
                "status": "too_few_samples" if self.sample_count < 2 else
                "not_strictly_increasing" if self.duplicates or self.decreases else
                "strictly_increasing"}


def decimal(raw, line, kind):
    if len(raw) > 96 or not NUMBER.fullmatch(raw):
        raise ValueError(f"CSV line {line}: {kind} must be a finite decimal number")
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise ValueError(f"CSV line {line}: {kind} exceeds the decimal limits") from None
    if abs(value.as_tuple().exponent) > 1000:
        raise ValueError(f"CSV line {line}: {kind} has a decimal exponent outside ±1000")
    return value


def audit(data, strain="strain", stress="stress_mpa", group=None, only=None, limit=10, *, collect=None):
    if not 0 <= limit <= 100 or len(data) > MAX_BYTES:
        raise ValueError("Use 0–100 examples per curve and a CSV up to 32 MiB")
    required = [strain,stress] + ([group] if group else [])
    if (any(not isinstance(key, str) or not key.strip() for key in required)
            or group == "" or len(set(required)) != len(required) or (only and not group)):
        raise ValueError("Choose distinct column names; --only requires --group-column")
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    header = next(reader, [])
    if len(header) != len(set(header)) or not set(required).issubset(header):
        raise ValueError("Missing or duplicate CSV headers; need " + ", ".join(required))
    idx = {name:header.index(name) for name in required}
    curves = {}
    line = reader.line_num + 1
    for ordinal, row in enumerate(reader, 1):
        at, line = line, reader.line_num + 1
        if ordinal > MAX_ROWS:
            raise ValueError("CSV exceeds 500,000 input records")
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"CSV line {at}: column count differs from header")
        label = row[idx[group]] if group else "(all rows)"
        if only and label not in only:
            continue
        if not label.strip() or len(label) > 256:
            raise ValueError(f"CSV line {at}: empty or oversize curve identifier")
        if label not in curves:
            if len(curves) >= MAX_GROUPS:
                raise ValueError("CSV exceeds 2,000 selected curves")
            curves[label] = Curve()
        x, y = row[idx[strain]].strip(), row[idx[stress]].strip()
        measured = decimal(y, at, "stress")
        curves[label].append(at, x, measured, limit)
        if collect is not None:
            collect.writerow([x, y, at])
    if only and (missing := set(only) - set(curves)):
        raise ValueError("Requested curve not found: " + ", ".join(sorted(missing)))
    if not curves:
        raise ValueError("No matching measurements")
    return {"input_sha256": sha256(data).hexdigest(), "strain_column": strain,
            "stress_column": stress, "group_column": group,
            "all_strictly_increasing": all(c.report()["status"] == "strictly_increasing"
                                          for c in curves.values()),
            "curves": {k:c.report() for k,c in curves.items()}}


def yieldtrace_csv(data, strain="strain", stress="stress_mpa", group=None, only=None):
    """Create a complete in-memory handoff or return no measurements at all."""
    if group is not None and (not only or len(only) != 1):
        raise ValueError("Use exactly one --only with --group-column for YieldTrace")
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["strain", "stress_mpa", "source_line"])
    result = audit(data, strain, stress, group, only, limit=0, collect=writer)
    curve, = result["curves"].values()
    if not result["all_strictly_increasing"] or curve["samples"] < 3:
        raise ValueError("YieldTrace needs one strictly increasing curve with at least three samples")
    if curve["binary64"]["first_issue"]:
        issue = curve["binary64"]["first_issue"]
        raise ValueError(f"Cannot hand off to binary64 at CSV line {issue['csv_line']}: {issue['kind']}")
    return output.getvalue()


def order_report(data, strain="strain", stress="stress_mpa", group=None, only=None, *,
                 limit=10, focus=None, case=False):
    """Compare possible measurement orders separately from the strict handoff."""
    from order_review import Selection, review
    if group is not None and (not only or len(only) != 1):
        raise ValueError("Select exactly one specimen with --only for an order review")
    keep = Selection()
    result = audit(data, strain, stress, group, only, limit=0, collect=keep)
    report = review(keep.rows, limit=limit, focus=focus, case=case)
    if case:
        return report
    curve, = result["curves"].values()
    return {"format": "strain-review/1", "order": curve["status"],
            "equal_pairs": curve["equal_pairs"], "decreasing_pairs": curve["decreasing_pairs"],
            "binary64": curve["binary64"], **report}


def read_data(path):
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Expected a regular CSV file")
        return stream.read(MAX_BYTES + 1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",type=Path)
    p.add_argument("--strain-column",default="strain")
    p.add_argument("--stress-column",default="stress_mpa")
    p.add_argument("--group-column",help="Check each specimen separately in acquisition order")
    p.add_argument("--only",action="append",help="Select an exact specimen identifier; repeat as needed")
    p.add_argument("--limit",type=int,default=10,help="Number of example pairs per curve")
    p.add_argument("--format", choices=("json", "yieldtrace", "review", "order-case"), default="json",
                   help="review counts longest increasing paths, order-case keeps all raw readings for sensitivity analysis")
    p.add_argument("--focus-line", type=int, help="In review mode, inspect a physical CSV start line")
    args = p.parse_args()
    try:
        selected = (read_data(args.csv), args.strain_column, args.stress_column,
                    args.group_column, set(args.only or []))
        if args.focus_line is not None and args.format != "review":
            raise ValueError("--focus-line is only available with --format review")
        if args.format in ("review", "order-case"):
            case = args.format == "order-case"
            result = order_report(*selected, limit=args.limit, focus=args.focus_line, case=case)
            print(json.dumps(result, indent=None if case else 2, ensure_ascii=True))
            return 0 if case or result["order"] == "strictly_increasing" else 1
        if args.format == "yieldtrace":
            if args.only and len(args.only) > 1:
                raise ValueError("Choose exactly one specimen for YieldTrace")
            sys.stdout.write(yieldtrace_csv(*selected))
            return 0
        result = audit(*selected, args.limit)
    except (OSError,ValueError,ArithmeticError,csv.Error) as error:
        p.exit(2, f"strain-ledger: {error}\n")
    print(json.dumps(result,indent=2,ensure_ascii=True))
    return 0 if result["all_strictly_increasing"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
