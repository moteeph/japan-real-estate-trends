import test from "node:test";
import assert from "node:assert/strict";

import {
  loadManifest,
  loadRegion,
  resolveDataUrl,
} from "../site/js/data.js";


test("resolveDataUrl keeps assets beneath a repository subpath", () => {
  assert.equal(
    resolveDataUrl("/owner/japan-real-estate-trends/", "data/manifest.json"),
    "/owner/japan-real-estate-trends/data/manifest.json",
  );
});

test("loadManifest rejects a malformed manifest", async () => {
  const fetcher = async () => ({
    ok: true,
    json: async () => ({ version: 1 }),
  });
  await assert.rejects(
    loadManifest({ fetcher, basePath: "/" }),
    /regions/,
  );
});

test("loadRegion loads only the selected region year partitions", async () => {
  const requested = [];
  const fetcher = async (url) => {
    requested.push(url);
    return {
      ok: true,
      json: async () => [{ period: url.includes("2023") ? "2023Q4" : "2024Q1" }],
    };
  };
  const manifest = {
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
