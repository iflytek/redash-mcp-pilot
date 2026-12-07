# FAQ

**Q: `enumOptions` was accepted but the dropdown is empty / execution fails with 400.**
Redash expects `enumOptions` as a **newline-separated string** (`"A\nB"`), not a JSON array. This server rejects arrays, empty options, and invalid defaults before writing.

**Q: `set_query_parameters` wiped my other parameters.**
It defaults to safe `merge=True`, which upserts by name and keeps unmentioned parameters. For full replacement, first call with `merge=False` to inspect `would_remove`, then repeat with `confirm_replace=True`.

**Q: I only get 5 rows back from `execute_query`.**
That is a preview. Use the returned `query_result_id` with `get_query_result(max_rows=..., offset=...)` for full data.

**Q: `HTTP 400` with no explanation.**
Upgrade to ≥1.1.0: Redash response bodies (`message`/`error`) are now included in errors. Parameter-definition errors and SQL errors look different — read the detail.

**Q: `update_widget` says it cannot find the widget.**
Some Redash versions do not support `GET /api/widgets/{id}`. The tool then scans dashboards; pass `dashboard_id` to speed it up and make sure the widget is not on an archived dashboard.

**Q: `POST /api/widgets/{id}` returns 500.**
This server already includes `dashboard_id`/`width`/`text` in widget updates (required by some Redash versions). If it still fails, check Redash server logs.

**Q: Chinese search in `list_queries` returns nothing.**
Fixed in 1.1.0 (URL encoding). Earlier versions did not encode the search string.

**Q: Screenshots fail with `No module named playwright`.**
Optional dependency. See Installation → screenshot support. All other tools work without it.

**Q: Dates on chart x-axis show as scientific notation (e.g. 2.026e7).**
Output the date as a **string** in SQL (e.g. `2026.01.01`), not as a number like `20260101`.

**Q: Does the SQL safety guard block my saved DDL queries?**
No. The guard only applies to ad-hoc `execute_sql`. `execute_query` on saved queries is never intercepted.
