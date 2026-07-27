import {
  bucketSeries,
  filterRows,
  numericExtent,
  quarterlySeries,
  stationAggregates,
  summarize,
  wardRanking,
} from "./analytics.js";
import { loadManifest, loadRegion, orderedRegions } from "./data.js";
import {
  chartSummary,
  renderBarChart,
  renderLineChart,
  renderRanking,
} from "./charts.js";
import { createStationMap } from "./map.js";
import { propertyPage, renderPropertyTable } from "./properties.js?v=2";


const elements = Object.fromEntries(
  [
    "region-select", "municipality-select", "station-select", "period-start", "period-end",
    "area-min", "area-max", "walk-min", "walk-max", "age-min", "age-max",
    "reset-filters", "status", "metric-price-sqm", "metric-price",
    "metric-count", "metric-period", "metric-walk", "metric-walk-note",
    "price-history", "price-history-summary", "active-region-label",
    "station-map", "walk-chart", "area-chart", "age-chart", "ward-ranking",
    "property-selection", "clear-property-period", "property-table",
    "data-timestamp", "freshness-note",
  ].map((id) => [id, document.getElementById(id)]),
);

const state = {
  manifest: null,
  region: null,
  rows: [],
  map: null,
  loadController: null,
  selectedPeriod: null,
  propertyPage: 1,
  propertySortKey: "period",
  propertySortDirection: "desc",
};

const yen = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "JPY",
  maximumFractionDigits: 0,
});
const integer = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });


function basePath() {
  const path = new URL(".", window.location.href).pathname;
  return path.endsWith("/") ? path : `${path}/`;
}


function setStatus(message, kind = "info") {
  elements.status.textContent = message;
  elements.status.dataset.kind = kind;
}


function option(value, label) {
  const item = document.createElement("option");
  item.value = value;
  item.textContent = label;
  return item;
}


function periodOptions(rows) {
  const periods = [...new Set(rows.map((row) => row.period))].sort();
  for (const select of [elements["period-start"], elements["period-end"]]) {
    select.replaceChildren(...periods.map((period) => option(period, period.replace("Q", " Q"))));
  }
  elements["period-start"].value = periods[0] ?? "";
  elements["period-end"].value = periods.at(-1) ?? "";
}


function setNumberRange(prefix, values) {
  elements[`${prefix}-min`].value = values[0];
  elements[`${prefix}-max`].value = values[1];
}


function configureControls() {
  const details = state.manifest.regions[state.region];
  elements["municipality-select"].replaceChildren(option("all", `All ${details.name_en}`));
  for (const municipality of details.municipalities) {
    elements["municipality-select"].append(
      option(municipality.code, `${municipality.name_en} / ${municipality.name_ja}`),
    );
  }
  const stations = [...new Set(
    state.rows.map((row) => row.station_ja).filter(Boolean),
  )].sort((left, right) => left.localeCompare(right, "ja"));
  elements["station-select"].replaceChildren(
    option("all", "All stations / 全駅"),
    ...stations.map((station) => option(station, station)),
  );
  periodOptions(state.rows);
  setNumberRange("area", numericExtent(state.rows, "area_sqm"));
  setNumberRange("walk", numericExtent(state.rows, "walk_minutes"));
  setNumberRange("age", numericExtent(state.rows, "building_age"));

  for (const node of document.querySelectorAll(".walk-control, .walk-panel")) {
    node.hidden = !details.has_walk_data;
  }
  for (const node of document.querySelectorAll(".age-control, .age-panel")) {
    node.hidden = !details.has_building_age_data;
  }
  elements["active-region-label"].textContent = `${details.name_en} / ${details.name_ja}`;
}


function numberValue(id, enabled = true) {
  if (!enabled) return null;
  const value = Number(elements[id].value);
  return Number.isFinite(value) ? value : null;
}


