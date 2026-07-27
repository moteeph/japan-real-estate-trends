import unittest

from pipeline.models import normalize_record, parse_period, parse_walk_minutes


class PeriodParsingTests(unittest.TestCase):
    def test_parses_japanese_quarter(self):
        self.assertEqual(parse_period("2024年第2四半期"), (2024, 2))

    def test_parses_compact_quarter(self):
        self.assertEqual(parse_period("2024Q3"), (2024, 3))

    def test_rejects_impossible_quarter(self):
        with self.assertRaises(ValueError):
            parse_period("2024Q5")


class WalkParsingTests(unittest.TestCase):
    def test_parses_numeric_minutes(self):
        self.assertEqual(parse_walk_minutes("8"), 8)

    def test_uses_lower_bound_for_range(self):
        self.assertEqual(parse_walk_minutes("30分?60分"), 30)

    def test_returns_none_when_walk_is_unreported(self):
        self.assertIsNone(parse_walk_minutes(""))


class RecordNormalizationTests(unittest.TestCase):
    def test_normalizes_existing_condominium(self):
        record = normalize_record(
            {
                "Type": "中古マンション等",
                "MunicipalityCode": "13101",
                "Prefecture": "東京都",
                "Municipality": "千代田区",
                "DistrictName": "神田",
                "NearestStation": "神田",
                "TimeToNearestStation": "8",
                "TradePrice": "60000000",
                "Area": "50",
                "BuildingYear": "2005年",
                "Period": "2024年第2四半期",
            }
        )

        self.assertEqual(
            record,
            {
                "municipality_code": "13101",
                "municipality_ja": "千代田区",
                "municipality_en": None,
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
            },
        )

    def test_accepts_english_type_and_field_names(self):
        record = normalize_record(
            {
                "Type": "Pre-owned Condominiums, etc.",
                "MunicipalityCode": "27127",
                "Municipality": "Kita Ward",
                "DistrictName": "Umeda",
                "TradePrice": "45000000",
                "Area": "45",
                "BuildingYear": "2010",
                "Period": "2023Q4",
            }
        )

        self.assertEqual(record["municipality_code"], "27127")
        self.assertEqual(record["price_per_sqm"], 1_000_000)
        self.assertEqual(record["building_age"], 13)

    def test_rejects_non_condominium(self):
        self.assertIsNone(
            normalize_record(
                {
                    "Type": "宅地(土地)",
                    "TradePrice": "60000000",
                    "Area": "50",
                    "Period": "2024年第2四半期",
                }
            )
        )

    def test_rejects_implausible_price_per_sqm(self):
        self.assertIsNone(
            normalize_record(
                {
                    "Type": "中古マンション等",
                    "MunicipalityCode": "13101",
                    "TradePrice": "10000000000",
                    "Area": "10",
                    "Period": "2024年第2四半期",
                }
            )
        )

    def test_missing_optional_values_do_not_reject_record(self):
        record = normalize_record(
            {
                "Type": "中古マンション等",
                "MunicipalityCode": "13101",
                "TradePrice": "30000000",
                "Area": "30",
                "Period": "2024年第2四半期",
            }
        )

        self.assertIsNone(record["walk_minutes"])
        self.assertIsNone(record["building_age"])


if __name__ == "__main__":
    unittest.main()
