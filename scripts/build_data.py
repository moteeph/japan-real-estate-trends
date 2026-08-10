#!/usr/bin/env python3
"""Build browser data from an official MLIT export or authenticated API."""

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.build import build_dataset
from pipeline.mlit import fetch_transactions, read_csv_records
from pipeline.models import normalize_record
from pipeline.prefectures import PREFECTURES, region_for_municipality
from pipeline.stations import (
    attach_station_coordinates,
    read_station_coordinates_by_region,
)


def _arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--csv",
        type=Path,
        action="append",
        help="Official MLIT CSV or ZIP; repeat to combine exports",
    )
    source.add_argument(
        "--api-key-env",
        metavar="NAME",
        help="Environment variable containing the MLIT API key",
    )
    parser.add_argument("--output", type=Path, default=ROOT / "site" / "data")
    parser.add_argument("--generated-at")
    parser.add_argument(
        "--stations",
        type=Path,
        help="Official MLIT N02 railway-station GML/GeoJSON ZIP",
    )
    parser.add_argument(
        "--municipality-names",
        type=Path,
        help="JSON object mapping municipality codes to bilingual names",
    )
    parser.add_argument("--start-year", type=int)
    parser.add_argument("--end-year", type=int)
    parser.add_argument(
        "--merge-existing",
        action="store_true",
        help=(
            "with --csv, preserve existing records outside each imported "
            "prefecture-quarter"
        ),
    )
    return parser.parse_args()


def _manifest_municipality_names(manifest):
    names = {}
    for details in manifest.get("regions", {}).values():
        for municipality in details.get("municipalities", []):
            code = str(municipality.get("code", ""))
            if code:
                names[code] = municipality
    return names


def _existing_records(output):
    rows = []
    if not output.exists():
        return rows
    manifest_path = output / "manifest.json"
    schema = None
    manifest = {}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        schema = manifest.get("record_schema")
    municipality_names = _manifest_municipality_names(manifest)
    for path in sorted(output.glob("*/*.json")):
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, list):
            for row in value:
                if isinstance(row, list) and isinstance(schema, list):
                    record = dict(zip(schema, row))
                elif isinstance(row, dict):
                    record = row
                else:
                    continue
                period = str(record.get("period", ""))
                if len(period) == 6 and period[4] == "Q":
                    record["year"] = int(period[:4])
                    record["quarter"] = int(period[5])
                names = municipality_names.get(str(record.get("municipality_code", "")))
                if names:
                    record["municipality_en"] = names.get("name_en")
                    record["municipality_ja"] = names.get("name_ja")
                rows.append(record)
    return rows


def _existing_municipality_names(output):
    manifest_path = output / "manifest.json"
    if not manifest_path.exists():
        return {}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return _manifest_municipality_names(manifest)


def _normalized(rows, municipality_names=None):
    names = municipality_names or {}
    result = []
    for raw in rows:
        record = normalize_record(raw)
        if record is not None:
            municipality = names.get(record["municipality_code"])
            if municipality:
                record["municipality_en"] = municipality.get("name_en")
                record["municipality_ja"] = (
                    municipality.get("name_ja") or record.get("municipality_ja")
                )
            result.append(record)
    return result


def _municipality_names(path):
    if path is None:
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("municipality names must be a JSON object")
    return payload


def _replacement_scope(record):
    municipality_code = str(record.get("municipality_code", ""))
    year = record.get("year")
    quarter = record.get("quarter")
    if year is None or quarter is None:
        period = str(record.get("period", ""))
        if len(period) == 6 and period[4] == "Q":
            year, quarter = period[:4], period[5]
    if len(municipality_code) < 2 or year is None or quarter is None:
        return None
    return municipality_code[:2], int(year), int(quarter)


def _merge_replacement_records(existing, incoming):
    """Replace only prefecture-quarter slices present in an import."""

    replacement_scopes = {
        scope for row in incoming if (scope := _replacement_scope(row)) is not None
    }
    preserved = [
        row for row in existing if _replacement_scope(row) not in replacement_scopes
    ]
    return preserved + incoming


def _latest_released_period(now):
    """Return the latest quarter expected in MLIT's quarterly publication cycle."""

    month_index = now.year * 12 + now.month - 1 - 6
    year, zero_based_month = divmod(month_index, 12)
    return year, zero_based_month // 3 + 1


def _from_api(args, now):
    api_key = os.environ.get(args.api_key_env, "")
    if not api_key:
        raise ValueError("{} is not set".format(args.api_key_env))

    start_year = args.start_year or now.year - 1
    end_year = args.end_year or now.year
    latest_year, latest_quarter = _latest_released_period(now)
    end_year = min(end_year, latest_year)
    codes = sorted(details["code"] for details in PREFECTURES.values())
    municipality_names = _existing_municipality_names(args.output)
    records = [
        row
        for row in _existing_records(args.output)
        if row.get("year", start_year) < start_year
    ]

    for year in range(start_year, end_year + 1):
        max_quarter = 4
        if year == latest_year:
            max_quarter = latest_quarter
        for quarter in range(1, max_quarter + 1):
            for area in codes:
                records.extend(
                    _normalized(
                        fetch_transactions(
                            api_key,
                            year,
                            quarter,
                            area=area,
                        ),
                        municipality_names,
                    )
                )

    return records


def main():
    args = _arguments()
    now = datetime.now(timezone.utc)
    generated_at = args.generated_at or now.isoformat(timespec="seconds")
    municipality_names = _municipality_names(args.municipality_names)

    if args.csv:
        existing = _existing_records(args.output) if args.merge_existing else []
        if args.merge_existing:
            existing_names = _existing_municipality_names(args.output)
            existing_names.update(municipality_names)
            municipality_names = existing_names
        incoming = []
        for source in args.csv:
            incoming.extend(
                _normalized(read_csv_records(source), municipality_names)
            )
        records = (
            _merge_replacement_records(existing, incoming)
            if args.merge_existing
            else incoming
        )
    else:
        records = _from_api(args, now)

    if args.stations:
        station_sets = read_station_coordinates_by_region(
            args.stations,
            {
                region: details["bounds"]
                for region, details in PREFECTURES.items()
            },
        )
        records_by_region = defaultdict(list)
        for row in records:
            region = region_for_municipality(row.get("municipality_code"))
            if region:
                records_by_region[region].append(row)
        records = [
            row
            for region in sorted(records_by_region)
            for row in attach_station_coordinates(
                records_by_region[region],
                station_sets[region],
            )
        ]

    manifest = build_dataset(records, args.output, generated_at)
    count = sum(
        region["record_count"] for region in manifest["regions"].values()
    )
    print("published {} records to {}".format(count, args.output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
