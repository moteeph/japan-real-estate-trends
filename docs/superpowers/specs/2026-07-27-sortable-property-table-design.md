# Sortable Property Table Design

## Goal

Make every column in the matched-property table globally sortable without changing the filters, selected chart quarter, or static GitHub Pages architecture.

## Interaction

- Each column heading is a keyboard-accessible button.
- The initial sort is Quarter descending, preserving the existing newest-first view.
- Clicking an inactive heading sorts that column ascending.
- Clicking the active heading toggles ascending and descending.
- The active heading shows an up or down arrow and exposes `aria-sort` on its table header.
- A sort change returns the table to page 1.
- Chart-quarter selection, filter changes, and prefecture changes preserve the chosen sort.

## Sort Semantics

- Quarter compares the canonical `YYYYQn` value.
- Municipality compares the bilingual display label.
- Nearest station compares Japanese station text.
- Walk, area, building age, price, and price per square metre compare numeric values.
- Missing values always appear after reported values in either direction.
- Equal values keep a deterministic order.
- Sorting occurs before pagination, so every page belongs to one global order.

## Performance

The existing reverse scan remains for the default Quarter-descending view. Other sorts create one filtered reference array and cache it by the filtered-row array, selected period, column, and direction. Page changes reuse that cached order instead of sorting again. The cache uses weak row-array keys so obsolete filtered results can be collected.

## Verification

Unit tests cover ascending and descending numeric order, text order, missing values, selected-quarter scope, and pagination after sorting. Browser checks cover header direction indicators, page reset, persistence through chart selection, keyboard activation, and the live Tokyo dataset.
