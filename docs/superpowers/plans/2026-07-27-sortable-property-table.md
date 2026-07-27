# Sortable Property Table Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sort the matched-property table globally through accessible column-heading buttons.

**Architecture:** Extend the pure property-page selector with sort options and a weak cache. Pass sort state through the existing application coordinator and render standard `aria-sort` headings.

**Tech Stack:** Static HTML/CSS, browser-native JavaScript modules, Node test runner.

## Global Constraints

- Every displayed table column must be sortable.
- Default ordering remains Quarter descending.
- Missing values must remain last in ascending and descending order.
- Sorting must happen before pagination.
- Sorting must preserve active filters and the selected chart quarter.
- A sort change must reset the table to page 1.

---

### Task 1: Global sorted pagination

**Files:**
- Modify: `tests_js/properties.test.mjs`
- Modify: `site/js/properties.js`

**Interfaces:**
- Consumes: `propertyPage(rows, { period, page, pageSize, sortKey, sortDirection, municipalityNames })`.
- Produces: A page selected from the globally ordered matched rows.

- [ ] **Step 1: Add failing numeric, text, missing-value, and selected-quarter tests**

```js
const result = propertyPage(rows, {
  sortKey: "price",
  sortDirection: "asc",
  pageSize: 25,
});
assert.deepEqual(result.rows.map((row) => row.price), [10, 20, 30]);
```

Also assert descending price, municipality display-label order, nulls last in both directions, and selected-quarter sorting before page slicing.

- [ ] **Step 2: Run the property tests and confirm the unsorted output fails**

Run: `node --test tests_js/properties.test.mjs`

Expected: FAIL because `propertyPage` ignores sort options.

- [ ] **Step 3: Implement comparison and cached sorted matching**

Add sort-value extraction for the eight supported keys, null-last comparison, stable array sorting, and a `WeakMap` keyed by the filtered row array. Retain the reverse scan for `period` descending.

- [ ] **Step 4: Run the property tests**

Run: `node --test tests_js/properties.test.mjs`

Expected: PASS.

### Task 2: Accessible sortable headings

**Files:**
- Modify: `site/js/properties.js`
- Modify: `site/js/app.js`
- Modify: `site/styles.css`
- Modify: `site/index.html`

**Interfaces:**
- Consumes: `renderPropertyTable(container, pageData, municipalityNames, { sortKey, sortDirection, onSort, onPageChange })`.
- Produces: Header buttons that call `onSort(key, direction)` and report the active direction through `aria-sort`.

- [ ] **Step 1: Add application sort state**

Initialize `propertySortKey` to `period` and `propertySortDirection` to `desc`. Pass both into `propertyPage` and `renderPropertyTable`.

- [ ] **Step 2: Render heading buttons**

Use the column definitions to render each button. Inactive columns request ascending order; the active column requests the opposite direction. Set `aria-sort` to `ascending`, `descending`, or `none`.

- [ ] **Step 3: Reset only pagination on a sort change**

Set the new key and direction, set `propertyPage` to 1, and rerender only the property table from the already-filtered rows.

- [ ] **Step 4: Style active and interactive headings**

Add full-width heading buttons, visible arrows, focus and hover states, numeric alignment, and a cache-version bump for the application and stylesheet assets.

### Task 3: Release verification

**Files:**
- Modify only if verification exposes a defect.

**Interfaces:**
- Consumes: Complete site artifact.
- Produces: Verified local and deployed sorting.

- [ ] **Step 1: Run all automated checks**

```bash
python3 -m unittest discover -s tests
node --test tests_js/*.test.mjs
python3 scripts/check_site.py site
git diff --check
```

- [ ] **Step 2: Run browser checks**

On Tokyo, verify Quarter descending, Price ascending then descending, page reset, null-last behavior on an optional column, keyboard activation, chart-quarter persistence, pagination, mobile overflow, and no console errors.

- [ ] **Step 3: Commit and deploy**

Commit the tested feature, fast-forward `main`, push, monitor GitHub Pages, and repeat the sorting checks on the production URL.

