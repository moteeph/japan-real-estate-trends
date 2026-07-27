import test from "node:test";
import assert from "node:assert/strict";


const ROWS = [
  {
    period: "2023Q4",
    price: 10_000_000,
  },
  {
    period: "2024Q1",
    price: 20_000_000,
  },
  {
    period: "2024Q1",
    price: 30_000_000,
  },
  {
    period: "2024Q2",
    price: 40_000_000,
  },
  {
    period: "2024Q3",
    price: 50_000_000,
  },
];

const SORT_ROWS = [
  {
    period: "2024Q1",
    municipality_code: "02",
    station_ja: "中野",
    walk_minutes: null,
    area_sqm: 70,
    building_age: 20,
    price: 30_000_000,
    price_per_sqm: 600_000,
  },
  {
    period: "2024Q2",
    municipality_code: "01",
    station_ja: "赤坂",
    walk_minutes: 10,
    area_sqm: 50,
    building_age: null,
    price: 10_000_000,
    price_per_sqm: 200_000,
  },
  {
    period: "2024Q2",
    municipality_code: "03",
    station_ja: "池袋",
    walk_minutes: 5,
    area_sqm: 60,
    building_age: 10,
    price: 20_000_000,
    price_per_sqm: 300_000,
  },
];

const MUNICIPALITIES = {
  "01": { name_en: "Alpha City", name_ja: "アルファ市" },
  "02": { name_en: "Beta City", name_ja: "ベータ市" },
  "03": { name_en: "Gamma City", name_ja: "ガンマ市" },
};


async function propertiesModule() {
  try {
    return await import("../site/js/properties.js");
  } catch {
    return {};
  }
}


test("propertyPage shows all matched rows newest first by default", async () => {
  const { propertyPage } = await propertiesModule();
  assert.equal(typeof propertyPage, "function", "propertyPage must be exported");

  const result = propertyPage(ROWS, { pageSize: 2 });

  assert.deepEqual(
    result.rows.map((row) => row.price),
    [50_000_000, 40_000_000],
  );
  assert.deepEqual(
    {
      total: result.total,
      page: result.page,
      totalPages: result.totalPages,
      start: result.start,
      end: result.end,
    },
    { total: 5, page: 1, totalPages: 3, start: 1, end: 2 },
  );
});


test("propertyPage limits rows to the selected quarter", async () => {
  const { propertyPage } = await propertiesModule();
  assert.equal(typeof propertyPage, "function", "propertyPage must be exported");

  const result = propertyPage(ROWS, {
    period: "2024Q1",
    pageSize: 25,
  });

  assert.equal(result.total, 2);
  assert.deepEqual(
    result.rows.map((row) => row.price),
    [30_000_000, 20_000_000],
  );
});


test("propertyPage clamps pages after the matched count changes", async () => {
  const { propertyPage } = await propertiesModule();
  assert.equal(typeof propertyPage, "function", "propertyPage must be exported");

  const result = propertyPage(ROWS, {
    period: "2024Q2",
    page: 9,
    pageSize: 2,
  });

  assert.equal(result.page, 1);
  assert.equal(result.totalPages, 1);
  assert.equal(result.start, 1);
  assert.equal(result.end, 1);
});


test("propertyPage reports an empty result without an invalid range", async () => {
  const { propertyPage } = await propertiesModule();
  assert.equal(typeof propertyPage, "function", "propertyPage must be exported");

  const result = propertyPage(ROWS, {
    period: "2022Q1",
    pageSize: 25,
  });

  assert.deepEqual(result.rows, []);
  assert.equal(result.total, 0);
  assert.equal(result.page, 1);
  assert.equal(result.totalPages, 1);
  assert.equal(result.start, 0);
  assert.equal(result.end, 0);
});


test("propertyPage sorts numeric columns in both directions", async () => {
  const { propertyPage } = await propertiesModule();

  const ascending = propertyPage(SORT_ROWS, {
    sortKey: "price",
    sortDirection: "asc",
  });
  const descending = propertyPage(SORT_ROWS, {
    sortKey: "price",
    sortDirection: "desc",
  });

  assert.deepEqual(
    ascending.rows.map((row) => row.price),
    [10_000_000, 20_000_000, 30_000_000],
  );
  assert.deepEqual(
    descending.rows.map((row) => row.price),
    [30_000_000, 20_000_000, 10_000_000],
  );
});


test("propertyPage sorts municipality display labels", async () => {
  const { propertyPage } = await propertiesModule();

  const result = propertyPage(SORT_ROWS, {
    sortKey: "municipality",
    sortDirection: "asc",
    municipalityNames: MUNICIPALITIES,
  });

  assert.deepEqual(
    result.rows.map((row) => row.municipality_code),
    ["01", "02", "03"],
  );
});


test("propertyPage keeps missing numeric values last in both directions", async () => {
  const { propertyPage } = await propertiesModule();

  const ascending = propertyPage(SORT_ROWS, {
    sortKey: "walk_minutes",
    sortDirection: "asc",
  });
  const descending = propertyPage(SORT_ROWS, {
    sortKey: "walk_minutes",
    sortDirection: "desc",
  });

  assert.deepEqual(
    ascending.rows.map((row) => row.walk_minutes),
    [5, 10, null],
  );
  assert.deepEqual(
    descending.rows.map((row) => row.walk_minutes),
    [10, 5, null],
  );
});


test("propertyPage sorts a selected quarter before taking its page", async () => {
  const { propertyPage } = await propertiesModule();

  const result = propertyPage(SORT_ROWS, {
    period: "2024Q2",
    page: 2,
    pageSize: 1,
    sortKey: "price",
    sortDirection: "asc",
  });

  assert.equal(result.total, 2);
  assert.equal(result.page, 2);
  assert.deepEqual(result.rows.map((row) => row.price), [20_000_000]);
});


test("nextPropertySort toggles the active column and starts new columns ascending", async () => {
  const { nextPropertySort } = await propertiesModule();
  assert.equal(
    typeof nextPropertySort,
    "function",
    "nextPropertySort must be exported",
  );

  assert.deepEqual(
    nextPropertySort("period", "desc", "period"),
    { sortKey: "period", sortDirection: "asc" },
  );
  assert.deepEqual(
    nextPropertySort("period", "desc", "price"),
    { sortKey: "price", sortDirection: "asc" },
  );
});
