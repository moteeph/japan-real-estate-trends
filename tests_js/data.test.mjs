import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

import {
  loadManifest,
  loadRegion,
  orderedRegions,
  resolveDataUrl,
} from "../site/js/data.js";


test("resolveDataUrl keeps assets beneath a repository subpath", () => {
  assert.equal(
    resolveDataUrl("/owner/japan-real-estate-trends/", "data/manifest.json"),
    "/owner/japan-real-estate-trends/data/manifest.json",
  );
});

test("resolveDataUrl keeps root-hosted assets on the current origin", () => {
  assert.equal(
    resolveDataUrl("/", "data/manifest.json"),
    "/data/manifest.json",
  );
});

test("loadManifest rejects a malformed manifest", async () => {
  const requests = [];
  const fetcher = async (url, options) => {
    requests.push({ url, options });
    return {
    ok: true,
    json: async () => ({ version: 1 }),
    };
  };
  await assert.rejects(
    loadManifest({ fetcher, basePath: "/" }),
    /regions/,
  );
  assert.equal(requests[0].options.cache, "no-cache");
});

test("orderedRegions follows the official prefecture code order", () => {
  const manifest = {
    regions: {
      tokyo: { code: "13", name_en: "Tokyo" },
      hokkaido: { code: "01", name_en: "Hokkaido" },
      osaka: { code: "27", name_en: "Osaka" },
    },
  };

  assert.deepEqual(
    orderedRegions(manifest).map(([slug]) => slug),
    ["hokkaido", "tokyo", "osaka"],
  );
});

test("loadRegion loads only the selected region year partitions", async () => {
  const requested = [];
  const fetcher = async (url) => {
    requested.push(url);
    return {
      ok: true,
      json: async () => [[url.includes("2023") ? "2023Q4" : "2024Q1", 50]],
    };
  };
  const manifest = {
    record_schema: ["period", "area_sqm"],
    regions: {
      tokyo: { years: [2023, 2024] },
      osaka: { years: [2024] },
    },
  };

  const rows = await loadRegion(manifest, "tokyo", {
    fetcher,
    basePath: "/owner/repo/",
  });

  assert.deepEqual(requested, [
    "/owner/repo/data/tokyo/2023.json",
    "/owner/repo/data/tokyo/2024.json",
  ]);
  assert.deepEqual(rows.map((row) => row.period), ["2023Q4", "2024Q1"]);
});

test("application shell exposes the complete filter and visualization contract", async () => {
  const html = await readFile(
    new URL("../site/index.html", import.meta.url),
    "utf8",
  );
  const requiredIds = [
    "region-select",
    "municipality-select",
    "station-select",
    "period-start",
    "period-end",
    "area-min",
    "area-max",
    "walk-min",
    "walk-max",
    "age-min",
    "age-max",
    "price-history",
    "station-map",
    "ward-ranking",
    "property-selection",
    "clear-property-period",
    "property-table",
    "status",
    "methodology",
  ];
  for (const id of requiredIds) {
    assert.match(html, new RegExp(`id=["']${id}["']`), `missing #${id}`);
  }
  const expectedDefaults = [
    ["area-min", "20"],
    ["area-max", "80"],
    ["walk-min", "0"],
    ["walk-max", "15"],
    ["age-min", "0"],
    ["age-max", "20"],
  ];
  for (const [id, value] of expectedDefaults) {
    assert.match(
      html,
      new RegExp(`<input[^>]*id=["']${id}["'][^>]*value=["']${value}["']`),
      `#${id} should default to ${value}`,
    );
  }
});
