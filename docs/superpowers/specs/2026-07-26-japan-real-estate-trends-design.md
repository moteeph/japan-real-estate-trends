# Japan Real Estate Trends — Design

## Purpose

Build a static historical-data website for residential real-estate investors. The first release visualizes official condominium transaction data for Tokyo's 23 wards and Osaka City's 24 wards. It helps users investigate price and transaction trends before any investment-ranking or recommendation feature is added.

## Audience and language

The primary audience is real-estate investors. Interface copy is English. Japanese place names appear beside English names, for example `Shinjuku / 新宿区`.

## Scope

The first release covers one active market at a time:

- Tokyo 23 wards / 東京23区
- Osaka City 24 wards / 大阪市24区

The interface does not compare Tokyo and Osaka. Changing the region replaces every metric, chart, map, and ranking.

The source category is existing condominiums (`中古マンション等`). The MLIT source does not provide a distinct new-condominium series, so new condominiums are excluded from this release.

Investment scoring, rent estimates, rental yields, property recommendations, and individual building identification are excluded.

## Data sources

The primary source is the Ministry of Land, Infrastructure, Transport and Tourism (MLIT) Real Estate Information Library.

- XIT001 supplies historical transaction attributes from 2005 Q3 onward.
- XPT001 supplies map points at nearest-station coordinates rather than exact property coordinates.
- The official CSV export may supply nearest-station name and reported walking time. The ingestion adapter accepts those fields when present but the site must remain usable when they are absent.

An MLIT API key is stored only as the GitHub Actions secret `MLIT_API_KEY`. It is never written to the published site or build logs.

## Update flow

A scheduled GitHub Action runs monthly. It checks the source for new or revised quarterly data, validates the response, normalizes records, creates compact publishable files, and deploys the site through GitHub Pages.

The job publishes only when the complete pipeline succeeds. A failed fetch, changed schema, empty response, invalid numeric range, or aggregation invariant failure keeps the previous Pages deployment intact.

The latest quarter is labeled provisional because MLIT states that recent-period counts can change when later survey responses arrive.

## Normalized transaction model

Each normalized transaction has:

- source price category
- region and municipality codes
- English and Japanese municipality names
- district name
- transaction year and quarter
- total transaction price in yen
- floor area in square metres
- calculated price per square metre
- construction year and calculated building age at transaction
- nearest-station name and reported walking time when available
- a map coordinate only when supplied by the official point dataset

Records with missing values remain valid for views that do not require those values. They are excluded only from the affected breakdown, and the interface reports the usable record count.

## Published data

The browser receives compact JSON partitioned by region and year. It contains normalized, anonymized condominium transaction rows needed for interactive filtering and separate station-area map aggregates. Exact property coordinates are never represented.

Small station-area map cells with fewer than five usable transactions are suppressed. Every metric and chart displays the filtered sample count. Median is the default statistic because transaction prices contain large outliers.

## Interface

The page uses the approved investor-brief visual direction: warm paper background, dark green interface surfaces, red data accents, editorial serif headings, and compact sans-serif labels.

The analysis workspace contains:

- a region selector for Tokyo or Osaka
- a ward or station-area selector
- a year/quarter range
- floor-area, walking-time, and building-age ranges
- selected-filter chips and reset control
- median price per square metre, median transaction price, transaction count, and median reported station walk
- a quarterly price-history chart
- a station-area price heatmap for the active region
- price breakdowns by walking time, floor area, and building age
- a ward ranking inside the active region
- visible source, freshness, provisional-period, and methodology notes

Filters update all views together. A missing optional field disables only its related control and visualization.

## Mapping

The heatmap is labeled `Station-area price map`. It must not imply building-level positions. Station-area circles encode filtered median price by color and transaction count by size. Map attribution remains visible.

## Empty, loading, and failure states

The static shell loads before data. A progress state identifies which region partition is being read.

No-result filters show a plain empty state with a reset action. A missing data partition or parse error shows the last successful data date, a reload action, and a methodology link. Charts never render zero as a substitute for missing data.

## Accessibility and responsive behavior

All controls have visible labels and keyboard focus. Charts include a text summary and a data table alternative. Color is not the only signal. The layout collapses to one column below 900 pixels without horizontal page scrolling.

## Verification

Python unit tests cover parsing, normalization, validation, aggregation, missing fields, and privacy thresholds. JavaScript unit tests cover filter state, range matching, medians, quarterly series, rankings, and empty states. Browser checks cover responsive layout, keyboard operation, chart summaries, and production loading from a subpath used by GitHub Pages.

The release is complete when tests pass, the production build contains no key or raw secret, all local data requests resolve under a repository subpath, and the GitHub Pages workflow validates successfully.

