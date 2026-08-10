# Machi Metrics

Static historical visualizations of existing-condominium transactions across all 47 Japanese prefectures. The interface shows one prefecture at a time and supports quarter, municipality, nearest-station, floor-area, station-walk, and building-age filters.

The committed dataset contains official records from 2005 through 2026 Q1, partitioned by prefecture and year. Prefecture and municipality labels are bilingual where official English municipality metadata is available; the rest of the interface is English.

## Data

Transaction data comes from the [MLIT Real Estate Information Library](https://www.reinfolib.mlit.go.jp/). Only the `中古マンション等` category is retained. This source represents reported existing-condominium transactions; it does not provide a clean, separate new-condominium series.

Station coordinates come from MLIT's [National Land Numerical Information railway data](https://nlftp.mlit.go.jp/ksj/gml/datalist/KsjTmplt-N02-2024.html). Map circles represent the reported nearest station, not a building or transaction address. A station area is hidden when fewer than five filtered records remain.

Prices are nominal Japanese yen and are not adjusted for inflation. The latest period is marked provisional because recent survey data can be revised. Missing station-walk or building-age values are removed only when the corresponding range filter is active.

## Run locally

Python and JavaScript dependencies are limited to the standard runtimes. Leaflet and OpenStreetMap tiles are loaded by the browser.

```bash
python3 -m http.server 8000 --directory site
```

Open `http://localhost:8000/`.

Run all checks with:

```bash
python3 -m unittest discover -s tests -v
node --test tests_js/*.test.mjs
python3 scripts/check_site.py site
```

## Rebuild from official exports

Download the 47 prefecture CSV ZIP exports and bilingual municipality metadata from MLIT, then run:

```bash
python3 scripts/build_data.py \
  --csv /path/to/prefecture-01.zip \
  --csv /path/to/prefecture-02.zip \
  --csv /path/to/the-other-prefecture-exports.zip \
  --municipality-names /path/to/municipalities.json \
  --stations /path/to/N02-24_GML.zip \
  --output site/data
```

The importer routes municipality codes to all 47 prefectures, rejects other property categories, validates prices and areas, then replaces `site/data` only after a complete build succeeds.

To add quarterly exports to an existing historical build, pass `--merge-existing`. Only the prefecture-quarter slices present in the imports are replaced; all other committed periods are preserved.

## Monthly refresh

The Pages workflow runs on pushes to `main`, manual dispatch, and monthly at 03:23 JST on the sixth day. Scheduled and manual runs replace the prior two years through the latest expected MLIT release from the [MLIT API](https://www.reinfolib.mlit.go.jp/help/apiManual/xit001/), using one prefecture request per quarter. These refresh runs require an Actions secret named `MLIT_API_KEY`; a missing key fails the job instead of deploying stale data.

1. Register for an MLIT API key.
2. In the GitHub repository, open **Settings → Secrets and variables → Actions**.
3. Add a repository secret named `MLIT_API_KEY`.

The key is passed only to the refresh process. It is never written into `site/`, workflow artifacts, or logs. If a refresh fails, validation and deployment stop, leaving the previous Pages deployment online.

## GitHub Pages

The workflow in `.github/workflows/pages.yml` tests the pipeline and browser code, validates the static artifact, then deploys `site/` through GitHub Pages. In **Settings → Pages**, select **GitHub Actions** as the source if GitHub does not select it after the first workflow run.
