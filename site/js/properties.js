const yen = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "JPY",
  maximumFractionDigits: 0,
});
const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
const sortedRowsCache = new WeakMap();
const PROPERTY_COLUMNS = [
  { key: "period", label: "Quarter" },
  { key: "municipality", label: "Municipality" },
  { key: "station_ja", label: "Nearest station" },
  { key: "walk_minutes", label: "Walk", numeric: true },
  { key: "area_sqm", label: "Area", numeric: true },
  { key: "building_age", label: "Building age", numeric: true },
  { key: "price", label: "Price", numeric: true },
  { key: "price_per_sqm", label: "Price / m²", numeric: true },
];


export function nextPropertySort(currentKey, currentDirection, requestedKey) {
  return {
    sortKey: requestedKey,
    sortDirection:
      requestedKey === currentKey && currentDirection === "asc"
        ? "desc"
        : "asc",
  };
}


function municipalitySortLabel(row, municipalityNames) {
  const municipality = municipalityNames[row.municipality_code];
  return municipality
    ? `${municipality.name_en} / ${municipality.name_ja}`
    : row.municipality_code;
}


function sortValue(row, sortKey, municipalityNames) {
  if (sortKey === "municipality") {
    return municipalitySortLabel(row, municipalityNames);
  }
  return row[sortKey];
}


function compareRows(left, right, sortKey, sortDirection, municipalityNames) {
  const leftValue = sortValue(left, sortKey, municipalityNames);
  const rightValue = sortValue(right, sortKey, municipalityNames);
  const leftMissing = leftValue == null || leftValue === "";
  const rightMissing = rightValue == null || rightValue === "";
  if (leftMissing || rightMissing) {
    if (leftMissing && rightMissing) return 0;
    return leftMissing ? 1 : -1;
  }
  const comparison =
    typeof leftValue === "number" && typeof rightValue === "number"
      ? leftValue - rightValue
      : String(leftValue).localeCompare(String(rightValue), undefined, {
          numeric: true,
          sensitivity: "base",
        });
  return sortDirection === "desc" ? -comparison : comparison;
}


function sortedMatches(
  rows,
  period,
  sortKey,
  sortDirection,
  municipalityNames,
) {
  if (!sortedRowsCache.has(rows)) {
    sortedRowsCache.set(rows, new Map());
  }
  const cache = sortedRowsCache.get(rows);
  const signature = `${period ?? "all"}|${sortKey}|${sortDirection}`;
  const cached = cache.get(signature);
  if (
    cached &&
    (sortKey !== "municipality" ||
      cached.municipalityNames === municipalityNames)
  ) {
    return cached.rows;
  }
  const matched = period
    ? rows.filter((row) => row.period === period)
    : [...rows];
  matched.sort((left, right) =>
    compareRows(
      left,
      right,
      sortKey,
      sortDirection,
      municipalityNames,
    ),
  );
  cache.set(signature, { rows: matched, municipalityNames });
  return matched;
}


export function propertyPage(
  rows,
  {
    period = null,
    page = 1,
    pageSize = 25,
    sortKey = "period",
    sortDirection = "desc",
    municipalityNames = {},
  } = {},
) {
  if (sortKey !== "period") {
    const matched = sortedMatches(
      rows,
      period,
      sortKey,
      sortDirection,
      municipalityNames,
    );
    const total = matched.length;
    const totalPages = Math.max(1, Math.ceil(total / pageSize));
    const safePage = Math.min(Math.max(1, page), totalPages);
    const offset = (safePage - 1) * pageSize;
    const selected = matched.slice(offset, offset + pageSize);
    return {
      rows: selected,
      total,
      page: safePage,
      pageSize,
      totalPages,
      start: total ? offset + 1 : 0,
      end: Math.min(offset + selected.length, total),
    };
  }

  const total = period
    ? rows.reduce(
        (count, row) => count + Number(row.period === period),
        0,
      )
    : rows.length;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const safePage = Math.min(Math.max(1, page), totalPages);
  const offset = (safePage - 1) * pageSize;
  const selected = [];
  let matched = 0;
  const descending = sortDirection === "desc";
  let index = descending ? rows.length - 1 : 0;
  while (index >= 0 && index < rows.length) {
    const row = rows[index];
    index += descending ? -1 : 1;
    if (period && row.period !== period) continue;
    if (matched >= offset && selected.length < pageSize) {
      selected.push(row);
    }
    matched += 1;
    if (selected.length === pageSize) break;
  }

  return {
    rows: selected,
    total,
    page: safePage,
    pageSize,
    totalPages,
    start: total ? offset + 1 : 0,
    end: Math.min(offset + selected.length, total),
  };
}


