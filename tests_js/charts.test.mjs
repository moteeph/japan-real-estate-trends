import test from "node:test";
import assert from "node:assert/strict";

import * as charts from "../site/js/charts.js";
import {
  chartSummary,
  lineGeometry,
  pointTooltipLabel,
} from "../site/js/charts.js";
import {
  priceColor,
  radiusForCount,
} from "../site/js/map.js";


test("lineGeometry leaves gaps for missing quarters", () => {
  const geometry = lineGeometry(
    [
      { period: "2024Q1", value: 1_000_000, count: 2 },
      { period: "2024Q2", value: null, count: 0 },
      { period: "2024Q3", value: 1_500_000, count: 3 },
    ],
    300,
    100,
  );
  assert.equal(geometry.segments.length, 2);
  assert.equal(geometry.points.length, 2);
  assert.equal(geometry.min, 1_000_000);
  assert.equal(geometry.max, 1_500_000);
});

test("chartSummary describes the actual period and sample count", () => {
  assert.equal(
    chartSummary([
      { period: "2024Q1", value: 800_000, count: 5 },
      { period: "2024Q2", value: 900_000, count: 7 },
    ]),
    "Price per square metre rose from ¥800,000 in 2024 Q1 to ¥900,000 in 2024 Q2 across 12 transactions.",
  );
});

test("pointTooltipLabel reports the hovered quarter, price, and sample", () => {
  assert.equal(
    pointTooltipLabel({
      period: "2024Q2",
      value: 1_234_567,
      count: 89,
    }),
    "2024 Q2 · ¥1,234,567/m² · 89 transactions",
  );
});

test("pointSelectionAttributes marks only the selected quarter", () => {
  assert.equal(
    typeof charts.pointSelectionAttributes,
    "function",
    "pointSelectionAttributes must be exported",
  );
  assert.deepEqual(
    charts.pointSelectionAttributes("2024Q2", "2024Q2"),
    {
      class: "trend-point is-selected",
      "aria-pressed": "true",
    },
  );
  assert.deepEqual(
    charts.pointSelectionAttributes("2024Q1", "2024Q2"),
    {
      class: "trend-point",
      "aria-pressed": "false",
    },
  );
});

test("map price scale runs from low green to high red", () => {
  assert.equal(priceColor(800_000, 800_000, 1_600_000), "hsl(153 54% 28%)");
  assert.equal(priceColor(1_600_000, 800_000, 1_600_000), "hsl(10 62% 52%)");
  assert.equal(radiusForCount(5), 8);
  assert.equal(radiusForCount(500), 26);
});
