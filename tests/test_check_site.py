import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pipeline.prefectures import PREFECTURES
from scripts.check_site import check_site

ROOT = Path(__file__).parents[1]


class SiteCheckTests(unittest.TestCase):
    def _site(self, root):
        site = Path(root)
        (site / "js").mkdir(parents=True)
        (site / "data").mkdir(parents=True)
        (site / "index.html").write_text(
            '<link href="./styles.css"><script src="./js/app.js"></script>',
            encoding="utf-8",
        )
        (site / "styles.css").write_text("body{}", encoding="utf-8")
        (site / "leaflet.css").write_text(
            ".leaflet-container{overflow:hidden}", encoding="utf-8"
        )
        (site / "js" / "app.js").write_text(
            'fetch("./data/manifest.json")', encoding="utf-8"
        )
        for name in (
            "analytics.js",
            "charts.js",
            "data.js",
            "map.js",
            "properties.js",
        ):
            (site / "js" / name).write_text("export {};", encoding="utf-8")
        manifest = {
            "record_schema": ["period", "price"],
            "regions": {
                region: {"years": [2024], "record_count": 1}
                for region in PREFECTURES
            },
        }
        (site / "data" / "manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        for region in PREFECTURES:
            (site / "data" / region).mkdir(parents=True)
            (site / "data" / region / "2024.json").write_text(
                json.dumps([["2024Q1", 50_000_000]]), encoding="utf-8"
            )
        return site

    def test_accepts_complete_partitioned_site(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(check_site(self._site(directory)), [])

    def test_command_line_checker_loads_project_modules(self):
        with tempfile.TemporaryDirectory() as directory:
            site = self._site(directory)
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "check_site.py"),
                    str(site),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("site artifact is valid", result.stdout)

    def test_reports_missing_partition_and_absolute_asset_url(self):
        with tempfile.TemporaryDirectory() as directory:
            site = self._site(directory)
            (site / "data" / "osaka" / "2024.json").unlink()
            (site / "index.html").write_text(
                '<script src="/js/app.js"></script>', encoding="utf-8"
            )

            errors = check_site(site)

        self.assertTrue(any("osaka/2024.json" in error for error in errors))
        self.assertTrue(any("root-relative asset URL" in error for error in errors))

    def test_reports_missing_property_table_module(self):
        with tempfile.TemporaryDirectory() as directory:
            site = self._site(directory)
            (site / "js" / "properties.js").unlink()

            errors = check_site(site)

        self.assertIn("missing required file: js/properties.js", errors)

    def test_reports_missing_official_prefecture(self):
        with tempfile.TemporaryDirectory() as directory:
            site = self._site(directory)
            manifest_path = site / "data" / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            del manifest["regions"]["okinawa"]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            errors = check_site(site)

        self.assertIn("manifest is missing region: okinawa", errors)

    def test_rejects_external_stylesheet_dependencies(self):
        with tempfile.TemporaryDirectory() as directory:
            site = self._site(directory)
            (site / "index.html").write_text(
                '<link rel="stylesheet" href="https://cdn.example/map.css">',
                encoding="utf-8",
            )

            errors = check_site(site)

        self.assertTrue(
            any("external stylesheet dependency" in error for error in errors)
        )

    def test_rejects_published_secret_name(self):
        with tempfile.TemporaryDirectory() as directory:
            site = self._site(directory)
            (site / "js" / "app.js").write_text(
                'const name = "MLIT_API_KEY";', encoding="utf-8"
            )

            errors = check_site(site)

        self.assertTrue(any("secret name" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
