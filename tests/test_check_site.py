import json
import tempfile
import unittest
from pathlib import Path

from scripts.check_site import check_site


class SiteCheckTests(unittest.TestCase):
    def _site(self, root):
        site = Path(root)
        (site / "js").mkdir(parents=True)
        (site / "data" / "tokyo").mkdir(parents=True)
        (site / "data" / "osaka").mkdir(parents=True)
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
        for name in ("analytics.js", "charts.js", "data.js", "map.js"):
            (site / "js" / name).write_text("export {};", encoding="utf-8")
        manifest = {
            "record_schema": ["period", "price"],
            "regions": {
                "tokyo": {"years": [2024], "record_count": 1},
                "osaka": {"years": [2024], "record_count": 1},
            },
        }
        (site / "data" / "manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        for region in ("tokyo", "osaka"):
            (site / "data" / region / "2024.json").write_text(
                json.dumps([["2024Q1", 50_000_000]]), encoding="utf-8"
            )
        return site

    def test_accepts_complete_partitioned_site(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(check_site(self._site(directory)), [])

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
