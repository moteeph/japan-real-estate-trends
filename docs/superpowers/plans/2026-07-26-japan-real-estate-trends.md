# Japan Real Estate Trends Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and publish a static GitHub Pages explorer for historical MLIT existing-condominium transactions in Tokyo's 23 wards and Osaka City's 24 wards.

**Architecture:** A Python standard-library pipeline accepts MLIT JSON or CSV, normalizes and validates records, and writes compact region/year JSON partitions. A dependency-free JavaScript application loads one region at a time and derives filtered metrics, series, breakdowns, rankings, and station-area map points in the browser. GitHub Actions tests, refreshes with a repository secret when available, and deploys the `site/` directory through GitHub Pages.

**Tech Stack:** Python 3.12 standard library, vanilla ES modules, SVG charts, Leaflet 1.9.4, Node.js 22 built-in test runner, GitHub Actions, GitHub Pages.

## Global Constraints

- Interface copy is English; location names are bilingual.
- Show only one active market at a time and never render a Tokyo-versus-Osaka comparison.
- Source category is MLIT `中古マンション等` only.
- Never expose `MLIT_API_KEY` in generated files or logs.
- Suppress station-area map cells with fewer than five transactions.
- Use median as the default statistic and display sample counts.
- Treat the latest quarter as provisional.
- All asset and data URLs must work beneath a GitHub Pages repository subpath.
- A failed refresh must not replace the last valid deployment.

---

## File map

- `pipeline/models.py`: normalized record shape and parsing helpers.
- `pipeline/mlit.py`: authenticated MLIT API client and CSV reader.
- `pipeline/build.py`: validation, partitioning, metadata, and atomic output.
- `scripts/build_data.py`: command-line entry point.
- `tests/fixtures/`: small MLIT-shaped JSON and CSV inputs.
- `tests/test_models.py`, `tests/test_mlit.py`, `tests/test_build.py`: pipeline tests.
- `site/index.html`: semantic application shell and accessible fallbacks.
- `site/styles.css`: complete visual system and responsive layout.
- `site/js/data.js`: partition loader and cache.
- `site/js/analytics.js`: pure filters and statistics.
- `site/js/charts.js`: accessible SVG charts and table alternatives.
- `site/js/map.js`: Leaflet station-area bubble layer.
- `site/js/app.js`: state, controls, rendering, and errors.
- `tests_js/analytics.test.mjs`, `tests_js/data.test.mjs`: Node unit tests.
- `site/data/`: committed normalized data and manifest.
- `.github/workflows/pages.yml`: test, optional refresh, artifact upload, and Pages deployment.
- `README.md`: source, local use, API key, refresh, and deployment instructions.

### Task 1: Normalized transaction parser

**Files:**
- Create: `pipeline/__init__.py`
- Create: `pipeline/models.py`
- Create: `tests/__init__.py`
- Create: `tests/fixtures/mlit_transactions.json`
- Create: `tests/test_models.py`

**Interfaces:**
- Consumes: MLIT mapping fields such as `Type`, `MunicipalityCode`, `TradePrice`, `Area`, `BuildingYear`, and `Period`.
- Produces: `normalize_record(raw: Mapping[str, Any]) -> dict[str, Any] | None` and `parse_period(value: str) -> tuple[int, int]`.

- [ ] **Step 1: Write parser tests**

```python
def test_normalizes_existing_condominium():
    record = normalize_record({
        "Type": "中古マンション等", "MunicipalityCode": "13101",
        "Municipality": "千代田区", "TradePrice": "60000000",
        "Area": "50", "BuildingYear": "2005年", "Period": "2024年第2四半期",
        "NearestStation": "神田", "TimeToNearestStation": "8"
    })
    assert record["price_per_sqm"] == 1_200_000
    assert record["building_age"] == 19
    assert record["period"] == "2024Q2"

def test_rejects_non_condominium():
    assert normalize_record({"Type": "宅地(土地)"}) is None
```

- [ ] **Step 2: Run the tests and verify failure**

Run: `python3 -m unittest tests.test_models -v`
Expected: import failure for `pipeline.models`.

- [ ] **Step 3: Implement strict parsing**

Implement `parse_int`, `parse_year`, `parse_walk_minutes`, `parse_period`, and `normalize_record`. Accept Japanese and English MLIT field aliases. Reject non-condominiums, missing price/area/period, non-positive price/area, area above 1000 m², and price per m² outside ¥10,000–¥20,000,000.

- [ ] **Step 4: Run parser tests**

Run: `python3 -m unittest tests.test_models -v`
Expected: all tests pass.

- [ ] **Step 5: Commit**

```bash
git add pipeline tests
git commit -m "feat: normalize MLIT condominium records"
```

### Task 2: MLIT acquisition adapters

**Files:**
- Create: `pipeline/mlit.py`
- Create: `tests/fixtures/mlit_transactions.csv`
- Create: `tests/test_mlit.py`

