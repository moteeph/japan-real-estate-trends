"""Read official MLIT railway station geometry for map aggregation."""

import json
import math
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, List


BOUNDS = {
    "tokyo": {
        "latitude": (35.50, 35.90),
        "longitude": (139.55, 139.95),
    },
    "osaka": {
        "latitude": (34.55, 34.80),
        "longitude": (135.35, 135.65),
    },
}


def _coordinates(geometry):
    if not geometry:
        return []
    if geometry.get("type") == "LineString":
        return geometry.get("coordinates", [])
    if geometry.get("type") == "MultiLineString":
        return [
            coordinate
            for line in geometry.get("coordinates", [])
            for coordinate in line
        ]
    return []


def _inside(region, longitude, latitude):
    bounds = BOUNDS[region]
    return (
        bounds["longitude"][0] <= longitude <= bounds["longitude"][1]
        and bounds["latitude"][0] <= latitude <= bounds["latitude"][1]
    )


def _centre(coordinates):
    return {
        "latitude": sum(point[1] for point in coordinates) / len(coordinates),
        "longitude": sum(point[0] for point in coordinates) / len(coordinates),
    }


def _distance(left, right):
    latitude = (left["latitude"] + right["latitude"]) / 2
    lon_scale = math.cos(math.radians(latitude))
    return math.hypot(
        (left["latitude"] - right["latitude"]) * 111,
        (left["longitude"] - right["longitude"]) * 111 * lon_scale,
    )


def read_station_coordinates(path: Path, region: str) -> Dict[str, dict]:
    """Return unambiguous station-name centroids inside a target city."""

    if region not in BOUNDS:
        raise ValueError("unsupported station region: {}".format(region))
    with zipfile.ZipFile(Path(path)) as archive:
        candidates = sorted(
            name
            for name in archive.namelist()
            if name.endswith("_Station.geojson")
        )
        if not candidates:
            raise ValueError("station ZIP contains no Station GeoJSON")
        payload = json.loads(archive.read(candidates[0]).decode("utf-8"))

    grouped = defaultdict(list)
    for feature in payload.get("features", []):
        properties = feature.get("properties") or {}
        name = str(properties.get("N02_005") or "").strip()
        group = str(properties.get("N02_005g") or "").strip()
        points = _coordinates(feature.get("geometry"))
        inside = [
            point
            for point in points
            if len(point) >= 2 and _inside(region, point[0], point[1])
        ]
        if name and group and inside:
            grouped[(name, group)].extend(inside)

    by_name = defaultdict(list)
    for (name, _group), points in grouped.items():
        by_name[name].append(_centre(points))

    stations = {}
    for name, centres in by_name.items():
        if len(centres) > 1:
            anchor = centres[0]
            if any(_distance(anchor, candidate) > 1 for candidate in centres[1:]):
                continue
        stations[name] = {
            "latitude": round(
                sum(item["latitude"] for item in centres) / len(centres), 6
            ),
            "longitude": round(
                sum(item["longitude"] for item in centres) / len(centres), 6
            ),
        }
    return stations


def attach_station_coordinates(
    records: Iterable[dict], stations: Dict[str, dict]
) -> List[dict]:
    """Copy records and attach a station centroid when its name is known."""

    attached = []
    for record in records:
        row = dict(record)
        station = stations.get(row.get("station_ja"))
        if station:
            row.update(station)
        attached.append(row)
    return attached
