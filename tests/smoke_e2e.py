#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""End-to-end smoke test against a real Redash (36 checks).

Creates temporary queries/dashboards and cleans them up afterwards.

Usage:
    python tests/smoke_e2e.py [base_url]        # default http://localhost:8000/mcp

Environment:
    REDASH_API_KEY              API key sent as X-Redash-Api-Key (optional if the
                                server has a shared fallback key configured)
    REDASH_SMOKE_DATA_SOURCE_ID Data source used for SQL checks (default 1)
"""
import json
import os
import sys
import urllib.request
import urllib.error

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000/mcp"
API_KEY = os.environ.get("REDASH_API_KEY", "")
DS_ID = int(os.environ.get("REDASH_SMOKE_DATA_SOURCE_ID", "1"))
SESSION_ID = None
RESULTS = []


def req(payload):
    global SESSION_ID
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if API_KEY:
        headers["X-Redash-Api-Key"] = API_KEY
    if SESSION_ID:
        headers["mcp-session-id"] = SESSION_ID
    r = urllib.request.Request(URL, data=json.dumps(payload).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(r, timeout=180) as resp:
            sid = resp.headers.get("mcp-session-id")
            if sid:
                SESSION_ID = sid
            body = resp.read().decode()
            if "event-stream" in resp.headers.get("content-type", ""):
                for line in body.split("\n"):
                    if line.startswith("data: "):
                        return json.loads(line[6:])
            return json.loads(body)
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}: {e.read().decode(errors='ignore')[:300]}"}
    except Exception as e:
        return {"error": str(e)}


def call(tool, args=None):
    r = req({"jsonrpc": "2.0", "id": 99, "method": "tools/call",
             "params": {"name": tool, "arguments": args or {}}})
    if "error" in r:
        return {"_error": r["error"]}
    result = r.get("result", {})
    content = result.get("content", [])
    text = "".join(c.get("text", "") for c in content if c.get("type") == "text")
    if result.get("isError"):
        return {"_error": text}
    try:
        return json.loads(text)
    except Exception:
        return {"_text": text}


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print(f"  {'PASS' if cond else 'FAIL'} - {name}" + (f" | {str(detail)[:220]}" if detail and not cond else ""))


print("=" * 60)
print("redash-mcp-pilot E2E SMOKE ->", URL, "| data_source_id =", DS_ID)
print("=" * 60)

r = req({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
    "protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "smoke", "version": "1.1"}}})
check("initialize", "serverInfo" in r.get("result", {}), r)
req({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})

r = req({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
tools = [t["name"] for t in r.get("result", {}).get("tools", [])]
check("tool count == 40", len(tools) == 40, len(tools))
for t in ("update_widget", "set_widget_parameters", "execute_sql", "get_query_result",
          "list_my_queries", "list_my_dashboards", "list_my_favorite_queries",
          "list_my_favorite_dashboards", "favorite_query", "favorite_dashboard",
          "list_archived_queries", "restore_query", "restore_dashboard"):
    check(f"tool exists: {t}", t in tools)

r = call("redash_help")
check("redash_help total_tools=40", r.get("total_tools") == 40, r)
check("help has workspace category", "workspace" in r.get("categories", {}), r)
r = call("redash_help", {"category": "screenshot"})
check("help marks screenshot availability", "available" in r, r)
r = call("redash_help", {"category": "workspace"})
check("workspace category has 9 tools", len(r.get("tools", [])) == 9, r)

q = call("create_query", {"name": "SMOKE_pilot_temp", "data_source_id": DS_ID,
                          "sql": "SELECT '{{platform}}' AS platform, '{{start_date}}' AS dt"})
qid = q.get("id")
check("create_query", bool(qid), q)
check("create_query returns verify hint", "execute_query" in q.get("hint", ""), q)

did = None
try:
    bad_enum = call("set_query_parameters", {"query_id": qid, "parameters": json.dumps([
        {"name": "platform", "type": "enum", "enumOptions": ["Android", "iOS"], "value": "Android"},
    ])})
    check("enum array rejected", "_error" in bad_enum and "enumOptions" in str(bad_enum), bad_enum)
    r = call("set_query_parameters", {"query_id": qid, "parameters": json.dumps([
        {"name": "platform", "type": "enum", "enumOptions": "Android\niOS", "value": "Android"},
        {"name": "start_date", "type": "date", "value": "2026-01-01"},
    ])})
    p0 = {p["name"]: p for p in r.get("parameters", [])}
    check("enum newline string accepted", p0.get("platform", {}).get("enumOptions") == "Android\niOS", r)
    check("full parameter definition returned", "enumOptions" in p0.get("platform", {}), r)
    check("set_query_parameters returns verify hint", "execute_query" in r.get("hint", ""), r)

    g = call("get_query", {"query_id": qid})
    gp = {p["name"]: p for p in g.get("parameters", [])}
    check("get_query includes enumOptions", gp.get("platform", {}).get("enumOptions") == "Android\niOS", g)

    r = call("set_query_parameters", {"query_id": qid, "merge": True, "parameters": json.dumps([
        {"name": "platform", "type": "enum", "enumOptions": "Android\niOS\nHarmonyOS"},
    ])})
    mp = {p["name"]: p for p in r.get("parameters", [])}
    check("merge keeps other params", "start_date" in mp and "platform" in mp, r)
    check("merge overwrites target, keeps value",
          mp.get("platform", {}).get("enumOptions") == "Android\niOS\nHarmonyOS"
          and mp.get("platform", {}).get("value") == "Android", r)
    check("merge appends new param", call("set_query_parameters", {"query_id": qid, "merge": True,
          "parameters": json.dumps([{"name": "extra", "type": "text", "value": "x"}])}).get("parameter_count") == 3)

    r = call("set_query_parameters", {"query_id": qid, "parameters": json.dumps([
        {"name": "bad", "type": "enum", "enumOptions": ""}])})
    check("empty enumOptions rejected", "_error" in r and "enumOptions" in str(r), r)
    r = call("set_query_parameters", {"query_id": qid, "parameters": json.dumps([
        {"name": "bad", "type": "wrong_type"}])})
    check("invalid type rejected", "_error" in r, r)
    r = call("set_query_parameters", {"query_id": qid, "parameters": json.dumps([
        {"name": "bad", "type": "enum", "enumOptions": "A\nB", "value": "C"}])})
    check("default outside options rejected", "_error" in r, r)

    r = call("execute_sql", {"data_source_id": DS_ID, "sql": "SELECT * FROM table_not_exist_smoke_xyz LIMIT 1"})
    check("execute_sql error contains Redash detail", "_error" in r and len(str(r.get("_error", ""))) > 30, r)

    r = call("execute_sql", {"data_source_id": DS_ID, "sql": "SELECT 1 AS a, 2 AS b LIMIT 1"})
    check("execute_sql works", r.get("row_count") == 1 and r.get("columns") == ["a", "b"], r)
    r = call("execute_sql", {"data_source_id": DS_ID, "sql": "DROP TABLE xxx", "safety": "strict"})
    check("strict blocks DROP", "_error" in r, r)
    r = call("execute_sql", {"data_source_id": DS_ID, "sql": "SELECT 1 AS a", "safety": "warn"})
    check("warn mode executes", r.get("row_count") == 1, r)

    r = call("execute_sql", {"data_source_id": DS_ID,
          "sql": "SELECT 1 AS n UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6",
          "max_rows": 2})
    qrid = r.get("query_result_id")
    check("execute_sql preview truncated", len(r.get("rows_preview", [])) == 2 and r.get("row_count") == 6, r)
    r = call("get_query_result", {"query_result_id": qrid, "max_rows": 4, "offset": 4})
    check("get_query_result pagination", r.get("total_rows") == 6 and r.get("returned_rows") == 2, r)

    d = call("create_dashboard", {"name": "SMOKE_pilot_temp"})
    did = d.get("id")
    v = call("create_visualization", {"query_id": qid, "vis_type": "TABLE", "name": "smoke table"})
    w = call("add_widget", {"dashboard_id": did, "visualization_id": v["id"], "col": 0, "row": 0,
                            "size_x": 6, "size_y": 10, "param_names": "start_date"})
    wid = w.get("id")
    check("add_widget returns mappings", "start_date" in w.get("parameterMappings", {}), w)

    r = call("update_widget", {"widget_id": wid, "col": 3, "row": 5, "size_x": 12, "dashboard_id": did})
    pos = r.get("position", {})
    check("update_widget in place, ID unchanged", r.get("id") == wid and pos.get("col") == 3
          and pos.get("row") == 5 and pos.get("sizeX") == 12 and pos.get("sizeY") == 10, r)
    check("update_widget keeps mappings", "start_date" in r.get("parameterMappings", {}), r)
    check("update_widget returns verify hint", "get_dashboard" in r.get("hint", ""), r)

    r = call("set_widget_parameters", {"widget_id": wid, "param_names": "start_date,platform", "dashboard_id": did})
    check("set_widget_parameters adds mapping", set(r.get("parameterMappings", {})) >= {"start_date", "platform"}, r)
    r = call("set_widget_parameters", {"widget_id": wid, "param_names": "platform", "dashboard_id": did})
    pm = r.get("parameterMappings", {})
    check("set_widget_parameters removes old mapping", "start_date" not in pm and "platform" in pm, r)

    full = call("get_dashboard", {"dashboard_id": did})
    comp = call("get_dashboard", {"dashboard_id": did, "compact": True})
    fw = full["widgets"][0]
    cw = comp["widgets"][0]
    check("compact omits SQL", "query_sql" in fw["visualization"] and "query_sql" not in cw["visualization"], comp)
    check("compact keeps layout and mappings", cw.get("position", {}).get("col") == 3 and "parameterMappings" in cw, comp)

    r = call("list_dashboards", {"search": "SMOKE_pilot"})
    check("list_dashboards search", any(x["id"] == did for x in r.get("dashboards", [])), r)
    r = call("list_queries", {"search": "SMOKE_pilot"})
    check("list_queries search", any(x["id"] == qid for x in r.get("queries", [])), r)

    # ===== v1.2.0 personal workspace (9 tools) =====
    r = call("list_my_queries", {"search": "SMOKE_pilot"})
    check("list_my_queries includes my new query", any(x["id"] == qid for x in r.get("queries", [])), r)
    r = call("list_my_dashboards", {"search": "SMOKE_pilot"})
    check("list_my_dashboards includes my new dashboard", any(x["id"] == did for x in r.get("dashboards", [])), r)

    r = call("favorite_query", {"query_id": qid})
    check("favorite_query ok", r.get("favorite") is True, r)
    r = call("list_my_favorite_queries", {})
    check("favorited query appears in favorites", any(x["id"] == qid for x in r.get("queries", [])), r)
    call("favorite_query", {"query_id": qid, "favorite": False})
    r = call("list_my_favorite_queries", {})
    check("unfavorited query disappears", not any(x["id"] == qid for x in r.get("queries", [])), r)

    r = call("favorite_dashboard", {"dashboard_id": did})
    check("favorite_dashboard ok", r.get("favorite") is True, r)
    r = call("list_my_favorite_dashboards", {})
    check("favorited dashboard appears in favorites", any(x["id"] == did for x in r.get("dashboards", [])), r)
    call("favorite_dashboard", {"dashboard_id": did, "favorite": False})

    # recycle bin round-trip: soft delete -> archived list -> restore
    tmp = call("create_query", {"name": "SMOKE_pilot_restore_tmp",
                                "data_source_id": DS_ID, "sql": "SELECT 1 AS x"})
    tmp_id = tmp.get("id")
    call("delete_query", {"query_id": tmp_id})
    r = call("list_archived_queries", {"page_size": 50})
    check("deleted query lands in recycle bin", any(x["id"] == tmp_id for x in r.get("queries", [])), r)
    r = call("restore_query", {"query_id": tmp_id})
    check("restore_query ok", r.get("is_archived") is False, r)
    check("restore_query returns verify hint", "execute_query" in r.get("hint", ""), r)
    g = call("get_query", {"query_id": tmp_id})
    check("restored query no longer archived", g.get("is_archived") is False, g)
    call("delete_query", {"query_id": tmp_id})

    tmpd = call("create_dashboard", {"name": "SMOKE_pilot_dash_restore_tmp"})
    tmpd_id = tmpd.get("id")
    call("delete_dashboard", {"dashboard_id": tmpd_id})
    r = call("restore_dashboard", {"dashboard_id": tmpd_id})
    check("restore_dashboard ok", r.get("is_archived") is False, r)
    call("delete_dashboard", {"dashboard_id": tmpd_id})
finally:
    if did:
        call("delete_dashboard", {"dashboard_id": did})
    if qid:
        call("delete_query", {"query_id": qid})
    print("  temporary resources cleaned up")

print("=" * 60)
passed = sum(1 for _, ok in RESULTS if ok)
print(f"Result: PASS={passed}, FAIL={len(RESULTS) - passed}")
print("OVERALL:", "PASS" if passed == len(RESULTS) else "FAIL")
sys.exit(0 if passed == len(RESULTS) else 1)
