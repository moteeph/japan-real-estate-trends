# All-Prefecture Data Design

## Goal

Extend the existing-condominium dashboard from two city markets to all 47 Japanese prefectures while keeping each selected prefecture independent.

## Data model

Each prefecture is a region identified by a stable lowercase slug and the official two-digit prefecture code. Region metadata contains bilingual names, map center, map zoom, geographic bounds, available years, municipalities, record counts, and station aggregates.

Transaction rows remain partitioned by `prefecture/year`. The browser loads only the selected prefecture’s yearly files. Municipality, station, date, area, walk, and building-age filters continue to operate on the active prefecture.

## Import and refresh

Historical data comes from MLIT prefecture CSV exports from 2005 Q3 through the latest published quarter. The importer keeps `中古マンション等`, validates the existing fields, assigns records by the first two digits of the municipality code, and publishes the result atomically.

Scheduled refreshes use the authenticated XIT001 API with the `area` prefecture parameter. This limits recent refreshes to 47 requests per quarter instead of one request per municipality. Existing older partitions and bilingual municipality labels are retained.

## Municipality labels

The historical backfill accepts an optional official bilingual municipality-name file. Names already stored in the manifest are restored during incremental refreshes. If an English label is unavailable for a newly observed code, the Japanese label is used until the next metadata backfill.

## Station map

The N02 railway archive is parsed once. Station centroids are selected inside each prefecture’s configured bounds. Ambiguous duplicate station names more than one kilometre apart are omitted, matching the current privacy and accuracy rule.

## Interface

The region control lists all prefectures in official code order with English and Japanese labels. Tokyo and Osaka now represent their complete prefectures. The page introduction refers to nationwide coverage. All charts still show one prefecture at a time.

## Validation

Tests cover 47-prefecture metadata, municipality-code routing, prefecture-level API queries, bilingual manifest labels, nationwide station assignment, partition isolation, and complete static artifacts. Browser checks cover prefecture selection, URL state, charts, and map rendering.

## Deployment limits

No runtime server or database is added. Data stays as compact JSON on GitHub Pages. Each partition remains below GitHub’s 100 MB per-file limit, and total artifact size is checked before deployment.
