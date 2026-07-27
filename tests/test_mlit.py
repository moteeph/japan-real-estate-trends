import gzip
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from urllib.error import URLError

from pipeline.mlit import fetch_transactions, read_csv_records


FIXTURES = Path(__file__).parent / "fixtures"


class CsvAdapterTests(unittest.TestCase):
    def test_maps_japanese_csv_headers(self):
        rows = list(read_csv_records(FIXTURES / "mlit_transactions.csv"))

        self.assertEqual(rows[0]["Type"], "中古マンション等")
        self.assertEqual(rows[0]["MunicipalityCode"], "13101")
        self.assertEqual(rows[0]["NearestStation"], "神田")
        self.assertEqual(rows[0]["TimeToNearestStation"], "8")

    def test_reads_cp932_csv(self):
        source = (
            "種類,市区町村コード,取引価格（総額）,面積（㎡）,取引時点\n"
            "中古マンション等,27127,45000000,45,2023年第4四半期\n"
        ).encode("cp932")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "osaka.csv"
            path.write_bytes(source)
            rows = list(read_csv_records(path))

        self.assertEqual(rows[0]["MunicipalityCode"], "27127")
        self.assertEqual(rows[0]["TradePrice"], "45000000")

    def test_maps_live_export_transaction_period_header(self):
        source = (
            "種類,市区町村コード,取引価格（総額）,面積（㎡）,取引時期\n"
            "中古マンション等,13101,60000000,50,2025年第3四半期\n"
        ).encode("cp932")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "live-export.csv"
            path.write_bytes(source)
            row = next(read_csv_records(path))

        self.assertEqual(row["Period"], "2025年第3四半期")

    def test_reads_csv_from_zip(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "transactions.zip"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr(
                    "tokyo.csv",
                    (FIXTURES / "mlit_transactions.csv").read_bytes(),
                )

            rows = list(read_csv_records(archive))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["DistrictName"], "神田")


class ApiAdapterTests(unittest.TestCase):
    def test_missing_api_key_is_rejected_before_network_access(self):
        with self.assertRaisesRegex(ValueError, "MLIT_API_KEY"):
            fetch_transactions("", 2025, 1, "13101")

    def test_fetches_gzipped_api_response_with_subscription_header(self):
        payload = gzip.compress(
            json.dumps(
                {
                    "data": [
                        {
                            "Type": "中古マンション等",
                            "MunicipalityCode": "13101",
                        }
                    ]
                }
            ).encode("utf-8")
        )
        calls = []

        class Response:
            headers = {"Content-Encoding": "gzip"}

            def read(self):
                return payload

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def open_url(request, timeout):
            calls.append((request, timeout))
            return Response()

        rows = fetch_transactions(
            "secret-key", 2025, 1, "13101", open_url=open_url
        )

        self.assertEqual(rows[0]["MunicipalityCode"], "13101")
        request, timeout = calls[0]
        self.assertIn("year=2025", request.full_url)
        self.assertIn("quarter=1", request.full_url)
        self.assertIn("city=13101", request.full_url)
        self.assertEqual(
            request.get_header("Ocp-apim-subscription-key"), "secret-key"
        )
        self.assertEqual(timeout, 60)

    def test_fetches_one_prefecture_with_area_parameter(self):
        body = json.dumps({"data": []}).encode("utf-8")
        calls = []

        class Response:
            headers = {}

            def read(self):
                return body

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def open_url(request, timeout):
            calls.append((request, timeout))
            return Response()

        rows = fetch_transactions(
            "secret-key",
            2025,
            1,
            area="01",
            open_url=open_url,
        )

        self.assertEqual(rows, [])
        self.assertIn("area=01", calls[0][0].full_url)
        self.assertNotIn("city=", calls[0][0].full_url)

    def test_requires_exactly_one_geographic_scope(self):
        with self.assertRaisesRegex(ValueError, "city or area"):
            fetch_transactions("secret-key", 2025, 1)
        with self.assertRaisesRegex(ValueError, "city or area"):
            fetch_transactions(
                "secret-key",
                2025,
                1,
                city="13101",
                area="13",
            )

    def test_retries_temporary_network_failures(self):
        body = json.dumps({"data": []}).encode("utf-8")
        attempts = []

        class Response:
            headers = {}

            def read(self):
                return body

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def open_url(_request, timeout):
            self.assertEqual(timeout, 60)
            attempts.append(1)
            if len(attempts) < 3:
                raise URLError("temporary")
            return Response()

        rows = fetch_transactions(
            "secret-key",
            2025,
            1,
            "13101",
            open_url=open_url,
            sleep=lambda _seconds: None,
        )

        self.assertEqual(rows, [])
        self.assertEqual(len(attempts), 3)


if __name__ == "__main__":
    unittest.main()
