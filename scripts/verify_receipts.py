import argparse
import csv
import json
import re
import sqlite3
from pathlib import Path


def receipts(source, jmeter):
    with source.open() as stream:
        if jmeter:
            for row in csv.DictReader(stream):
                if row["responseCode"] == "201":
                    yield (row["filingId"], int(row["year"]), int(row["cents"]), "Received")
        else:
            for line in stream:
                match = re.search(r'ACCEPTED,([A-Za-z0-9-]+),(\d+),(\d+)', line)
                if match:
                    key, year, cents = match.groups()
                    yield (key, int(year), int(cents), "Received")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("database", type=Path)
    parser.add_argument("run_id")
    parser.add_argument("source", type=Path)
    parser.add_argument("--jmeter", action="store_true")
    args = parser.parse_args()
    expected = list(receipts(args.source, args.jmeter))
    prefix = f"{args.run_id}-"
    with sqlite3.connect(f"{args.database.resolve().as_uri()}?mode=ro", uri=True) as db:
        actual = {
            row[0]: row for row in db.execute(
                """SELECT id, tax_year, refund_cents, status FROM tax_returns
                   WHERE id >= ? AND id < ?""", (prefix, f"{args.run_id}.")
            )
        }
    mismatches = [row[0] for row in expected if actual.get(row[0]) != row]
    duplicates = len(expected) - len({row[0] for row in expected})
    extra = actual.keys() - {row[0] for row in expected}
    print(json.dumps({
        "acknowledged": len(expected), "stored": len(actual), "mismatches": len(mismatches),
        "first_mismatches": mismatches[:10], "duplicate_receipts": duplicates,
        "stored_without_observed_receipt": len(extra), "first_unacknowledged": sorted(extra)[:10],
    }, indent=2))
    return bool(not expected or mismatches or duplicates)


if __name__ == "__main__":
    raise SystemExit(main())