function cell(text, className = "") {
  const item = document.createElement("td");
  item.textContent = text;
  if (className) item.className = className;
  return item;
}


function optional(value, suffix = "") {
  return Number.isFinite(value) ? `${number.format(value)}${suffix}` : "—";
}


function municipalityLabel(row, municipalityNames) {
  const municipality = municipalityNames[row.municipality_code];
  return municipality
    ? `${municipality.name_en} / ${municipality.name_ja}`
    : row.municipality_code || "—";
}


function pageButton(label, disabled, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "pagination-button";
  button.textContent = label;
  button.disabled = disabled;
  button.addEventListener("click", onClick);
  return button;
}


export function renderPropertyTable(
  container,
  pageData,
  municipalityNames,
  {
    sortKey = "period",
    sortDirection = "desc",
    onSort = () => {},
    onPageChange = () => {},
  } = {},
) {
  if (!pageData.total) {
    const empty = document.createElement("p");
    empty.className = "property-empty";
    empty.textContent = "No transactions match this table selection.";
    container.replaceChildren(empty);
    return;
  }

  const scroller = document.createElement("div");
  scroller.className = "property-table-scroll";
  const table = document.createElement("table");
  table.className = "property-table";
  const head = document.createElement("thead");
  const headRow = document.createElement("tr");
  for (const column of PROPERTY_COLUMNS) {
    const heading = document.createElement("th");
    heading.scope = "col";
    if (column.numeric) heading.className = "numeric-header";
    const active = column.key === sortKey;
    heading.setAttribute(
      "aria-sort",
      active ? `${sortDirection}ending` : "none",
    );
    const next = nextPropertySort(sortKey, sortDirection, column.key);
    const button = document.createElement("button");
    button.type = "button";
    button.className = active
      ? "property-sort-button is-active"
      : "property-sort-button";
    button.setAttribute(
      "aria-label",
      `Sort by ${column.label} ${next.sortDirection}ending`,
    );
    const label = document.createElement("span");
    label.textContent = column.label;
    const indicator = document.createElement("span");
    indicator.className = "sort-indicator";
    indicator.setAttribute("aria-hidden", "true");
    indicator.textContent = active
      ? sortDirection === "asc"
        ? "↑"
        : "↓"
      : "↕";
    button.append(label, indicator);
    button.addEventListener("click", () =>
      onSort(next.sortKey, next.sortDirection),
    );
    heading.append(button);
    headRow.append(heading);
  }
  head.append(headRow);

  const body = document.createElement("tbody");
  for (const row of pageData.rows) {
    const item = document.createElement("tr");
    item.append(
      cell(String(row.period).replace("Q", " Q")),
      cell(municipalityLabel(row, municipalityNames), "property-municipality"),
      cell(row.station_ja || "—"),
      cell(optional(row.walk_minutes, " min"), "numeric"),
      cell(optional(row.area_sqm, " m²"), "numeric"),
      cell(optional(row.building_age, " yr"), "numeric"),
      cell(yen.format(row.price), "numeric"),
      cell(`${yen.format(row.price_per_sqm)}/m²`, "numeric"),
    );
    body.append(item);
  }
  table.append(head, body);
  scroller.append(table);

  const pagination = document.createElement("nav");
  pagination.className = "property-pagination";
  pagination.setAttribute("aria-label", "Property table pages");
  const range = document.createElement("span");
  range.textContent =
    `Showing ${pageData.start.toLocaleString("en-US")}–${pageData.end.toLocaleString("en-US")} ` +
    `of ${pageData.total.toLocaleString("en-US")} transactions`;
  const controls = document.createElement("div");
  controls.append(
    pageButton(
      "Previous",
      pageData.page <= 1,
      () => onPageChange(pageData.page - 1),
    ),
  );
  const pageLabel = document.createElement("span");
  pageLabel.className = "page-label";
  pageLabel.textContent = `Page ${pageData.page.toLocaleString("en-US")} of ${pageData.totalPages.toLocaleString("en-US")}`;
  controls.append(
    pageLabel,
    pageButton(
      "Next",
      pageData.page >= pageData.totalPages,
      () => onPageChange(pageData.page + 1),
    ),
  );
  pagination.append(range, controls);
  container.replaceChildren(scroller, pagination);
}
