# Machi Metrics

Static historical visualizations of existing-condominium transactions in Tokyo's 23 wards and Osaka City's 24 wards. The interface shows one market at a time and supports quarter, ward, nearest-station, floor-area, station-walk, and building-age filters.

The committed dataset contains 311,684 official records from 2005 through 2025. Tokyo contains 248,615 records and Osaka contains 63,069 records. Location labels are bilingual; the rest of the interface is English.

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

Download the Tokyo and Osaka prefecture CSV ZIP exports from MLIT, then run:

```bash
python3 scripts/build_data.py \
  --csv /path/to/tokyo.zip \
  --csv /path/to/osaka.zip \
  --stations /path/to/N02-24_GML.zip \
  --output site/data
```

The importer keeps Tokyo's 23 ward codes and Osaka City's 24 ward codes, rejects other property categories, validates prices and areas, then replaces `site/data` only after a complete build succeeds.

## Monthly refresh

The Pages workflow runs on pushes to `main`, manual dispatch, and monthly at 03:23 JST on the sixth day. Scheduled and manual runs replace the prior two years from the [MLIT API](https://www.reinfolib.mlit.go.jp/help/apiManual/xit001/) when the repository has an Actions secret named `MLIT_API_KEY`.

1. Register for an MLIT API key.
2. In the GitHub repository, open **Settings → Secrets and variables → Actions**.
3. Add a repository secret named `MLIT_API_KEY`.

The key is passed only to the refresh process. It is never written into `site/`, workflow artifacts, or logs. If a refresh fails, validation and deployment stop, leaving the previous Pages deployment online.

## GitHub Pages

The workflow in `.github/workflows/pages.yml` tests the pipeline and browser code, validates the static artifact, then deploys `site/` through GitHub Pages. In **Settings → Pages**, select **GitHub Actions** as the source if GitHub does not select it after the first workflow run.