**Interfaces:**
- Consumes: `MLIT_API_KEY`, a year, quarter, and municipality code; or a local official CSV/ZIP.
- Produces: `fetch_transactions(api_key: str, year: int, quarter: int, city: str) -> list[dict]` and `read_csv_records(path: Path) -> Iterator[dict]`.

- [ ] **Step 1: Write adapter tests**

```python
def test_reads_cp932_csv_aliases():
    rows = list(read_csv_records(FIXTURES / "mlit_transactions.csv"))
    assert rows[0]["MunicipalityCode"] == "13101"
    assert rows[0]["NearestStation"] == "神田"

def test_missing_api_key_is_rejected():
    with self.assertRaisesRegex(ValueError, "MLIT_API_KEY"):
        fetch_transactions("", 2025, 1, "13101")
```

- [ ] **Step 2: Run adapter tests and verify failure**

Run: `python3 -m unittest tests.test_mlit -v`
Expected: import failure for `pipeline.mlit`.

- [ ] **Step 3: Implement API and CSV readers**

Use `urllib.request` with `Ocp-Apim-Subscription-Key`, gzip decoding, a 60-second timeout, three bounded retries for 429/5xx responses, and no logging of request headers. Detect ZIP, UTF-8 BOM, and CP932 CSV inputs. Map Japanese CSV headers to the canonical MLIT names used by `normalize_record`.

- [ ] **Step 4: Run adapter tests**

Run: `python3 -m unittest tests.test_mlit -v`
Expected: all tests pass.

- [ ] **Step 5: Commit**

```bash
git add pipeline/mlit.py tests
git commit -m "feat: add MLIT API and CSV adapters"
```

### Task 3: Validated static data builder

**Files:**
- Create: `pipeline/build.py`
- Create: `scripts/build_data.py`
- Create: `tests/test_build.py`
- Create: `site/data/.gitkeep`

**Interfaces:**
- Consumes: an iterable of normalized records and a destination path.
- Produces: `build_dataset(records: Iterable[dict], output: Path, generated_at: str) -> dict` plus `site/data/manifest.json` and `site/data/{region}/{year}.json`.

- [ ] **Step 1: Write builder tests**

```python
def test_partitions_and_manifest(tmp_path):
    manifest = build_dataset(SAMPLE_RECORDS, tmp_path, "2026-07-26T00:00:00Z")
    assert manifest["regions"]["tokyo"]["years"] == [2024]
    rows = json.loads((tmp_path / "tokyo/2024.json").read_text())
    assert rows[0]["period"] == "2024Q2"

def test_station_cells_below_five_are_suppressed(tmp_path):
    manifest = build_dataset(SAMPLE_RECORDS[:4], tmp_path, "2026-07-26T00:00:00Z")
    assert manifest["regions"]["tokyo"]["station_points"] == []
```

- [ ] **Step 2: Run builder tests and verify failure**

Run: `python3 -m unittest tests.test_build -v`
Expected: import failure for `pipeline.build`.

- [ ] **Step 3: Implement validation and atomic output**

Map Tokyo codes `13101`–`13123` to `tokyo` and Osaka City codes beginning `271` to `osaka`, with an explicit 24-ward allowlist. Sort records deterministically, write compact JSON to a temporary sibling directory, validate counts and partitions, then replace the destination only after success. Include bilingual ward metadata, available ranges, record counts, latest period, provisional period, source URL, and generated timestamp.

- [ ] **Step 4: Run pipeline tests**

Run: `python3 -m unittest discover -s tests -v`
Expected: all tests pass.

- [ ] **Step 5: Commit**

```bash
git add pipeline scripts tests site/data
git commit -m "feat: build validated static data partitions"
```

### Task 4: Browser analytics engine

**Files:**
- Create: `site/js/analytics.js`
- Create: `site/js/data.js`
- Create: `tests_js/analytics.test.mjs`
- Create: `tests_js/data.test.mjs`
- Create: `package.json`

**Interfaces:**
- Consumes: manifest plus region/year record arrays and filter state.
- Produces: `filterRows`, `median`, `summarize`, `quarterlySeries`, `bucketSeries`, `wardRanking`, `resolveDataUrl`, and `loadRegion`.

- [ ] **Step 1: Write analytics tests**

```javascript
test("filters one region by period, area, walk, and age", () => {
  const rows = filterRows(FIXTURE, {
    periodStart: "2020Q1", periodEnd: "2024Q4",
    areaMin: 25, areaMax: 70, walkMin: 0, walkMax: 15,
    ageMin: 0, ageMax: 30, municipality: "all"
  });
  assert.equal(rows.length, 2);
});

test("resolves data beneath a repository subpath", () => {
  assert.equal(resolveDataUrl("/owner/repo/", "data/manifest.json"),
    "/owner/repo/data/manifest.json");
});
```

- [ ] **Step 2: Run JavaScript tests and verify failure**

Run: `node --test tests_js/*.test.mjs`
Expected: module-not-found failures.

- [ ] **Step 3: Implement pure analytics and loader**

