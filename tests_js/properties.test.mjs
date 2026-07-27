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
