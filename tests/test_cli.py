import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).parents[1]


class BuildDataCliTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
