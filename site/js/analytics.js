export const DEFAULT_FILTER_RANGES = Object.freeze({
  area: Object.freeze([20, 80]),
  walk: Object.freeze([0, 15]),
  age: Object.freeze([0, 20]),
});

const BUCKETS = {
  walk_minutes: [
    [0, 5, "0–5 min"],
    [6, 10, "6–10 min"],
    [11, 15, "11–15 min"],
    [16, 20, "16–20 min"],
    [21, Infinity, "21+ min"],
  ],
  area_sqm: [
    [0, 24.999, "Under 25 m²"],
    [25, 39.999, "25–39 m²"],
    [40, 59.999, "40–59 m²"],
    [60, 79.999, "60–79 m²"],
    [80, Infinity, "80+ m²"],
  ],
  building_age: [
    [0, 5, "0–5 years"],
    [6, 10, "6–10 years"],
    [11, 20, "11–20 years"],
    [21, 30, "21–30 years"],
    [31, Infinity, "31+ years"],
  ],
};


function numeric(values) {
  return values.filter((value) => Number.isFinite(value));
}


export function median(values) {
  const sorted = numeric(values).sort((left, right) => left - right);
  if (!sorted.length) return null;
  const middle = Math.floor(sorted.length / 2);
  if (sorted.length % 2) return sorted[middle];
  return (sorted[middle - 1] + sorted[middle]) / 2;
}

export function parseFilterNumber(raw, enabled = true) {
  if (!enabled || raw == null) return null;
  const text = String(raw).trim();
  if (!text) return null;
  const value = Number(text);
  return Number.isFinite(value) ? value : null;
}

export function numericExtent(rows, field, fallback = [0, 0]) {
  let minimum = Infinity;
  let maximum = -Infinity;
  for (const row of rows) {
    const value = row[field];
    if (!Number.isFinite(value)) continue;
    if (value < minimum) minimum = value;
    if (value > maximum) maximum = value;
  }
  return minimum === Infinity
    ? fallback
    : [Math.floor(minimum), Math.ceil(maximum)];
}


export function periodIndex(period) {
  const match = /^(\d{4})Q([1-4])$/.exec(period ?? "");
  if (!match) return null;
  return Number(match[1]) * 4 + Number(match[2]) - 1;
}


function periodFromIndex(index) {
  const year = Math.floor(index / 4);
  return `${year}Q${(index % 4) + 1}`;
}


function matchesRange(value, minimum, maximum) {
  if (minimum == null && maximum == null) return true;
  if (!Number.isFinite(value)) return false;
  if (minimum != null && value < minimum) return false;
  if (maximum != null && value > maximum) return false;
  return true;
}


export function filterRows(rows, filters) {
  const start = periodIndex(filters.periodStart);
  const end = periodIndex(filters.periodEnd);
  return rows.filter((row) => {
    const period = periodIndex(row.period);
    if (period == null || (start != null && period < start) || (end != null && period > end)) {
      return false;
    }
    if (
      filters.municipality &&
      filters.municipality !== "all" &&
      row.municipality_code !== filters.municipality
    ) {
      return false;
    }
    if (
      filters.station &&
      filters.station !== "all" &&
      row.station_ja !== filters.station
    ) {
      return false;
    }
    return (
      matchesRange(row.area_sqm, filters.areaMin, filters.areaMax) &&
      matchesRange(row.walk_minutes, filters.walkMin, filters.walkMax) &&
      matchesRange(row.building_age, filters.ageMin, filters.ageMax)
    );
  });
}


export function summarize(rows) {
  const walks = numeric(rows.map((row) => row.walk_minutes));
  return {
    count: rows.length,
    medianPrice: median(rows.map((row) => row.price)),
    medianPricePerSqm: median(rows.map((row) => row.price_per_sqm)),
    medianWalkMinutes: median(walks),
    walkCount: walks.length,
  };
}


export function quarterlySeries(rows, startPeriod, endPeriod) {
  const start = periodIndex(startPeriod);
  const end = periodIndex(endPeriod);
  if (start == null || end == null || end < start) return [];
  const groups = new Map();
  for (const row of rows) {
    if (!groups.has(row.period)) groups.set(row.period, []);
    groups.get(row.period).push(row.price_per_sqm);
  }
  const series = [];
  for (let index = start; index <= end; index += 1) {
    const period = periodFromIndex(index);
    const values = groups.get(period) ?? [];
    series.push({ period, value: median(values), count: numeric(values).length });
  }
  return series;
}


export function bucketSeries(rows, field) {
  const definitions = BUCKETS[field];
  if (!definitions) throw new Error(`Unsupported bucket field: ${field}`);
  return definitions.map(([minimum, maximum, label]) => {
    const values = rows
      .filter((row) => matchesRange(row[field], minimum, maximum))
      .map((row) => row.price_per_sqm);
    return { label, value: median(values), count: numeric(values).length };
  });
}


export function wardRanking(rows, names) {
  const groups = new Map();
  for (const row of rows) {
    if (!groups.has(row.municipality_code)) groups.set(row.municipality_code, []);
    groups.get(row.municipality_code).push(row.price_per_sqm);
  }
  return [...groups.entries()]
    .map(([code, values]) => {
      const name = names[code] ?? { name_en: code, name_ja: code };
      return {
        code,
        label: `${name.name_en} / ${name.name_ja}`,
        value: median(values),
        count: numeric(values).length,
      };
    })
    .sort((left, right) => right.value - left.value);
}


export function stationAggregates(rows, stationPoints, minimumCount = 5) {
  const coordinates = new Map(
    stationPoints.map((point) => [point.station_ja, point]),
  );
  const groups = new Map();
  for (const row of rows) {
    if (!row.station_ja || !coordinates.has(row.station_ja)) continue;
    if (!groups.has(row.station_ja)) groups.set(row.station_ja, []);
    groups.get(row.station_ja).push(row.price_per_sqm);
  }
  return [...groups.entries()]
    .filter(([, values]) => numeric(values).length >= minimumCount)
    .map(([station, values]) => {
      const point = coordinates.get(station);
      return {
        station_ja: station,
        latitude: point.latitude,
        longitude: point.longitude,
        count: numeric(values).length,
        medianPricePerSqm: median(values),
      };
    });
}
