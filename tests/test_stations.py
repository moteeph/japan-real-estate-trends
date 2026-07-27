import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from pipeline.prefectures import PREFECTURES
from pipeline.stations import (
    attach_station_coordinates,
    read_station_coordinates,
    read_station_coordinates_by_region,
)


def feature(name, group, coordinates):
    return {
        "type": "Feature",
        "properties": {"N02_005": name, "N02_005g": group},
        "geometry": {"type": "LineString", "coordinates": coordinates},
    }


class StationGeometryTests(unittest.TestCase):
    def test_reads_multiple_prefectures_in_one_archive_pass(self):
        payload = {
            "type": "FeatureCollection",
            "features": [
                feature("神田", "tokyo-kanda", [[139.7700, 35.6910], [139.7720, 35.6930]]),
                feature("大阪", "osaka", [[135.4940, 34.7010], [135.4980, 34.7050]]),
                feature("県庁前", "okinawa", [[127.6790, 26.2120], [127.6810, 26.2140]]),
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "stations.zip"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr(
                    "UTF-8/N02-24_Station.geojson",
                    json.dumps(payload, ensure_ascii=False),
                )

            stations = read_station_coordinates_by_region(
                archive,
                {
                    region: details["bounds"]
                    for region, details in PREFECTURES.items()
                },
            )

        self.assertEqual(
            stations["tokyo"]["神田"],
            {"latitude": 35.692, "longitude": 139.771},
        )
        self.assertEqual(
            stations["osaka"]["大阪"],
            {"latitude": 34.703, "longitude": 135.496},
        )
        self.assertEqual(
            stations["okinawa"]["県庁前"],
            {"latitude": 26.213, "longitude": 127.68},
        )

    def test_reads_station_centres_inside_selected_region(self):
        payload = {
            "type": "FeatureCollection",
            "features": [
                feature("神田", "tokyo-kanda", [[139.7700, 35.6910], [139.7720, 35.6930]]),
                feature("神田", "tokyo-kanda", [[139.7710, 35.6920], [139.7730, 35.6940]]),
                feature("大阪", "osaka", [[135.4940, 34.7010], [135.4980, 34.7050]]),
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "stations.zip"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr(
                    "UTF-8/N02-24_Station.geojson",
                    json.dumps(payload, ensure_ascii=False),
                )

            stations = read_station_coordinates(archive, "tokyo")

        self.assertEqual(
            stations["神田"],
            {"latitude": 35.6925, "longitude": 139.7715},
        )
        self.assertNotIn("大阪", stations)

    def test_skips_ambiguous_same_name_station_groups(self):
        payload = {
            "type": "FeatureCollection",
            "features": [
                feature("中央", "one", [[139.60, 35.60], [139.61, 35.61]]),
                feature("中央", "two", [[139.85, 35.80], [139.86, 35.81]]),
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "stations.zip"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr(
                    "UTF-8/N02-24_Station.geojson",
                    json.dumps(payload, ensure_ascii=False),
                )
            stations = read_station_coordinates(archive, "tokyo")

        self.assertNotIn("中央", stations)

    def test_attaches_only_matching_station_coordinates(self):
        rows = [
            {"station_ja": "神田", "price": 1},
            {"station_ja": "不明", "price": 2},
        ]
        attached = attach_station_coordinates(
            rows,
            {"神田": {"latitude": 35.6925, "longitude": 139.7715}},
        )

        self.assertEqual(attached[0]["latitude"], 35.6925)
        self.assertNotIn("latitude", attached[1])
        self.assertEqual(rows[0], {"station_ja": "神田", "price": 1})


if __name__ == "__main__":
    unittest.main()
