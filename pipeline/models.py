"""Normalize MLIT transaction records into a compact browser-facing shape."""

import re
from typing import Any, Mapping, Optional, Tuple


CONDOMINIUM_TYPES = {
    "中古マンション等",
    "中古マンション",
    "pre-owned condominiums, etc.",
    "pre-owned condominium",
    "pre-owned condominiums",
}

PERIOD_PATTERNS = (
    re.compile(r"^\s*(\d{4})年第([1-4])四半期\s*$"),
    re.compile(r"^\s*(\d{4})\s*[Qq]([1-4])\s*$"),
)


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _optional_text(value: Any) -> Optional[str]:
    text = _text(value)
    return text or None


def _number(value: Any) -> Optional[float]:
    text = _text(value).replace(",", "")
    if not text:
        return None
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def _integer(value: Any) -> Optional[int]:
    number = _number(value)
    if number is None:
        return None
    return int(number)


def parse_period(value: str) -> Tuple[int, int]:
    """Return a `(year, quarter)` pair for MLIT period strings."""

    for pattern in PERIOD_PATTERNS:
        match = pattern.match(_text(value))
        if match:
            return int(match.group(1)), int(match.group(2))
    raise ValueError("unsupported transaction period: {!r}".format(value))


def parse_walk_minutes(value: Any) -> Optional[int]:
    """Return the lower reported walking-time bound in minutes."""

    text = _text(value).upper().replace(" ", "")
    if not text or text in {"-", "N/A", "NA"}:
        return None

    hour_match = re.match(r"(\d+)H(?:(\d+))?", text)
    if hour_match:
        hours = int(hour_match.group(1))
        minutes = int(hour_match.group(2) or 0)
        return hours * 60 + minutes

    minute_match = re.search(r"\d+", text)
    if not minute_match:
        return None
    return int(minute_match.group(0))


def _building_year(value: Any) -> Optional[int]:
    year = _integer(value)
    if year is None or year < 1800 or year > 2200:
        return None
    return year


def _is_condominium(value: Any) -> bool:
    text = _text(value)
    return text in CONDOMINIUM_TYPES or text.lower() in CONDOMINIUM_TYPES


def normalize_record(raw: Mapping[str, Any]) -> Optional[dict]:
    """Validate one MLIT row and return the site transaction representation."""

    if not _is_condominium(raw.get("Type")):
        return None

    price = _integer(raw.get("TradePrice"))
    area = _number(raw.get("Area"))
    if price is None or area is None or price <= 0 or area <= 0 or area > 1000:
        return None

    try:
        year, quarter = parse_period(_text(raw.get("Period")))
    except ValueError:
        return None

    price_per_sqm = round(price / area)
    if price_per_sqm < 10_000 or price_per_sqm > 20_000_000:
        return None

    built = _building_year(raw.get("BuildingYear"))
    building_age = None
    if built is not None and built <= year:
        building_age = year - built

    return {
        "municipality_code": _text(raw.get("MunicipalityCode")),
        "municipality_ja": _optional_text(raw.get("Municipality")),
        "municipality_en": _optional_text(raw.get("MunicipalityEn")),
        "district_ja": _optional_text(raw.get("DistrictName")),
        "station_ja": _optional_text(raw.get("NearestStation")),
        "walk_minutes": parse_walk_minutes(raw.get("TimeToNearestStation")),
        "price": price,
        "area_sqm": area,
        "price_per_sqm": price_per_sqm,
        "building_year": built,
        "building_age": building_age,
        "year": year,
        "quarter": quarter,
        "period": "{}Q{}".format(year, quarter),
    }
