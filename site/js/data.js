const partitionCache = new Map();


export function resolveDataUrl(basePath, relativePath) {
  const trimmedBase = String(basePath).replace(/^\/+|\/+$/g, "");
  const normalizedBase = trimmedBase ? `/${trimmedBase}/` : "/";
  const normalizedRelative = String(relativePath).replace(/^\/+/, "");
  return new URL(normalizedRelative, `https://example.test${normalizedBase}`).pathname;
}


async function fetchJson(url, fetcher, signal) {
  const response = await fetcher(url, { signal, cache: "no-cache" });
  if (!response.ok) {
    throw new Error(`Data request failed (${response.status ?? "unknown"}): ${url}`);
  }
  return response.json();
}


export async function loadManifest({
  fetcher = fetch,
  basePath = "/",
  signal,
} = {}) {
  const url = resolveDataUrl(basePath, "data/manifest.json");
  const manifest = await fetchJson(url, fetcher, signal);
  if (!manifest || typeof manifest.regions !== "object") {
    throw new Error("Data manifest is missing regions");
  }
  return manifest;
}


export function orderedRegions(manifest) {
  return Object.entries(manifest?.regions ?? {}).sort(
    ([, left], [, right]) => String(left.code).localeCompare(String(right.code)),
  );
}


export async function loadRegion(
  manifest,
  region,
  { fetcher = fetch, basePath = "/", signal } = {},
) {
  const details = manifest?.regions?.[region];
  if (!details || !Array.isArray(details.years)) {
    throw new Error(`Unknown region: ${region}`);
  }
  const partitions = await Promise.all(
    details.years.map(async (year) => {
      const url = resolveDataUrl(basePath, `data/${region}/${year}.json`);
      if (!partitionCache.has(url)) {
        partitionCache.set(url, fetchJson(url, fetcher, signal));
      }
      try {
        return await partitionCache.get(url);
      } catch (error) {
        partitionCache.delete(url);
        throw error;
      }
    }),
  );
  const rows = partitions.flat();
  const schema = manifest.record_schema;
  if (!Array.isArray(schema)) {
    throw new Error("Data manifest is missing record_schema");
  }
  return rows.map((row) => {
    if (!Array.isArray(row)) return row;
    return Object.fromEntries(
      schema.map((field, index) => [field, row[index]]),
    );
  });
}