function filters() {
  const details = state.manifest.regions[state.region];
  return {
    periodStart: elements["period-start"].value,
    periodEnd: elements["period-end"].value,
    municipality: elements["municipality-select"].value,
    station: elements["station-select"].value,
    areaMin: numberValue("area-min"),
    areaMax: numberValue("area-max"),
    walkMin: numberValue("walk-min", details.has_walk_data),
    walkMax: numberValue("walk-max", details.has_walk_data),
    ageMin: numberValue("age-min", details.has_building_age_data),
    ageMax: numberValue("age-max", details.has_building_age_data),
  };
}


const municipalityNamesCache = new WeakMap();


function municipalityNames(details) {
  if (!municipalityNamesCache.has(details)) {
    municipalityNamesCache.set(
      details,
      Object.fromEntries(
        details.municipalities.map((item) => [item.code, item]),
      ),
    );
  }
  return municipalityNamesCache.get(details);
}


function metric(element, value, formatter = (item) => item) {
  element.textContent = value == null ? "—" : formatter(value);
}


function renderProperties(rows, details) {
  const names = municipalityNames(details);
  const pageData = propertyPage(rows, {
    period: state.selectedPeriod,
    page: state.propertyPage,
    sortKey: state.propertySortKey,
    sortDirection: state.propertySortDirection,
    municipalityNames: names,
  });
  state.propertyPage = pageData.page;
  elements["property-selection"].textContent = state.selectedPeriod
    ? `${state.selectedPeriod.replace("Q", " Q")} · ${integer.format(pageData.total)} matched transactions`
    : `All filters · ${integer.format(pageData.total)} matched transactions`;
  elements["clear-property-period"].hidden = !state.selectedPeriod;
  renderPropertyTable(
    elements["property-table"],
    pageData,
    names,
    {
      sortKey: state.propertySortKey,
      sortDirection: state.propertySortDirection,
      onSort: (sortKey, sortDirection) => {
        state.propertySortKey = sortKey;
        state.propertySortDirection = sortDirection;
        state.propertyPage = 1;
        renderProperties(rows, details);
      },
      onPageChange: (page) => {
        state.propertyPage = page;
        renderProperties(rows, details);
      },
    },
  );
}


function updateUrl(active) {
  const parameters = new URLSearchParams();
  parameters.set("region", state.region);
  for (const [key, value] of Object.entries(active)) {
    if (value != null && value !== "all") parameters.set(key, value);
  }
  history.replaceState(null, "", `${window.location.pathname}?${parameters}`);
}


function render() {
  const active = filters();
  const rows = filterRows(state.rows, active);
  const details = state.manifest.regions[state.region];
  if (
    state.selectedPeriod &&
    !rows.some((row) => row.period === state.selectedPeriod)
  ) {
    state.selectedPeriod = null;
    state.propertyPage = 1;
  }
  const summary = summarize(rows);
  const series = quarterlySeries(rows, active.periodStart, active.periodEnd);

  metric(elements["metric-price-sqm"], summary.medianPricePerSqm, (value) => `${yen.format(value)}/m²`);
  metric(elements["metric-price"], summary.medianPrice, (value) => yen.format(value));
  metric(elements["metric-count"], summary.count, (value) => integer.format(value));
  metric(elements["metric-walk"], summary.medianWalkMinutes, (value) => `${integer.format(value)} min`);
  elements["metric-period"].textContent = `${active.periodStart.replace("Q", " Q")} — ${active.periodEnd.replace("Q", " Q")}`;
  elements["metric-walk-note"].textContent = `${integer.format(summary.walkCount)} records report access`;

  renderLineChart(elements["price-history"], series, {
    selectedPeriod: state.selectedPeriod,
    onSelect: (period) => {
      state.selectedPeriod = period;
      state.propertyPage = 1;
      render();
    },
  });
  elements["price-history-summary"].textContent = chartSummary(series);
  renderBarChart(elements["walk-chart"], bucketSeries(rows, "walk_minutes"));
  renderBarChart(elements["area-chart"], bucketSeries(rows, "area_sqm"));
  renderBarChart(elements["age-chart"], bucketSeries(rows, "building_age"));
  renderRanking(
    elements["ward-ranking"],
    wardRanking(rows, municipalityNames(details)),
  );
  renderProperties(rows, details);

  const points = stationAggregates(rows, details.station_points);
  state.map.update(points, details.center, details.zoom);
  setStatus(
    rows.length
      ? `${integer.format(rows.length)} transactions match the active filters. ${points.length} station areas meet the map threshold.`
      : "No transactions match the active filters. Broaden a range or reset the view.",
    rows.length ? "info" : "empty",
  );
  updateUrl(active);
}


