import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).parents[1]

from scripts.build_data import _existing_records


class BuildDataCliTests(unittest.TestCase):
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
