const partitionCache = new Map();


export function resolveDataUrl(basePath, relativePath) {
  const normalizedBase = `/${String(basePath).replace(/^\/+|\/+$/g, "")}/`;
  const normalizedRelative = String(relativePath).replace(/^\/+/, "");
  return new URL(normalizedRelative, `https://example.test${normalizedBase}`).pathname;
}


async function fetchJson(url, fetcher, signal) {
  const response = await fetcher(url, { signal });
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
  return partitions.flat();
}
