# All-Prefecture Data Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish existing-condominium history for all 47 prefectures with isolated filters, maps, and scheduled refreshes.

**Architecture:** Add a prefecture catalog used by the importer and station parser. Route records by municipality-code prefix, publish yearly prefecture partitions, and use MLIT prefecture-level API calls for recent refreshes. Keep the static browser data contract unchanged except for nationwide region metadata.

**Tech Stack:** Python 3.12 standard library, JavaScript ES modules, Node test runner, Leaflet, GitHub Pages.

## Global Constraints

- The site remains static and serverless.
- All charts display one prefecture at a time.
- Prefecture labels are bilingual.
- Existing-condominium transactions remain the only property category.
- Groups below five filtered transactions remain hidden.
- Data publication remains atomic.

---

### Task 1: Prefecture catalog and routing

**Files:**
- Create: `pipeline/prefectures.py`
- Modify: `pipeline/build.py`
- Test: `tests/test_build.py`

**Interfaces:**
- Produces: `PREFECTURES`, `PREFECTURE_BY_CODE`, and `region_for_municipality(code)`.
- Consumes: five-digit MLIT municipality codes.

- [ ] Write tests asserting 47 unique codes and routing representative codes from Hokkaido, Tokyo, Osaka, and Okinawa.
- [ ] Run `python3 -m unittest tests.test_build -v` and confirm the new tests fail.
- [ ] Add bilingual prefecture metadata, centers, zoom levels, bounds, and code-prefix routing.
- [ ] Replace ward-only routing in `build_dataset`.
- [ ] Run `python3 -m unittest tests.test_build -v` and confirm it passes.

### Task 2: Dynamic municipality metadata

**Files:**
- Modify: `pipeline/build.py`
- Modify: `pipeline/models.py`
- Modify: `scripts/build_data.py`
- Test: `tests/test_build.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `municipality_ja` and optional `municipality_en` on normalized rows.
- Produces: manifest municipality objects with `code`, `name_en`, and `name_ja`.

- [ ] Write tests for bilingual labels, Japanese fallback, and preservation through incremental refresh.
- [ ] Run the targeted tests and confirm failures.
- [ ] Derive municipality metadata from rows instead of hard-coded ward dictionaries.
- [ ] Restore labels from the existing manifest in `_existing_records`.
- [ ] Add `--municipality-names` support for official bilingual metadata during CSV backfills.
- [ ] Run the targeted tests and confirm passes.

### Task 3: Prefecture-level API refresh

**Files:**
- Modify: `pipeline/mlit.py`
- Modify: `scripts/build_data.py`
- Test: `tests/test_mlit.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Changes: `fetch_transactions(api_key, year, quarter, *, city=None, area=None, open_url=urlopen, sleep=time.sleep)`.
- Produces: one XIT001 request using exactly one geographic scope.

- [ ] Write tests for the `area=01` query and rejection when both or neither geographic scopes are supplied.
- [ ] Run the targeted tests and confirm failures.
- [ ] Add prefecture scope validation and query encoding.
- [ ] Change recent refresh loops to the 47 official prefecture codes.
- [ ] Run the targeted tests and confirm passes.

### Task 4: Nationwide station coordinates

**Files:**
- Modify: `pipeline/stations.py`
- Modify: `scripts/build_data.py`
- Test: `tests/test_stations.py`

**Interfaces:**
- Produces: `read_station_coordinates_by_region(path, bounds_by_region)`.
- Consumes: the N02 station GeoJSON archive and prefecture bounds.

- [ ] Write a two-prefecture fixture test proving stations are assigned to the correct region and ambiguous duplicates are omitted.
- [ ] Run `python3 -m unittest tests.test_stations -v` and confirm failure.
- [ ] Parse the archive once, group centroids by prefecture and station name, and apply the one-kilometre ambiguity rule.
- [ ] Attach coordinates to records per prefecture.
- [ ] Run the station tests and confirm passes.

### Task 5: Interface and artifact validation

**Files:**
- Modify: `site/index.html`
- Modify: `scripts/check_site.py`
- Modify: `tests/test_check_site.py`
- Modify: `README.md`

**Interfaces:**
- Consumes: manifests containing all 47 prefectures.
- Produces: a nationwide selector and validation errors for missing official prefecture codes.

- [ ] Write a site-check test where one prefecture is missing and confirm it fails for the expected reason.
- [ ] Run the site-check tests and confirm failure.
- [ ] Validate all 47 prefectures and their partitions.
- [ ] Replace two-city introductory copy with nationwide copy.
- [ ] Document nationwide backfill and refresh behavior.
- [ ] Run site-check tests and confirm passes.

### Task 6: Historical data backfill

**Files:**
- Replace: `site/data/manifest.json`
- Replace: `site/data/<prefecture>/<year>.json`

**Interfaces:**
- Consumes: official MLIT prefecture CSV ZIPs, bilingual municipality metadata, and N02 station geometry.
- Produces: complete static partitions from 2005 Q3 through 2025 Q4.

- [ ] Download all 47 prefecture CSV exports from the official MLIT download service.
- [ ] Fetch official Japanese and English municipality lists and create a temporary name map.
- [ ] Download the N02 railway archive.
- [ ] Run `scripts/build_data.py` with all exports, the name map, and station geometry.
- [ ] Confirm 47 manifest regions, nonzero record counts, expected years, and partition sizes below 100 MB.

### Task 7: Full verification and deployment

**Files:**
- Modify only files required by failures found during verification.

**Interfaces:**
- Produces: a deployed GitHub Pages artifact and a clean repository.

- [ ] Run `python3 -m unittest discover -s tests -v`.
- [ ] Run `node --test tests_js/*.test.mjs`.
- [ ] Run `python3 scripts/check_site.py site` and `git diff --check`.
- [ ] Serve `site/` locally and verify Hokkaido, Tokyo, Osaka, and Okinawa in the browser.
- [ ] Commit, push `main`, and wait for the Pages workflow.
- [ ] Verify the production selector, data counts, charts, and maps.
