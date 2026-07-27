"""Input adapters for the MLIT Real Estate Information Library."""

import csv
import gzip
import io
import json
import time
import zipfile
from pathlib import Path
from typing import Callable, Dict, Iterator, List, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


API_URL = "https://www.reinfolib.mlit.go.jp/ex-api/external/XIT001"

HEADER_ALIASES = {
    "種類": "Type",
    "市区町村コード": "MunicipalityCode",
    "都道府県名": "Prefecture",
    "市区町村名": "Municipality",
    "地区名": "DistrictName",
    "最寄駅：名称": "NearestStation",
    "最寄駅:名称": "NearestStation",
    "最寄駅：距離（分）": "TimeToNearestStation",
    "最寄駅:距離（分）": "TimeToNearestStation",
    "取引価格（総額）": "TradePrice",
    "面積（㎡）": "Area",
    "建築年": "BuildingYear",
    "取引時点": "Period",
    "取引時期": "Period",
}


def _decode_csv(content: bytes) -> str:
    for encoding in ("utf-8-sig", "cp932"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("CSV must be UTF-8 or CP932")


def _canonical_row(row: Dict[str, Optional[str]]) -> Dict[str, str]:
    canonical = {}
    for key, value in row.items():
        if key is None:
            continue
        canonical[HEADER_ALIASES.get(key.strip(), key.strip())] = (
            value.strip() if value else ""
        )
    return canonical


def _rows_from_bytes(content: bytes) -> Iterator[Dict[str, str]]:
    reader = csv.DictReader(io.StringIO(_decode_csv(content)))
    if not reader.fieldnames:
        raise ValueError("CSV has no header")
    for row in reader:
        yield _canonical_row(row)


def read_csv_records(path: Path) -> Iterator[Dict[str, str]]:
    """Yield canonical MLIT records from an official CSV or ZIP export."""

    source = Path(path)
    if source.suffix.lower() == ".zip":
        with zipfile.ZipFile(source) as archive:
            names = sorted(
                name for name in archive.namelist() if name.lower().endswith(".csv")
            )
            if not names:
                raise ValueError("ZIP contains no CSV files")
            for name in names:
                yield from _rows_from_bytes(archive.read(name))
        return

    yield from _rows_from_bytes(source.read_bytes())


def _temporary_error(error: Exception) -> bool:
    if isinstance(error, URLError):
        return True
    if isinstance(error, HTTPError):
        return error.code == 429 or 500 <= error.code < 600
    return False


def fetch_transactions(
    api_key: str,
    year: int,
    quarter: int,
    city: Optional[str] = None,
    *,
    area: Optional[str] = None,
    open_url: Callable = urlopen,
    sleep: Callable[[float], None] = time.sleep,
) -> List[dict]:
    """Fetch one municipality- or prefecture-quarter from the MLIT API."""

    if not api_key:
        raise ValueError("MLIT_API_KEY is required")
    if year < 2005 or quarter not in {1, 2, 3, 4}:
        raise ValueError("invalid transaction period")
    if bool(city) == bool(area):
        raise ValueError("exactly one of city or area is required")
    if city and (len(city) != 5 or not city.isdigit()):
        raise ValueError("city must be a five-digit municipality code")
    if area and (len(area) != 2 or not area.isdigit()):
        raise ValueError("area must be a two-digit prefecture code")

    parameters = {
        "year": year,
        "quarter": quarter,
        "priceClassification": "01",
        "language": "ja",
    }
    parameters["city" if city else "area"] = city or area
    query = urlencode(parameters)
    request = Request(
        "{}?{}".format(API_URL, query),
        headers={
            "Ocp-Apim-Subscription-Key": api_key,
            "Accept-Encoding": "gzip",
        },
    )

    response = None
    for attempt in range(3):
        try:
            response = open_url(request, timeout=60)
            break
        except (HTTPError, URLError) as error:
            if attempt == 2 or not _temporary_error(error):
                raise
            sleep(2**attempt)

    if response is None:
        raise RuntimeError("MLIT request did not return a response")

    with response:
        body = response.read()
        if response.headers.get("Content-Encoding", "").lower() == "gzip":
            body = gzip.decompress(body)

    payload = json.loads(body.decode("utf-8"))
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise ValueError("MLIT response is missing a data array")
    return rows