function applyUrlFilters() {
  const parameters = new URLSearchParams(window.location.search);
  const mappings = {
    municipality: "municipality-select",
    station: "station-select",
    periodStart: "period-start",
    periodEnd: "period-end",
    areaMin: "area-min",
    areaMax: "area-max",
    walkMin: "walk-min",
    walkMax: "walk-max",
    ageMin: "age-min",
    ageMax: "age-max",
  };
  for (const [parameter, id] of Object.entries(mappings)) {
    if (parameters.has(parameter)) elements[id].value = parameters.get(parameter);
  }
}


async function selectRegion(region, preserveUrl = false) {
  if (!state.manifest.regions[region]) return;
  state.loadController?.abort();
  state.loadController = new AbortController();
  state.region = region;
  state.selectedPeriod = null;
  state.propertyPage = 1;
  elements["region-select"].value = region;
  setStatus(`Loading ${state.manifest.regions[region].name_en} partitions…`);
  try {
    state.rows = await loadRegion(state.manifest, region, {
      basePath: basePath(),
      signal: state.loadController.signal,
    });
    configureControls();
    if (preserveUrl) applyUrlFilters();
    render();
  } catch (error) {
    if (error.name === "AbortError") return;
    setStatus(`The data could not be loaded: ${error.message}`, "error");
  }
}


function resetFilters() {
  state.selectedPeriod = null;
  state.propertyPage = 1;
  configureControls();
  render();
}


async function start() {
  try {
    state.manifest = await loadManifest({ basePath: basePath() });
    for (const [key, details] of orderedRegions(state.manifest)) {
      elements["region-select"].append(
        option(key, `${details.name_en} / ${details.name_ja}`),
      );
    }
    const requested = new URLSearchParams(window.location.search).get("region");
    const initial = state.manifest.regions[requested]
      ? requested
      : state.manifest.regions.tokyo
        ? "tokyo"
        : Object.keys(state.manifest.regions)[0];
    const details = state.manifest.regions[initial];
    state.map = createStationMap(elements["station-map"], {
      center: details.center,
      zoom: details.zoom,
    });
    elements["data-timestamp"].textContent = `Generated ${new Date(state.manifest.generated_at).toLocaleString("en-GB", { dateStyle: "medium", timeZone: "Asia/Tokyo" })} JST`;
    elements["freshness-note"].textContent = `${state.manifest.provisional_period.replace("Q", " Q")} is provisional because MLIT may revise recent counts as survey responses arrive.`;
    await selectRegion(initial, true);
  } catch (error) {
    setStatus(`The data manifest could not be loaded: ${error.message}`, "error");
  }
}


elements["region-select"].addEventListener("change", (event) => selectRegion(event.target.value));
document.getElementById("filters").addEventListener("input", () => {
  if (state.rows.length) {
    state.selectedPeriod = null;
    state.propertyPage = 1;
    render();
  }
});
elements["reset-filters"].addEventListener("click", resetFilters);
elements["clear-property-period"].addEventListener("click", () => {
  state.selectedPeriod = null;
  state.propertyPage = 1;
  render();
});
window.addEventListener("DOMContentLoaded", start);
