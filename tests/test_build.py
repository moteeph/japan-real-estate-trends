import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from pipeline.build import REGIONS, _region_for, build_dataset


TOKYO_RECORD = {
    "municipality_code": "13101",
    "municipality_ja": "千代田区",
    "district_ja": "神田",
    "station_ja": "神田",
    "walk_minutes": 8,
    "price": 60_000_000,
    "area_sqm": 50.0,
    "price_per_sqm": 1_200_000,
    "building_year": 2005,
    "building_age": 19,
    "year": 2024,
    "quarter": 2,
    "period": "2024Q2",
    "latitude": 35.6917,
    "longitude": 139.7709,
}

OSAKA_RECORD = {
    "municipality_code": "27127",
    "municipality_ja": "北区",
    "district_ja": "梅田",
    "station_ja": "大阪",
    "walk_minutes": 5,
    "price": 45_000_000,
    "area_sqm": 45.0,
    "price_per_sqm": 1_000_000,
    "building_year": 2010,
    "building_age": 13,
    "year": 2023,
    "quarter": 4,
    "period": "2023Q4",
    "latitude": 34.7025,
    "longitude": 135.4959,
}


def repeated(record, count):
    rows = []
    for index in range(count):
        row = deepcopy(record)
        row["price"] += index * 1_000_000
        row["price_per_sqm"] = round(row["price"] / row["area_sqm"])
        rows.append(row)
    return rows


class DatasetBuilderTests(unittest.TestCase):
    def test_routes_every_prefecture_by_municipality_code(self):
        self.assertEqual(len(REGIONS), 47)
        self.assertEqual(_region_for("01101"), "hokkaido")
        self.assertEqual(_region_for("13101"), "tokyo")
        self.assertEqual(_region_for("27127"), "osaka")
        self.assertEqual(_region_for("47201"), "okinawa")

    def test_partitions_records_and_writes_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "data"
            manifest = build_dataset(
                repeated(TOKYO_RECORD, 5) + repeated(OSAKA_RECORD, 5),
                output,
                "2026-07-26T00:00:00Z",
            )

            self.assertEqual(manifest["regions"]["tokyo"]["years"], [2024])
            self.assertEqual(manifest["regions"]["osaka"]["years"], [2023])
            self.assertEqual(manifest["latest_period"], "2024Q2")
            self.assertEqual(manifest["provisional_period"], "2024Q2")
            self.assertEqual(manifest["regions"]["tokyo"]["record_count"], 5)
            self.assertEqual(manifest["regions"]["tokyo"]["code"], "13")
            self.assertEqual(
                manifest["regions"]["tokyo"]["municipalities"][0],
                {"code": "13101", "name_en": "千代田区", "name_ja": "千代田区"},
            )

            rows = json.loads((output / "tokyo" / "2024.json").read_text())
            schema = manifest["record_schema"]
            self.assertEqual(rows[0][schema.index("period")], "2024Q2")
            self.assertNotIn("latitude", schema)
            self.assertNotIn("district_ja", schema)
            self.assertEqual(
                json.loads((output / "manifest.json").read_text()), manifest
            )

    def test_uses_bilingual_municipality_names_from_records(self):
        record = deepcopy(TOKYO_RECORD)
        record["municipality_en"] = "Chiyoda Ward"
        with tempfile.TemporaryDirectory() as directory:
            manifest = build_dataset(
                [record],
                Path(directory) / "data",
                "2026-07-26T00:00:00Z",
            )

        self.assertEqual(
            manifest["regions"]["tokyo"]["municipalities"][0],
            {
                "code": "13101",
                "name_en": "Chiyoda Ward",
                "name_ja": "千代田区",
            },
        )

    def test_falls_back_to_japanese_municipality_name(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = build_dataset(
                [OSAKA_RECORD],
                Path(directory) / "data",
                "2026-07-26T00:00:00Z",
            )

        self.assertEqual(
            manifest["regions"]["osaka"]["municipalities"][0],
            {"code": "27127", "name_en": "北区", "name_ja": "北区"},
        )

    def test_station_cells_below_five_are_suppressed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "data"
            manifest = build_dataset(
                repeated(TOKYO_RECORD, 4),
                output,
                "2026-07-26T00:00:00Z",
            )

        self.assertEqual(manifest["regions"]["tokyo"]["station_points"], [])

    def test_station_cell_contains_location_and_count_at_threshold(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "data"
            manifest = build_dataset(
                repeated(TOKYO_RECORD, 5),
                output,
                "2026-07-26T00:00:00Z",
            )

        point = manifest["regions"]["tokyo"]["station_points"][0]
        self.assertEqual(point["station_ja"], "神田")
        self.assertEqual(point["count"], 5)
        self.assertEqual(point["latitude"], 35.6917)
        self.assertEqual(point["longitude"], 139.7709)

    def test_empty_build_preserves_previous_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "data"
            output.mkdir()
            original = {"generated_at": "previous"}
            (output / "manifest.json").write_text(json.dumps(original))

            with self.assertRaisesRegex(ValueError, "no supported records"):
                build_dataset([], output, "2026-07-26T00:00:00Z")

            self.assertEqual(
                json.loads((output / "manifest.json").read_text()), original
            )


if __name__ == "__main__":
    unittest.main()
