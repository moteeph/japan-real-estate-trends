"""Build deterministic static data partitions for the browser application."""

import json
import os
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path
from statistics import median
from typing import Dict, Iterable, List, Optional, Tuple

from pipeline.prefectures import PREFECTURES, region_for_municipality


SOURCE_URL = "https://www.reinfolib.mlit.go.jp/"

TOKYO_WARDS = {
    "13101": ("Chiyoda", "千代田区"),
    "13102": ("Chuo", "中央区"),
    "13103": ("Minato", "港区"),
    "13104": ("Shinjuku", "新宿区"),
    "13105": ("Bunkyo", "文京区"),
    "13106": ("Taito", "台東区"),
    "13107": ("Sumida", "墨田区"),
    "13108": ("Koto", "江東区"),
    "13109": ("Shinagawa", "品川区"),
    "13110": ("Meguro", "目黒区"),
    "13111": ("Ota", "大田区"),
    "13112": ("Setagaya", "世田谷区"),
    "13113": ("Shibuya", "渋谷区"),
    "13114": ("Nakano", "中野区"),
    "13115": ("Suginami", "杉並区"),
    "13116": ("Toshima", "豊島区"),
    "13117": ("Kita", "北区"),
    "13118": ("Arakawa", "荒川区"),
    "13119": ("Itabashi", "板橋区"),
    "13120": ("Nerima", "練馬区"),
    "13121": ("Adachi", "足立区"),
    "13122": ("Katsushika", "葛飾区"),
    "13123": ("Edogawa", "江戸川区"),
}

OSAKA_WARDS = {
    "27102": ("Miyakojima", "都島区"),
    "27103": ("Fukushima", "福島区"),
    "27104": ("Konohana", "此花区"),
    "27106": ("Nishi", "西区"),
    "27107": ("Minato", "港区"),
    "27108": ("Taisho", "大正区"),
    "27109": ("Tennoji", "天王寺区"),
    "27111": ("Naniwa", "浪速区"),
    "27113": ("Nishiyodogawa", "西淀川区"),
    "27114": ("Higashiyodogawa", "東淀川区"),
    "27115": ("Higashinari", "東成区"),
    "27116": ("Ikuno", "生野区"),
    "27117": ("Asahi", "旭区"),
    "27118": ("Joto", "城東区"),
    "27119": ("Abeno", "阿倍野区"),
    "27120": ("Sumiyoshi", "住吉区"),
    "27121": ("Higashisumiyoshi", "東住吉区"),
    "27122": ("Nishinari", "西成区"),
    "27123": ("Yodogawa", "淀川区"),
    "27124": ("Tsurumi", "鶴見区"),
    "27125": ("Suminoe", "住之江区"),
    "27126": ("Hirano", "平野区"),
    "27127": ("Kita", "北区"),
    "27128": ("Chuo", "中央区"),
}

REGIONS = {
    region: {
        **details,
        "municipalities": (
            TOKYO_WARDS
            if region == "tokyo"
            else OSAKA_WARDS
            if region == "osaka"
            else {}
        ),
    }
    for region, details in PREFECTURES.items()
}

PUBLISHED_FIELDS = (
    "municipality_code",
    "station_ja",
    "walk_minutes",
    "price",
    "area_sqm",
    "price_per_sqm",
    "building_age",
    "period",
)


def _region_for(code: str) -> Optional[str]:
    return region_for_municipality(code)


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True),
        encoding="utf-8",
    )


def _station_points(rows: List[dict]) -> List[dict]:
    groups: Dict[Tuple[str, float, float], List[dict]] = defaultdict(list)
    for row in rows:
        station = row.get("station_ja")
        latitude = row.get("latitude")
        longitude = row.get("longitude")
        if station and latitude is not None and longitude is not None:
            groups[(station, float(latitude), float(longitude))].append(row)

    points = []
    for (station, latitude, longitude), records in groups.items():
        if len(records) < 5:
            continue
        points.append(
            {
                "station_ja": station,
                "latitude": latitude,
                "longitude": longitude,
                "count": len(records),
                "median_price_per_sqm": round(
                    median(row["price_per_sqm"] for row in records)
                ),
            }
        )
    return sorted(points, key=lambda point: point["station_ja"])


