const yen = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "JPY",
  maximumFractionDigits: 0,
});
const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });


export function propertyPage(
  rows,
  { period = null, page = 1, pageSize = 25 } = {},
) {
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

  for (let index = rows.length - 1; index >= 0; index -= 1) {
    const row = rows[index];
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
  { onPageChange = () => {} } = {},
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
  for (const label of [
    "Quarter",
    "Municipality",
    "Nearest station",
    "Walk",
    "Area",
    "Building age",
    "Price",
    "Price / m²",
  ]) {
    const heading = document.createElement("th");
    heading.scope = "col";
    heading.textContent = label;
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
