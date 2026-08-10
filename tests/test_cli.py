import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).parents[1]

from scripts.build_data import _existing_records, _from_api, _merge_replacement_records


class BuildDataCliTests(unittest.TestCase):
    def test_api_refresh_stops_at_latest_released_quarter(self):
        calls = []

        def fake_fetch(_api_key, year, quarter, **scope):
            calls.append((year, quarter, scope))
            return []

        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(
                api_key_env="NATIONWIDE_TEST_KEY",
                start_year=2025,
                end_year=2025,
                output=Path(directory) / "data",
            )
            with patch.dict(os.environ, {"NATIONWIDE_TEST_KEY": "secret"}):
                with patch("scripts.build_data.fetch_transactions", fake_fetch):
                    rows = _from_api(
                        args,
                        datetime(2025, 8, 15, tzinfo=timezone.utc),
                    )

        self.assertEqual(rows, [])
        self.assertEqual(len(calls), 47)
        self.assertEqual(calls[0], (2025, 1, {"area": "01"}))
        self.assertEqual(calls[-1], (2025, 1, {"area": "47"}))

    def test_api_refresh_does_not_request_current_year_in_january(self):
        calls = []

        def fake_fetch(_api_key, year, quarter, **scope):
            calls.append((year, quarter, scope))
            return []

        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(
                api_key_env="NATIONWIDE_TEST_KEY",
                start_year=2024,
                end_year=2025,
                output=Path(directory) / "data",
            )
            with patch.dict(os.environ, {"NATIONWIDE_TEST_KEY": "secret"}):
                with patch("scripts.build_data.fetch_transactions", fake_fetch):
                    _from_api(
                        args,
                        datetime(2025, 1, 15, tzinfo=timezone.utc),
                    )

        self.assertEqual(len(calls), 47 * 3)
        self.assertEqual(calls[-1], (2024, 3, {"area": "47"}))

    def test_reads_compact_existing_partitions_for_incremental_refresh(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "tokyo").mkdir()
            (output / "manifest.json").write_text(
                json.dumps(
                    {
                        "record_schema": [
                            "municipality_code",
                            "station_ja",
                            "period",
                        ],
                        "regions": {
                            "tokyo": {
                                "municipalities": [
                                    {
                                        "code": "13101",
                                        "name_en": "Chiyoda Ward",
                                        "name_ja": "千代田区",
                                    }
                                ]
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            (output / "tokyo" / "2024.json").write_text(
                json.dumps([["13101", "神田", "2024Q2"]]),
                encoding="utf-8",
            )

            rows = _existing_records(output)

        self.assertEqual(rows[0]["year"], 2024)
        self.assertEqual(rows[0]["quarter"], 2)
        self.assertEqual(rows[0]["municipality_en"], "Chiyoda Ward")
        self.assertEqual(rows[0]["municipality_ja"], "千代田区")

    def test_api_refresh_preserves_bilingual_municipality_names(self):
        fetched = {
            "Type": "中古マンション等",
            "MunicipalityCode": "13101",
            "Municipality": "千代田区",
            "DistrictName": "神田",
            "NearestStation": "神田",
            "TimeToNearestStation": "8",
            "TradePrice": "60000000",
            "Area": "50",
            "BuildingYear": "2005",
            "Period": "2025年第1四半期",
        }

        def fake_fetch(_api_key, _year, _quarter, **scope):
            return [fetched] if scope == {"area": "13"} else []

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "data"
            output.mkdir()
            (output / "manifest.json").write_text(
                json.dumps(
                    {
                        "record_schema": [],
                        "regions": {
                            "tokyo": {
                                "municipalities": [
                                    {
                                        "code": "13101",
                                        "name_en": "Chiyoda Ward",
                                        "name_ja": "千代田区",
                                    }
                                ]
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            args = SimpleNamespace(
                api_key_env="NATIONWIDE_TEST_KEY",
                start_year=2025,
                end_year=2025,
                output=output,
            )
            with patch.dict(os.environ, {"NATIONWIDE_TEST_KEY": "secret"}):
                with patch("scripts.build_data.fetch_transactions", fake_fetch):
                    rows = _from_api(
                        args,
                        datetime(2025, 8, 15, tzinfo=timezone.utc),
                    )

        self.assertEqual(rows[0]["municipality_en"], "Chiyoda Ward")
        self.assertEqual(rows[0]["municipality_ja"], "千代田区")

    def test_incremental_csv_replaces_only_matching_period_and_prefecture(self):
        existing = [
            {"municipality_code": "13101", "period": "2026Q1", "price": 1},
            {"municipality_code": "13101", "period": "2025Q4", "price": 2},
            {"municipality_code": "27102", "period": "2026Q1", "price": 3},
        ]
        incoming = [
            {"municipality_code": "13101", "period": "2026Q1", "price": 4}
        ]

        rows = _merge_replacement_records(existing, incoming)

        self.assertEqual(
            rows,
            [
                {"municipality_code": "13101", "period": "2025Q4", "price": 2},
                {"municipality_code": "27102", "period": "2026Q1", "price": 3},
                {"municipality_code": "13101", "period": "2026Q1", "price": 4},
            ],
        )

    def test_applies_bilingual_municipality_names_to_csv_build(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site-data"
            names = Path(directory) / "municipalities.json"
            names.write_text(
                json.dumps(
                    {
                        "13101": {
                            "name_en": "Chiyoda Ward",
                            "name_ja": "千代田区",
                        }
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "build_data.py"),
                    "--csv",
                    str(ROOT / "tests" / "fixtures" / "mlit_transactions.csv"),
                    "--municipality-names",
                    str(names),
                    "--output",
                    str(output),
                    "--generated-at",
                    "2026-07-26T00:00:00Z",
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((output / "manifest.json").read_text())

        self.assertEqual(
            manifest["regions"]["tokyo"]["municipalities"][0]["name_en"],
            "Chiyoda Ward",
        )

    def test_builds_site_data_from_official_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site-data"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "build_data.py"),
                    "--csv",
                    str(ROOT / "tests" / "fixtures" / "mlit_transactions.csv"),
                    "--output",
                    str(output),
                    "--generated-at",
                    "2026-07-26T00:00:00Z",
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((output / "manifest.json").read_text())

        self.assertEqual(manifest["regions"]["tokyo"]["record_count"], 1)
        self.assertIn("published 1 records", result.stdout)

    def test_combines_multiple_official_exports_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site-data"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "build_data.py"),
                    "--csv",
                    str(ROOT / "tests" / "fixtures" / "mlit_transactions.csv"),
                    "--csv",
                    str(ROOT / "tests" / "fixtures" / "mlit_osaka.csv"),
                    "--output",
                    str(output),
                    "--generated-at",
                    "2026-07-26T00:00:00Z",
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((output / "manifest.json").read_text())

        self.assertEqual(manifest["regions"]["tokyo"]["record_count"], 1)
        self.assertEqual(manifest["regions"]["osaka"]["record_count"], 1)
        self.assertIn("published 2 records", result.stdout)


if __name__ == "__main__":
    unittest.main()