Treat missing optional values as unavailable rather than zero. Generate complete quarter sequences with `null` gaps. Return sample counts with every summary. Cache loaded year partitions and abort stale region loads with `AbortController`.

- [ ] **Step 4: Run JavaScript tests**

Run: `node --test tests_js/*.test.mjs`
Expected: all tests pass.

- [ ] **Step 5: Commit**

```bash
git add site/js/analytics.js site/js/data.js tests_js package.json
git commit -m "feat: add browser analytics engine"
```

### Task 5: Responsive historical visualization interface

**Files:**
- Create: `site/index.html`
- Create: `site/styles.css`
- Create: `site/js/charts.js`
- Create: `site/js/map.js`
- Create: `site/js/app.js`
- Create: `site/404.html`

**Interfaces:**
- Consumes: analytics functions and loaded region records.
- Produces: a complete single-page explorer with URL-backed filter state.

- [ ] **Step 1: Add DOM contract tests**

Extend `tests_js/data.test.mjs` to read `site/index.html` and assert required IDs: `region-select`, `municipality-select`, `period-start`, `period-end`, `area-range`, `walk-range`, `age-range`, `price-history`, `station-map`, `ward-ranking`, `status`, and `methodology`.

- [ ] **Step 2: Run tests and verify failure**

Run: `node --test tests_js/*.test.mjs`
Expected: missing `site/index.html` or required IDs.

- [ ] **Step 3: Build the approved interface**

Implement semantic controls, metrics, SVG line and bar charts, table alternatives, empty/error/loading states, and a single active-region heading. Use CSS custom properties for the approved paper/green/red palette. Use Leaflet only for the active station-area map and show attribution. Hide the walk filter and its chart when source partitions contain no walk values. Preserve filters in `URLSearchParams`.

- [ ] **Step 4: Run tests and local smoke check**

Run: `node --test tests_js/*.test.mjs`
Run: `python3 -m http.server 8000 --directory site`
Expected: tests pass and `/`, `/js/app.js`, and `/data/manifest.json` return HTTP 200.

- [ ] **Step 5: Commit**

```bash
git add site tests_js
git commit -m "feat: build historical real estate visualizations"
```

### Task 6: Real data seed and GitHub Pages automation

**Files:**
- Create: `.github/workflows/pages.yml`
- Create: `README.md`
- Modify: `site/data/manifest.json`
- Create: `site/data/tokyo/*.json`
- Create: `site/data/osaka/*.json`

**Interfaces:**
- Consumes: official MLIT CSV for the initial seed or `MLIT_API_KEY` for scheduled refreshes.
- Produces: tested Pages artifact and repeatable refresh instructions.

- [ ] **Step 1: Import the official seed**

Run:

```bash
python3 scripts/build_data.py --csv data/source/mlit-transactions.zip --output site/data
```

Expected: manifest lists both regions, real record counts, source attribution, and no station map cells below five records.

- [ ] **Step 2: Add the workflow**

Use `actions/checkout@v6`, `actions/setup-python@v6`, `actions/configure-pages@v5`, `actions/upload-pages-artifact@v4`, and `actions/deploy-pages@v4`. Run tests before upload. On the monthly schedule, run `scripts/build_data.py --api-key-env MLIT_API_KEY` only when the secret is present; on refresh failure, fail before artifact upload.

- [ ] **Step 3: Document operation**

Document local serving, test commands, MLIT API registration, the exact `MLIT_API_KEY` secret name, Pages source selection (`GitHub Actions`), data limitations, provisional quarters, and station-area geography.

- [ ] **Step 4: Verify the production artifact**

Run:

```bash
python3 -m unittest discover -s tests -v
node --test tests_js/*.test.mjs
python3 scripts/check_site.py site
git grep -n "MLIT_API_KEY" -- site
```

Expected: tests and site check pass; the grep returns no published secret references.

- [ ] **Step 5: Commit**

```bash
git add .github README.md site/data scripts/check_site.py
git commit -m "ci: refresh data and deploy GitHub Pages"
```

### Task 7: Final review and release preparation

**Files:**
- Modify only files implicated by review findings.

**Interfaces:**
- Consumes: the complete repository.
- Produces: a clean, tested main branch ready to push.

- [ ] **Step 1: Run all verification**

Run:

```bash
python3 -m unittest discover -s tests -v
node --test tests_js/*.test.mjs
python3 scripts/check_site.py site
git diff --check
git status --short
```

Expected: all tests pass, site check passes, no whitespace errors, and only intentional changes remain.

- [ ] **Step 2: Review against the design**

Confirm: one region at a time, bilingual locations, existing condominiums only, sample counts, provisional label, no exact-property map claim, mobile layout, keyboard focus, subpath-safe URLs, and no secret in `site/`.

- [ ] **Step 3: Implement review findings**

Make only changes required by Step 2, add a regression test for each behavior change, and rerun Step 1.

- [ ] **Step 4: Commit final corrections**

```bash
git add .
git commit -m "fix: complete release verification"
```
