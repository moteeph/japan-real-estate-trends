#!/usr/bin/env python3
"""Build browser data from an official MLIT export or authenticated API."""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.build import OSAKA_WARDS, TOKYO_WARDS, build_dataset
from pipeline.mlit import fetch_transactions, read_csv_records
from pipeline.models import normalize_record


def _arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--csv", type=Path, help="Official MLIT CSV or ZIP")
    source.add_argument(
        "--api-key-env",
        metavar="NAME",
        help="Environment variable containing the MLIT API key",
    )
    parser.add_argument("--output", type=Path, default=ROOT / "site" / "data")
    parser.add_argument("--generated-at")
    parser.add_argument("--start-year", type=int)
    parser.add_argument("--end-year", type=int)
    return parser.parse_args()


def _existing_records(output):
    rows = []
    if not output.exists():
        return rows
    for path in sorted(output.glob("*/*.json")):
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, list):
            rows.extend(value)
    return rows


def _record_key(row):
    return (
        row.get("municipality_code"),
        row.get("district_ja"),
        row.get("station_ja"),
        row.get("period"),
        row.get("price"),
        row.get("area_sqm"),
        row.get("building_year"),
    )


def _normalized(rows):
    result = []
    for raw in rows:
        record = normalize_record(raw)
        if record is not None:
            result.append(record)
    return result


def _from_api(args, now):
    api_key = os.environ.get(args.api_key_env, "")
    if not api_key:
        raise ValueError("{} is not set".format(args.api_key_env))

    start_year = args.start_year or now.year - 1
    end_year = args.end_year or now.year
    codes = sorted(set(TOKYO_WARDS) | set(OSAKA_WARDS))
    records = _existing_records(args.output)

    for year in range(start_year, end_year + 1):
        max_quarter = 4
        if year == now.year:
            max_quarter = (now.month - 1) // 3 + 1
        for quarter in range(1, max_quarter + 1):
            for city in codes:
                records.extend(
                    _normalized(
                        fetch_transactions(api_key, year, quarter, city)
                    )
                )

    unique = {}
    for record in records:
        unique[_record_key(record)] = record
    return list(unique.values())


def main():
    args = _arguments()
    now = datetime.now(timezone.utc)
    generated_at = args.generated_at or now.isoformat(timespec="seconds")

    if args.csv:
        records = _normalized(read_csv_records(args.csv))
    else:
        records = _from_api(args, now)

    manifest = build_dataset(records, args.output, generated_at)
    count = sum(
        region["record_count"] for region in manifest["regions"].values()
    )
    print("published {} records to {}".format(count, args.output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
