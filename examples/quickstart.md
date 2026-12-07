# Quickstart example: from SQL to a dashboard

Ask your MCP-connected agent the following, step by step.

## 1. Explore

> List my Redash data sources. Do not change anything.

> Run `SELECT 1 AS a, 2 AS b LIMIT 1` on data source 1 to confirm connectivity.

## 2. Create and verify a query

> Create a query named "Daily signups" on data source 1:
> `SELECT dt, COUNT(*) AS cnt FROM signups WHERE dt >= '{{start_date}}' AND dt <= '{{end_date}}' GROUP BY dt ORDER BY dt`
> Then set `start_date` / `end_date` as date parameters and execute it to verify.

The agent will use `create_query` → `set_query_parameters` → `execute_query`.

## 3. Visualize

> Add a line chart "Signup trend" with dt on the x-axis and cnt on the y-axis.

`create_visualization` with `{"globalSeriesType":"line","columnMapping":{"dt":"x","cnt":"y"},"xAxis":{"type":"category"}}`.

## 4. Dashboard

> Create a dashboard "Growth" and add the chart full width with dashboard-level start/end date filters.

`create_dashboard` → `add_widget(size_x=12, param_names="start_date,end_date")`.

## 5. Iterate without recreating

> Make the chart half width and move it to row 1. Add a text widget above it explaining the metric.

`update_widget` (in place, widget ID unchanged) + `add_widget(text=...)`.
