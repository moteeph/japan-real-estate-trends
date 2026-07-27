# Property Table Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show filter-matched condominium transactions in a paginated table and let a price-history point select one quarter.

**Architecture:** A focused properties module computes pages and renders rows. The application owns selected-quarter and page state, while the line chart exposes an accessible selection callback.

**Tech Stack:** Static HTML, CSS, browser-native JavaScript modules, Node test runner.

## Global Constraints

- Use only fields already published in the static transaction partitions.
- Show all filter-matched transactions by default.
- Use 25-row pages and avoid sorting or copying the complete matched dataset.
- Clear the chart selection when filters, reset controls, or prefecture change.
- Preserve mouse, keyboard, responsive, and GitHub Pages behavior.

---

### Task 1: Property page selection

**Files:**
- Create: `site/js/properties.js`
- Create: `tests_js/properties.test.mjs`

**Interfaces:**
- Consumes: Filtered transaction row arrays sorted in ascending source order.
- Produces: `propertyPage(rows, { period, page, pageSize })` returning `{ rows, total, page, pageSize, totalPages, start, end }`.

- [ ] **Step 1: Write failing property-page tests**

```js
test("propertyPage shows all matched rows newest first by default", () => {
  assert.deepEqual(
    propertyPage(ROWS, { pageSize: 2 }).rows.map((row) => row.price),
    [30_000_000, 20_000_000],
  );
});

test("propertyPage limits rows to a selected quarter", () => {
  const result = propertyPage(ROWS, { period: "2024Q1", pageSize: 25 });
  assert.equal(result.total, 2);
  assert.ok(result.rows.every((row) => row.period === "2024Q1"));
});
```

- [ ] **Step 2: Run the tests and confirm the missing-module failure**

Run:

```bash
node --test tests_js/properties.test.mjs
```

Expected: FAIL because `site/js/properties.js` does not exist.

- [ ] **Step 3: Implement the bounded reverse scan**

```js
export function propertyPage(rows, { period = null, page = 1, pageSize = 25 } = {}) {
  const total = period
    ? rows.reduce((count, row) => count + Number(row.period === period), 0)
    : rows.length;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const safePage = Math.min(Math.max(1, page), totalPages);
  const offset = (safePage - 1) * pageSize;
  const selected = [];
  let matched = 0;
  for (let index = rows.length - 1; index >= 0; index -= 1) {
    const row = rows[index];
    if (period && row.period !== period) continue;
    if (matched >= offset && selected.length < pageSize) selected.push(row);
    matched += 1;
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
```

- [ ] **Step 4: Run the property tests**

Run: `node --test tests_js/properties.test.mjs`

Expected: PASS.

### Task 2: Selectable price-history points

**Files:**
- Modify: `site/js/charts.js`
- Modify: `tests_js/charts.test.mjs`

**Interfaces:**
- Consumes: `renderLineChart(container, series, { selectedPeriod, onSelect })`.
- Produces: Clickable and keyboard-selectable chart points with persistent selected styling.

- [ ] **Step 1: Add a failing selected-attributes test**

```js
test("pointSelectionAttributes marks the selected quarter", () => {
  assert.deepEqual(pointSelectionAttributes("2024Q2", "2024Q2"), {
    class: "trend-point is-selected",
    "aria-pressed": "true",
  });
});
```

- [ ] **Step 2: Run the chart tests and confirm the missing-export failure**

Run: `node --test tests_js/charts.test.mjs`

Expected: FAIL because `pointSelectionAttributes` is not exported.

- [ ] **Step 3: Add selectable chart behavior**

Implement `pointSelectionAttributes`, accept the options object, apply selected attributes, and call `onSelect(point.period)` for click or Enter/Space activation.

- [ ] **Step 4: Run the chart tests**

Run: `node --test tests_js/charts.test.mjs`

Expected: PASS.

### Task 3: Table rendering and application state

**Files:**
- Modify: `site/js/properties.js`
- Modify: `site/js/app.js`
- Modify: `site/index.html`
- Modify: `site/styles.css`
- Modify: `tests_js/data.test.mjs`

**Interfaces:**
- Consumes: `renderPropertyTable(container, pageData, municipalityNames)`.
- Produces: Responsive transaction rows, count text, clear-selection control, and pagination controls.

- [ ] **Step 1: Extend the shell contract test**

Require `property-selection`, `clear-property-period`, and `property-table` in the application shell.

- [ ] **Step 2: Run the shell test and confirm it fails for missing elements**

Run: `node --test tests_js/data.test.mjs`

Expected: FAIL with `missing #property-table`.

- [ ] **Step 3: Add the table shell and renderer**

Add the property panel after `analysis-grid`. Render the eight published columns, em dashes for missing values, and Previous/Next controls with page-boundary disabling.

- [ ] **Step 4: Connect selection and reset state**

Add `selectedPeriod` and `propertyPage` to application state. Pass the selection callback to `renderLineChart`, reset selection for filter, reset, and prefecture changes, and render the appropriate property page.

- [ ] **Step 5: Add responsive styling**

Add a horizontally scrollable table wrapper, numeric alignment, selected chart-point styling, compact pagination, and mobile-safe controls.

- [ ] **Step 6: Run all JavaScript tests**

Run: `node --test tests_js/*.test.mjs`

Expected: PASS.

### Task 4: Release verification

**Files:**
- Modify only if verification exposes a defect.

**Interfaces:**
- Consumes: Complete site artifact.
- Produces: Verified local and deployed interaction.

- [ ] **Step 1: Run full automated verification**

```bash
python3 -m unittest discover -s tests
node --test tests_js/*.test.mjs
python3 scripts/check_site.py site
git diff --check
```

- [ ] **Step 2: Run browser checks**

Verify default all-matched count, chart selection, clear selection, pagination, bilingual rows, map and chart rendering, a 390-pixel viewport, and Tokyo plus Osaka.

- [ ] **Step 3: Commit and deploy**

Commit the tested feature, fast-forward `main`, push, monitor GitHub Pages, and repeat the core browser checks on the production URL.

