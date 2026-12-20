"""Reconcile two stock snapshots without resolving ambiguity by accident."""
import argparse
import csv
import json
import re
from collections import defaultdict


def checked_lines(stream):
    """Reject ambiguous bare quotes even on Python versions accepting them."""
    quoted = False
    for line in stream:
        if "\x00" in line:
            raise csv.Error("NUL byte")
        at_start = True
        chars = iter(line)
        for char in chars:
            if quoted:
                if char != '"':
                    continue
                char = next(chars, None)
                if char == '"':
                    continue
                quoted = False
                if char is None:
                    break
                if char not in ",\r\n":
                    raise csv.Error("unexpected character after closing quote")
            elif char == '"':
                if not at_start:
                    raise csv.Error("quote inside unquoted field")
                quoted = True
            at_start = char == ","
        yield line


def read(path):
    rows = defaultdict(list)
    issues = []
    start = 1
    try:
        with open(path, encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(checked_lines(stream), strict=True)
            if next(reader, None) != ["sku", "quantity"]:
                return rows, ["expected header sku,quantity"], False
            while True:
                start = reader.line_num + 1
                fields = next(reader, None)
                if fields is None:
                    return rows, issues, True
                if not fields or not fields[0].strip():
                    issues.append(f"line {start}: missing SKU")
                    continue
                valid = len(fields) == 2 and re.fullmatch("[0-9]{1,100}", fields[1])
                rows[fields[0]].append(dict(lines=[start, reader.line_num],
                                            fields=fields, valid=bool(valid)))
    except (UnicodeError, csv.Error, OSError) as exc:
        issues.append(f"read stopped near line {start}: {exc}")
        return rows, issues, False


def reconcile(system, physical):
    left, a, ok_a = read(system)
    right, b, ok_b = read(physical)
    complete = ok_a and ok_b
    results = []
    status = 2 if a or b else 0
    for sku in sorted(left.keys() | right.keys()):
        item = dict(sku=sku, system=left[sku], physical=right[sku])
        results.append(item)
        reasons = [] if complete else ["incomplete file"]
        for side in ("system", "physical"):
            group = item[side]
            if len(group) > 1:
                reasons.append(side + " duplicate")
            if any(not r["valid"] for r in group):
                reasons.append(side + " invalid quantity or width")
        if reasons:
            status = 2
            item.update(state="hold", reasons=reasons)
            # Show how a silent last-write-wins import could change the result.
            if complete and left[sku] and right[sku] and all(
                    r["valid"] for r in left[sku] + right[sku]):
                x, y = ([int(r["fields"][1]) for r in group]
                        for group in (left[sku], right[sku]))
                item["possible_last_write_delta_bounds"] = [
                    str(min(y)-max(x)), str(max(y)-min(x))]
                item["sum_would_hide_duplicate"] = sum(x) == sum(y)
        elif not left[sku] or not right[sku]:
            item["state"] = "system only" if left[sku] else "physical only"
            status = max(status, 1)
        else:
            delta = int(right[sku][0]["fields"][1]) - int(left[sku][0]["fields"][1])
            item.update(state="difference" if delta else "match", delta=str(delta))
            status = max(status, int(bool(delta)))
    return dict(complete=complete, errors=dict(system=a, physical=b), items=results), status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system")
    parser.add_argument("physical")
    args = parser.parse_args()
    report, code = reconcile(args.system, args.physical)
    print(json.dumps(report, indent=2))
    raise SystemExit(code)
