# Property Table Design

## Goal

Add a responsive table of anonymized condominium transaction records. It shows every record matching the active filters by default and narrows to one quarter when the user selects a point on the price-history chart.

## Interaction

- The table appears directly below the price-history and map panels.
- Its default scope is every transaction matching the active prefecture, municipality, station, quarter range, area, walk, and age filters.
- Clicking a populated price-history point selects that quarter. Keyboard users can select a focused point with Enter or Space.
- The selected chart point receives a persistent visual state. The table heading reports the quarter, and a `Show all matched` button clears the selection.
- Changing any filter, resetting filters, or changing prefecture clears the chart selection and returns the table to all matched transactions.
- The table uses 25-row pages, newest transactions first. Pagination changes only the visible page; all matched rows remain represented by the total count.

## Columns

The published static partitions support these columns:

1. Quarter
2. Municipality, shown in English and Japanese
3. Nearest station
4. Station walk in minutes
5. Floor area in square metres
6. Building age in years
7. Transaction price
8. Price per square metre

Missing optional values display as an em dash. The table is described as transaction data because MLIT does not publish exact building addresses or property identifiers.

## Architecture

`site/js/properties.js` owns page selection and table rendering. Its pure `propertyPage` function scans filtered rows from newest to oldest and retains only the requested page, avoiding a full sort or reversed copy for large Tokyo result sets.

`site/js/charts.js` adds selectable point attributes and invokes a supplied callback on click, Enter, or Space. `site/js/app.js` owns the selected quarter and page state, resets that state when filters change, and coordinates chart and table rendering.

## Empty and Boundary States

- No matched transactions: show an empty table message and hide pagination.
- A selected quarter with no remaining matches after a filter change: clear the quarter selection.
- Page numbers are clamped after count changes.
- Previous and next controls are disabled at their respective boundaries.

## Verification

JavaScript tests cover default all-row pagination, quarter selection, reverse chronological order, page clamping, and selected chart-point attributes. The artifact contract requires the new table elements. Browser checks cover default Tokyo results, selecting a chart quarter, clearing the selection, pagination, a mobile viewport, and a second prefecture.

