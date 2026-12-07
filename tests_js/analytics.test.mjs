import test from "node:test";
import assert from "node:assert/strict";

import {
  DEFAULT_FILTER_RANGES,
  bucketSeries,
  filterRows,
  median,
  numericExtent,
  parseFilterNumber,
  quarterlySeries,
  stationAggregates,
  summarize,
  wardRanking,
} from "../site/js/analytics.js";


const ROWS = [
  {
    municipality_code: "13101",
    station_ja: "神田",
    period: "2023Q4",
    year: 2023,
    quarter: 4,
    price: 40_000_000,
    price_per_sqm: 800_000,
    area_sqm: 50,
    walk_minutes: 5,
    building_age: 18,
  },
  {
    municipality_code: "13101",
    station_ja: "神田",
    period: "2024Q2",
    year: 2024,
    quarter: 2,
    price: 60_000_000,
    price_per_sqm: 1_200_000,
    area_sqm: 50,
    walk_minutes: 8,
    building_age: 19,
  },
  {
    municipality_code: "13103",
    station_ja: "品川",
    period: "2024Q2",
    year: 2024,
    quarter: 2,
    price: 84_000_000,
    price_per_sqm: 1_400_000,
    area_sqm: 60,
    walk_minutes: 18,
    building_age: 31,
  },
];

const DEFAULT_FILTERS = {
  periodStart: "2023Q1",
  periodEnd: "2024Q4",
  municipality: "all",
  station: "all",
  areaMin: DEFAULT_FILTER_RANGES.area[0],
  areaMax: DEFAULT_FILTER_RANGES.area[1],
  walkMin: DEFAULT_FILTER_RANGES.walk[0],
  walkMax: DEFAULT_FILTER_RANGES.walk[1],
  ageMin: DEFAULT_FILTER_RANGES.age[0],
  ageMax: DEFAULT_FILTER_RANGES.age[1],
};


test("default filter ranges match configured property defaults", () => {
  assert.deepEqual(DEFAULT_FILTER_RANGES, {
    area: [20, 80],
    walk: [0, 15],
    age: [0, 20],
  });
});

test("parseFilterNumber preserves zero and treats blank inputs as null", () => {
  assert.equal(parseFilterNumber("0"), 0);
  assert.equal(parseFilterNumber("20"), 20);
  assert.equal(parseFilterNumber(""), null);
  assert.equal(parseFilterNumber("   "), null);
  assert.equal(parseFilterNumber("15", false), null);
});


test("median returns the middle of sorted numeric values", () => {
  assert.equal(median([7, 2, 10, 4]), 5.5);
  assert.equal(median([]), null);
});

test("numericExtent handles a full-city dataset without argument spreading", () => {
  const rows = Array.from(
    { length: 300_000 },
    (_, index) => ({ area_sqm: index % 181 }),
  );
  assert.deepEqual(numericExtent(rows, "area_sqm"), [0, 180]);
});

test("filterRows applies period and property ranges without cross-region data", () => {
  const filtered = filterRows(ROWS, DEFAULT_FILTERS);
  assert.deepEqual(
    filtered.map((row) => row.price),
    [40_000_000, 60_000_000],
  );
});

test("filterRows keeps rows with missing optional values when that range is disabled", () => {
  const rows = [{ ...ROWS[0], walk_minutes: null, building_age: null }];
  const filtered = filterRows(rows, {
    ...DEFAULT_FILTERS,
    walkMin: null,
    walkMax: null,
    ageMin: null,
    ageMax: null,
  });
  assert.equal(filtered.length, 1);
});

test("filterRows narrows the active region to one station", () => {
  const filtered = filterRows(ROWS, {
    ...DEFAULT_FILTERS,
    walkMax: 30,
    ageMax: 40,
    station: "品川",
  });
  assert.deepEqual(filtered.map((row) => row.station_ja), ["品川"]);
});

test("summarize reports medians and usable counts", () => {
  const summary = summarize(ROWS.slice(0, 2));
  assert.deepEqual(summary, {
    count: 2,
    medianPrice: 50_000_000,
    medianPricePerSqm: 1_000_000,
    medianWalkMinutes: 6.5,
    walkCount: 2,
  });
});

test("quarterlySeries preserves missing quarters as null values", () => {
  const series = quarterlySeries(ROWS.slice(0, 2), "2023Q4", "2024Q2");
  assert.deepEqual(series, [
    { period: "2023Q4", value: 800_000, count: 1 },
    { period: "2024Q1", value: null, count: 0 },
    { period: "2024Q2", value: 1_200_000, count: 1 },
  ]);
});

test("bucketSeries groups reported station walks into fixed bands", () => {
  const series = bucketSeries(ROWS, "walk_minutes");
  assert.deepEqual(
    series.map(({ label, count }) => ({ label, count })),
    [
      { label: "0–5 min", count: 1 },
      { label: "6–10 min", count: 1 },
      { label: "11–15 min", count: 0 },
      { label: "16–20 min", count: 1 },
      { label: "21+ min", count: 0 },
    ],
  );
});

test("wardRanking ranks wards within the active region only", () => {
  const names = {
    "13101": { name_en: "Chiyoda", name_ja: "千代田区" },
    "13103": { name_en: "Minato", name_ja: "港区" },
  };
  const ranking = wardRanking(ROWS, names);
  assert.equal(ranking[0].code, "13103");
  assert.equal(ranking[0].label, "Minato / 港区");
  assert.equal(ranking[0].value, 1_400_000);
});

test("stationAggregates suppresses filtered groups below five records", () => {
  const rows = Array.from({ length: 5 }, (_, index) => ({
    ...ROWS[0],
    price_per_sqm: 800_000 + index * 10_000,
  }));
  const points = [
    {
      station_ja: "神田",
      latitude: 35.6917,
      longitude: 139.7709,
    },
  ];

  assert.equal(stationAggregates(rows.slice(0, 4), points).length, 0);
  assert.deepEqual(stationAggregates(rows, points)[0], {
    station_ja: "神田",
    latitude: 35.6917,
    longitude: 139.7709,
    count: 5,
    medianPricePerSqm: 820_000,
  });
});
