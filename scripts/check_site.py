#!/usr/bin/env python3
"""Validate the static GitHub Pages artifact before deployment."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.prefectures import PREFECTURES


REQUIRED_FILES = (
    "index.html",
    "leaflet.css",
    "styles.css",
    "js/app.js",
    "js/analytics.js",
    "js/charts.js",
    "js/data.js",
    "js/map.js",
    "js/properties.js",
    "data/manifest.json",
)
TEXT_SUFFIXES = {".html", ".css", ".js", ".json"}
ROOT_RELATIVE_ASSET = re.compile(
    r"""(?:src|href)\s*=\s*["']/|(?:fetch|import)\s*\(\s*["']/"""
)
LINK_TAG = re.compile(r"<link\b[^>]*>", re.IGNORECASE)
STYLESHEET_REL = re.compile(
    r"""\brel\s*=\s*["'][^"']*\bstylesheet\b[^"']*["']""",
    re.IGNORECASE,
)
EXTERNAL_HREF = re.compile(
    r"""\bhref\s*=\s*["']https?://""",
    re.IGNORECASE,
)


def _read_json(path, errors):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        errors.append("{} is not valid UTF-8 JSON: {}".format(path, error))
        return None


def check_site(site):
    """Return validation errors for a generated site directory."""

    root = Path(site)
    errors = []
    for relative in REQUIRED_FILES:
        if not (root / relative).is_file():
            errors.append("missing required file: {}".format(relative))

    manifest_path = root / "data" / "manifest.json"
    manifest = _read_json(manifest_path, errors) if manifest_path.is_file() else None
    if isinstance(manifest, dict):
        schema = manifest.get("record_schema")
        regions = manifest.get("regions")
        if not isinstance(schema, list) or not schema:
            errors.append("manifest record_schema must be a non-empty array")
        if not isinstance(regions, dict):
            errors.append("manifest regions must be an object")
        else:
            for required_region in PREFECTURES:
                if required_region not in regions:
                    errors.append("manifest is missing region: {}".format(required_region))
            for region, details in regions.items():
                years = details.get("years", []) if isinstance(details, dict) else []
                total = 0
                for year in years:
                    relative = "{}/{}.json".format(region, year)
                    partition_path = root / "data" / relative
                    if not partition_path.is_file():
                        errors.append("missing data partition: {}".format(relative))
                        continue
                    rows = _read_json(partition_path, errors)
                    if not isinstance(rows, list):
                        errors.append("{} must contain an array".format(relative))
                        continue
                    total += len(rows)
                    if isinstance(schema, list) and any(
                        not isinstance(row, list) or len(row) != len(schema)
                        for row in rows
                    ):
                        errors.append("{} contains a row that does not match record_schema".format(relative))
                if isinstance(details, dict) and total != details.get("record_count"):
                    errors.append(
                        "{} record_count is {}, partitions contain {}".format(
                            region, details.get("record_count"), total
                        )
                    )

    if root.exists():
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix not in TEXT_SUFFIXES:
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                errors.append("{} is not UTF-8 text".format(path.relative_to(root)))
                continue
            if "MLIT_API_KEY" in content:
                errors.append(
                    "{} publishes the secret name MLIT_API_KEY".format(
                        path.relative_to(root)
                    )
                )
            if path.suffix in {".html", ".js"} and ROOT_RELATIVE_ASSET.search(content):
                errors.append(
                    "{} contains a root-relative asset URL".format(
                        path.relative_to(root)
                    )
                )
            if path.suffix == ".html" and any(
                STYLESHEET_REL.search(tag) and EXTERNAL_HREF.search(tag)
                for tag in LINK_TAG.findall(content)
            ):
                errors.append(
                    "{} contains an external stylesheet dependency".format(
                        path.relative_to(root)
                    )
                )
    return errors


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    if len(arguments) != 1:
        print("usage: check_site.py SITE_DIRECTORY", file=sys.stderr)
        return 2
    errors = check_site(Path(arguments[0]))
    if errors:
        for error in errors:
            print("ERROR: {}".format(error), file=sys.stderr)
        return 1
    print("site artifact is valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
