"""Review strictly increasing subsequences without rewriting any measurements."""
from bisect import bisect_left, bisect_right
from decimal import Decimal
import json

MAX_REVIEW = 50000
# An explicit saturation marker avoids constructing unbounded integers on a
# long sequence of ties. Status and membership stay exact even above the cap.
COUNT_LIMIT = 1 << 4096


class Selection:
    """Adapter for audit()'s validated measurement collector."""

    def __init__(self):
        self.rows = []

    def writerow(self, record):
        if len(self.rows) >= MAX_REVIEW:
            raise ValueError("Review at most 50,000 samples from one specimen")
        x, y, line = record
        self.rows.append([line, x, y])


def _count(number):
    return str(number) if number < COUNT_LIMIT else None


def _pass(ranks, width, reverse=False):
    """Best lengths, counts and one neighbor on each side of each sample.

    The query ends just before this rank to keep comparisons strict. Equal
    ranks may add to the number of paths but never extend each other.
    """
    tree = [(0, 0, None)] * (width + 1)
    result = [None] * len(ranks)
    indices = range(len(ranks) - 1, -1, -1) if reverse else range(len(ranks))
    for i in indices:
        rank = width + 1 - ranks[i] if reverse else ranks[i]
        j = rank - 1
        best, ways, link = 0, 1, None
        while j:
            length, count, other = tree[j]
            if length > best:
                best, ways, link = length, count, other
            elif length == best and length:
                ways = min(COUNT_LIMIT, ways + count)
            j -= j & -j
        result[i] = (best + 1, ways, link)
        j = rank
        while j <= width:
            length, count, other = tree[j]
            if best + 1 > length:
                tree[j] = (best + 1, ways, i)
            elif best + 1 == length:
                tree[j] = (length, min(COUNT_LIMIT, ways + count), other)
            j += j & -j
    return result


def _positions(rows):
    values = [Decimal(x) for _, x, _ in rows]
    # No negation or subtraction of Decimals. Either can round under the
    # default decimal context even when the input literals are distinct.
    ranks = [0] * len(rows)
    width = 0
    previous = None
    for i in sorted(range(len(rows)), key=values.__getitem__):
        if values[i] != previous:
            width += 1
            previous = values[i]
        ranks[i] = width
    return ranks, _pass(ranks, width), _pass(ranks, width, True)


def review(rows, *, limit=10, focus=None, case=False):
    """Rows have already passed the main decimal and CSV checks in audit()."""
    if not rows or len(rows) > MAX_REVIEW or not 0 <= limit <= 100:
        raise ValueError("Use 1–50,000 rows and a limit from 0 to 100")
    if case and focus is not None:
        raise ValueError("Use --format review for a focus line")
    ranks, before, after = _positions(rows)
    best = max(row[0] for row in before)
    ways = sum(count for n, count, _ in before if n == best)
    layer_size = [0] * (best + 1)
    for i, (rank, _, _) in enumerate(before):
        if rank + after[i][0] - 1 == best:
            layer_size[rank] += 1
    roles = ("always", "sometimes", "never")
    counts = dict.fromkeys(roles, 0)
    examples = {name: [] for name in roles}
    selected = None
    for i, (rank, left, _) in enumerate(before):
        line = rows[i][0]
        length = rank + after[i][0] - 1
        role = "never" if length < best else "always" if layer_size[rank] == 1 else "sometimes"
        counts[role] += 1
        if case or (len(examples[role]) >= limit and line != focus):
            continue
        row = {
            "source_line": line, "sample": i + 1, "length_if_required": length,
            "length_if_excluded": best - int(role == "always"),
            "position_in_longest": rank if length == best else None,
            "longest_through": _count(left * after[i][1]) if length == best else "0",
        }
        if len(examples[role]) < limit:
            examples[role].append(row)
        if line == focus:
            # A witness is a sequence of input references only. It can be
            # shorter than the global optimum if this row is always absent.
            witness = []
            current = i
            while current is not None:
                witness.append(rows[current][0])
                current = before[current][2]
            witness.reverse()
            current = after[i][2]
            while current is not None:
                witness.append(rows[current][0])
                current = after[current][2]
            selected = {**row, "membership": role, "witness_if_required": witness}
    if focus is not None and selected is None:
        raise ValueError("Focus must be a record start line in the selected specimen")
    summary = {"samples": len(rows), "retained": best, "outside": len(rows) - best,
               "paths": _count(ways), **counts}
    if case:
        return case_file(rows, summary, positions=(ranks, before, after))
    return {"summary": summary, "examples": examples, "focus": selected}


def case_file(rows, summary, *, positions=None):
    """The exact-decimal viewer has tighter bounds than the general audit."""
    if summary["paths"] is None:
        raise ValueError("Too many paths for order-case. Use --format review for membership")
    for line, x, y in rows:
        for raw in (x, y):
            value = Decimal(raw)
            if not -36 <= value.as_tuple().exponent <= 36 or len(value.as_tuple().digits) > 48:
                raise ValueError(f"Line {line} exceeds the order-case decimal limits")
    packet = {"format": "strain-order/1", "rows": rows, "summary": summary}
    if len(json.dumps(packet)) + 2 > 8 * 1024**2:
        raise ValueError("The order-case file would exceed 8 MiB")
    # The interactive viewer visits all viable links. Count those links
    # before sending it a wide group of interchangeable measurements.
    ids, left, right = positions if positions is not None else _positions(rows)
    layers = [[] for _ in range(summary["retained"])]
    for i, (rank, _, _) in enumerate(left):
        if rank + right[i][0] - 1 == len(layers):
            layers[rank-1].append(i)
    links = 0
    for level in range(1, len(layers)):
        previous = layers[level-1]
        ordered = [-ids[j] for j in previous]
        for i in layers[level]:
            links += bisect_left(previous, i) - bisect_right(ordered, -ids[i])
            if links > 600000:
                raise ValueError("Too many links for order-case. Use --format review for membership")
    return packet
