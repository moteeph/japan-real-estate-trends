const SVG_NS = "http://www.w3.org/2000/svg";


function yen(value) {
  return value == null
    ? "No data"
    : new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "JPY",
        maximumFractionDigits: 0,
      }).format(value);
}


function periodLabel(period) {
  return String(period).replace("Q", " Q");
}

export function pointTooltipLabel(point) {
  return `${periodLabel(point.period)} · ${yen(point.value)}/m² · ${point.count.toLocaleString("en-US")} transactions`;
}


export function pointSelectionAttributes(period, selectedPeriod) {
  const selected = period === selectedPeriod;
  return {
    class: selected ? "trend-point is-selected" : "trend-point",
    "aria-pressed": String(selected),
  };
}


export function lineGeometry(series, width, height, padding = 28) {
  const valid = series
    .map((item, index) => ({ ...item, index }))
    .filter((item) => Number.isFinite(item.value));
  if (!valid.length) {
    return { points: [], segments: [], min: null, max: null };
  }
  const values = valid.map((item) => item.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const x = (index) =>
    padding + (index / Math.max(series.length - 1, 1)) * (width - padding * 2);
  const y = (value) =>
    height - padding - ((value - min) / span) * (height - padding * 2);
  const points = valid.map((item) => ({
    ...item,
    x: x(item.index),
    y: y(item.value),
  }));
  const segments = [];
  let segment = [];
  for (let index = 0; index < series.length; index += 1) {
    const point = points.find((candidate) => candidate.index === index);
    if (!point) {
      if (segment.length) segments.push(segment);
      segment = [];
    } else {
      segment.push(point);
    }
  }
  if (segment.length) segments.push(segment);
  return { points, segments, min, max };
}


export function chartSummary(series) {
  const valid = series.filter((item) => Number.isFinite(item.value));
  if (!valid.length) return "No transactions match the active filters.";
  const first = valid[0];
  const last = valid.at(-1);
  const direction =
    last.value > first.value ? "rose" : last.value < first.value ? "fell" : "held";
  const count = valid.reduce((total, item) => total + item.count, 0);
  return `Price per square metre ${direction} from ${yen(first.value)} in ${periodLabel(first.period)} to ${yen(last.value)} in ${periodLabel(last.period)} across ${count.toLocaleString("en-US")} transactions.`;
}


function svgElement(name, attributes = {}) {
  const element = document.createElementNS(SVG_NS, name);
  for (const [key, value] of Object.entries(attributes)) {
    element.setAttribute(key, value);
  }
  return element;
}


function emptyChart(container, message) {
  container.replaceChildren();
  const empty = document.createElement("p");
  empty.className = "chart-empty";
  empty.textContent = message;
  container.append(empty);
}


export function renderLineChart(
  container,
  series,
  { selectedPeriod = null, onSelect = () => {} } = {},
) {
  const width = 760;
  const height = 280;
  const geometry = lineGeometry(series, width, height, 34);
  if (!geometry.points.length) {
    emptyChart(container, "No price history for these filters.");
    return;
  }

  const svg = svgElement("svg", {
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": chartSummary(series),
  });
  svg.classList.add("line-chart");
  const tooltip = document.createElement("div");
  tooltip.className = "chart-tooltip";
  tooltip.setAttribute("role", "tooltip");
  tooltip.hidden = true;

  const showTooltip = (point, circle) => {
    tooltip.textContent = pointTooltipLabel(point);
    tooltip.hidden = false;
    const containerBox = container.getBoundingClientRect();
    const pointBox = circle.getBoundingClientRect();
    const center = pointBox.left - containerBox.left + pointBox.width / 2;
    tooltip.style.left = `${Math.max(80, Math.min(containerBox.width - 80, center))}px`;
    tooltip.style.top = `${pointBox.top - containerBox.top}px`;
  };
  const hideTooltip = () => {
    tooltip.hidden = true;
  };

  for (let line = 0; line < 4; line += 1) {
    const y = 34 + (line / 3) * (height - 68);
    svg.append(
      svgElement("line", {
        x1: 34,
        x2: width - 34,
        y1: y,
        y2: y,
        class: "grid-line",
      }),
    );
  }
  for (const segment of geometry.segments) {
    svg.append(
      svgElement("polyline", {
        points: segment.map((point) => `${point.x},${point.y}`).join(" "),
        class: "trend-line",
        fill: "none",
      }),
    );
  }
  for (const point of geometry.points) {
    const circle = svgElement("circle", {
      cx: point.x,
      cy: point.y,
      r: 5,
      ...pointSelectionAttributes(point.period, selectedPeriod),
      tabindex: 0,
      role: "button",
      "aria-label": pointTooltipLabel(point),
    });
    const selectPoint = () => onSelect(point.period);
    circle.addEventListener("pointerenter", () => showTooltip(point, circle));
    circle.addEventListener("pointerleave", hideTooltip);
    circle.addEventListener("focus", () => showTooltip(point, circle));
    circle.addEventListener("blur", hideTooltip);
    circle.addEventListener("click", selectPoint);
    circle.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      selectPoint();
    });
    svg.append(circle);
  }

  const firstPeriod = svgElement("text", {
    x: 34,
    y: height - 8,
    class: "axis-label",
  });
  firstPeriod.textContent = periodLabel(series[0].period);
  const lastPeriod = svgElement("text", {
    x: width - 34,
    y: height - 8,
    "text-anchor": "end",
    class: "axis-label",
  });
  lastPeriod.textContent = periodLabel(series.at(-1).period);
  svg.append(firstPeriod, lastPeriod);
  container.replaceChildren(svg, tooltip);
}


export function renderBarChart(container, series) {
  const validValues = series
    .map((item) => item.value)
    .filter((value) => Number.isFinite(value));
  if (!validValues.length) {
    emptyChart(container, "No usable records for this breakdown.");
    return;
  }
  const maximum = Math.max(...validValues);
  const list = document.createElement("div");
  list.className = "bar-list";
  for (const item of series) {
    const row = document.createElement("div");
    row.className = "bar-row";
    const label = document.createElement("span");
    label.className = "bar-label";
    label.textContent = item.label;
    const track = document.createElement("span");
    track.className = "bar-track";
    const bar = document.createElement("span");
    bar.className = "bar-fill";
    bar.style.width = item.value ? `${(item.value / maximum) * 100}%` : "0";
    track.append(bar);
    const value = document.createElement("strong");
    value.textContent = item.value ? `${yen(item.value)}/m²` : "—";
    value.title = `${item.count} transactions`;
    row.append(label, track, value);
    list.append(row);
  }
  container.replaceChildren(list);
}


export function renderRanking(container, ranking) {
  if (!ranking.length) {
    emptyChart(container, "No ward ranking for these filters.");
    return;
  }
  const table = document.createElement("table");
  table.className = "ranking-table";
  table.innerHTML =
    "<thead><tr><th>Ward</th><th>Median / m²</th><th>n</th></tr></thead>";
  const body = document.createElement("tbody");
  for (const item of ranking) {
    const row = document.createElement("tr");
    const name = document.createElement("td");
    name.textContent = item.label;
    const value = document.createElement("td");
    value.textContent = yen(item.value);
    const count = document.createElement("td");
    count.textContent = item.count.toLocaleString("en-US");
    row.append(name, value, count);
    body.append(row);
  }
  table.append(body);
  container.replaceChildren(table);
}