def _region_manifest(region: str, rows: List[dict]) -> dict:
    details = REGIONS[region]
    names = {}
    for row in rows:
        code = row["municipality_code"]
        current = names.setdefault(code, {"name_en": None, "name_ja": None})
        if row.get("municipality_en"):
            current["name_en"] = row["municipality_en"]
        if row.get("municipality_ja"):
            current["name_ja"] = row["municipality_ja"]

    municipalities = [
        {
            "code": code,
            "name_en": names[code]["name_en"] or names[code]["name_ja"] or code,
            "name_ja": names[code]["name_ja"] or names[code]["name_en"] or code,
        }
        for code in sorted(names)
    ]
    return {
        "code": details["code"],
        "name_en": details["name_en"],
        "name_ja": details["name_ja"],
        "center": details["center"],
        "zoom": details["zoom"],
        "years": sorted({row["year"] for row in rows}),
        "record_count": len(rows),
        "municipalities": municipalities,
        "has_walk_data": any(row.get("walk_minutes") is not None for row in rows),
        "has_building_age_data": any(
            row.get("building_age") is not None for row in rows
        ),
        "station_points": _station_points(rows),
    }


def _replace_directory(staged: Path, output: Path) -> None:
    backup = output.with_name(output.name + ".previous")
    if backup.exists():
        shutil.rmtree(backup)
    if output.exists():
        os.replace(str(output), str(backup))
    try:
        os.replace(str(staged), str(output))
    except Exception:
        if backup.exists() and not output.exists():
            os.replace(str(backup), str(output))
        raise
    if backup.exists():
        shutil.rmtree(backup)


def build_dataset(
    records: Iterable[dict], output: Path, generated_at: str
) -> dict:
    """Validate, partition, and atomically publish normalized records."""

    supported = []
    for record in records:
        region = _region_for(str(record.get("municipality_code", "")))
        if region is None:
            continue
        row = dict(record)
        row["region"] = region
        supported.append(row)

    if not supported:
        raise ValueError("no supported records to publish")

    supported.sort(
        key=lambda row: (
            row["region"],
            row["year"],
            row["quarter"],
            row["municipality_code"],
            row.get("district_ja") or "",
            row["price"],
        )
    )
    periods = sorted({row["period"] for row in supported})
    by_region: Dict[str, List[dict]] = defaultdict(list)
    for row in supported:
        by_region[row["region"]].append(row)

    manifest = {
        "version": 1,
        "generated_at": generated_at,
        "source": {
            "name": "MLIT Real Estate Information Library",
            "url": SOURCE_URL,
            "category": "Existing condominiums / 中古マンション等",
        },
        "latest_period": periods[-1],
        "provisional_period": periods[-1],
        "record_schema": list(PUBLISHED_FIELDS),
        "regions": {
            region: _region_manifest(region, rows)
            for region, rows in sorted(by_region.items())
        },
    }

    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    staged = Path(
        tempfile.mkdtemp(prefix=destination.name + ".staged-", dir=destination.parent)
    )
    try:
        for region, rows in by_region.items():
            by_year: Dict[int, List[dict]] = defaultdict(list)
            for row in rows:
                by_year[row["year"]].append(
                    [row.get(field) for field in PUBLISHED_FIELDS]
                )
            for year, year_rows in by_year.items():
                _write_json(staged / region / "{}.json".format(year), year_rows)
        _write_json(staged / "manifest.json", manifest)
        _replace_directory(staged, destination)
    except Exception:
        if staged.exists():
            shutil.rmtree(staged)
        raise

    return manifest
