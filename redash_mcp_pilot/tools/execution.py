#!/usr/bin/env python3
"""查询执行工具"""

import datetime
import json
import re
import time

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from ..client import get, post

# SQL 安全护栏：危险语句模式（仅 execute_sql 使用，不影响已保存查询的执行）
_BLOCKED_PATTERNS = [
    (r"\bDROP\s+(TABLE|DATABASE|SCHEMA|INDEX|VIEW)\b", "DROP"),
    (r"\bTRUNCATE\b", "TRUNCATE"),
    (r"\bALTER\s+TABLE\b", "ALTER TABLE"),
    (r"\bGRANT\b|\bREVOKE\b", "GRANT/REVOKE"),
    (r"\bDELETE\s+FROM\b", "DELETE FROM"),
    (r"\bUPDATE\s+\w+\s+SET\b", "UPDATE"),
    (r"\bINSERT\s+(INTO|OVERWRITE)\b", "INSERT"),
]
_WARN_PATTERNS = [
    (r"\bCROSS\s+JOIN\b", "CROSS JOIN 可能产生笛卡尔积，数据量爆炸"),
    (r"SELECT\s+\*", "SELECT * 会拉取全部列，建议只选需要的列"),
]


def check_sql_safety(sql: str, mode: str = "warn") -> list:
    """SQL 安全护栏。mode=strict 时危险语句直接报错拦截；warn 仅返回警告；off 不检查。

    注意：DELETE/UPDATE 没有 WHERE 也属于危险语句。
    """
    if mode == "off":
        return []
    warnings = []
    upper = re.sub(r"--[^\n]*", " ", sql)  # 去掉行注释再检查
    for pattern, label in _BLOCKED_PATTERNS:
        if re.search(pattern, upper, re.IGNORECASE):
            if label in ("DELETE FROM", "UPDATE") and re.search(r"\bWHERE\b", upper, re.IGNORECASE):
                msg = f"检测到 {label}（含 WHERE，仍属写操作）"
            else:
                msg = f"检测到危险语句 {label}"
            if mode == "strict":
                raise ValueError(
                    f"SQL 安全护栏拦截：{msg}。如确需执行 DDL/DML，"
                    f"请使用已保存的查询（create_query + execute_query），或显式传 safety='off'。"
                )
            warnings.append(msg)
    for pattern, label in _WARN_PATTERNS:
        if re.search(pattern, upper, re.IGNORECASE):
            warnings.append(label)
    if mode in ("warn", "strict") and not re.search(r"\bLIMIT\s+\d+", upper, re.IGNORECASE):
        warnings.append("查询没有 LIMIT，结果集很大时建议加 LIMIT 控制行数")
    return warnings


def _wait_job(job_id: str, start_time: float, timeout_seconds: int = 300) -> dict:
    """轮询 Redash job 直到完成，返回 query_result 数据。失败抛出含 Redash 错误详情的异常。"""
    deadline = start_time + timeout_seconds
    while time.time() < deadline:
        time.sleep(5)
        job_status = get(f"/jobs/{job_id}")
        job = job_status.get("job", {})
        status = job.get("status")
        if status == 3:
            qr_id = job["query_result_id"]
            qr = get(f"/query_results/{qr_id}")
            return qr.get("query_result", {})
        if status == 4:
            error = job.get("error", "Unknown error")
            raise RuntimeError(f"查询执行失败（Redash job 返回）: {error}")
        if status == 5:
            raise RuntimeError("查询被取消（Redash job status=cancelled）")
    raise TimeoutError("查询执行超时（超过 5 分钟）。可稍后用 list_query_results 查看缓存结果。")


def register_execution_tools(mcp: FastMCP):

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def execute_query(query_id: int, parameters: str = "") -> dict:
        """执行查询并等待结果（最多 5 分钟）。

        返回结果中包含原始 SQL 源码，方便确认跑的是什么。
        超过 60 秒会附加 slow_query_warning。
        执行失败时会返回 Redash 的具体错误信息（参数定义错误 / SQL 语法错误等），
        而不是只有 HTTP 400。

        Args:
            query_id: 查询 ID
            parameters: 参数值 JSON 字符串（可选），如 {"开始日期":"2026-03-01"}
        """
        # 先获取查询定义（用于返回 SQL 源码）
        query_info = get(f"/queries/{query_id}")
        query_sql = query_info.get("query", "")
        query_name = query_info.get("name", "")

        body: dict = {"max_age": 0}
        if parameters:
            params = json.loads(parameters) if isinstance(parameters, str) else parameters
            body["parameters"] = params
        else:
            # 自动检测日期参数，用最近 3 天试跑
            try:
                query_params = query_info.get("options", {}).get("parameters", [])
                date_params = [p for p in query_params if p.get("type") == "date"]
                if date_params:
                    end = datetime.date.today().strftime("%Y-%m-%d")
                    start = (datetime.date.today() - datetime.timedelta(days=3)).strftime("%Y-%m-%d")
                    auto_params = {}
                    for p in date_params:
                        name = p["name"]
                        if "开始" in name or "start" in name.lower():
                            auto_params[name] = start
                        elif "结束" in name or "end" in name.lower():
                            auto_params[name] = end
                    if auto_params:
                        body["parameters"] = auto_params
            except Exception:
                pass

        start_time = time.time()
        result = post(f"/queries/{query_id}/results", body)

        def _build_result(data: dict, qr_id) -> dict:
            elapsed = round(time.time() - start_time, 1)
            res = {
                "query_id": query_id,
                "query_name": query_name,
                "query_sql": query_sql,
                "query_result_id": qr_id,
                "columns": [c["name"] for c in data.get("columns", [])],
                "row_count": len(data.get("rows", [])),
                "rows_preview": data.get("rows", [])[:5],
                "elapsed_seconds": elapsed,
            }
            if elapsed >= 60:
                res["slow_query_warning"] = (
                    f"该查询耗时 {elapsed} 秒（超过 60 秒阈值），"
                    f"建议创建预计算中间表以提升加载速度。"
                )
            if len(data.get("rows", [])) > 5:
                res["hint"] = f"共 {len(data['rows'])} 行，仅预览前 5 行。完整数据用 get_query_result(query_result_id={qr_id}, max_rows=N) 获取。"
            return res

        if "job" in result:
            qr = _wait_job(result["job"]["id"], start_time)
            return _build_result(qr.get("data", {}), qr.get("id"))
        data = result.get("query_result", {}).get("data", {})
        qr_id = result.get("query_result", {}).get("id")
        return _build_result(data, qr_id)

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def execute_sql(
        data_source_id: int,
        sql: str,
        parameters: str = "",
        safety: str = "warn",
        max_rows: int = 5,
    ) -> dict:
        """直接执行一段 SQL（无需先创建查询），适合临时探数、验证 SQL。

        执行失败会返回 Redash 的具体错误信息（SQL 语法错误、表不存在等）。

        Args:
            data_source_id: 数据源 ID（通过 list_data_sources 获取）
            sql: 要执行的 SQL，支持 {{参数}} 占位符（配合 parameters）
            parameters: 参数值 JSON 字符串（可选）
            safety: SQL 安全护栏模式（默认 warn）
                - warn: 危险语句（DROP/TRUNCATE/ALTER/DELETE/UPDATE/INSERT）仅警告，仍执行
                - strict: 危险语句直接拦截报错
                - off: 不检查
            max_rows: 返回预览行数（默认 5，完整数据用返回的 query_result_id 调 get_query_result）
        """
        if safety not in ("warn", "strict", "off"):
            raise ValueError("safety 只能是 warn / strict / off")
        warnings = check_sql_safety(sql, safety)

        body: dict = {"data_source_id": data_source_id, "query": sql, "max_age": 0}
        if parameters:
            body["parameters"] = json.loads(parameters) if isinstance(parameters, str) else parameters

        start_time = time.time()
        result = post("/query_results", body)
        if "job" in result:
            qr = _wait_job(result["job"]["id"], start_time)
        else:
            qr = result.get("query_result", {})
        data = qr.get("data", {})
        rows = data.get("rows", [])
        res = {
            "query_result_id": qr.get("id"),
            "query_sql": sql,
            "columns": [c["name"] for c in data.get("columns", [])],
            "row_count": len(rows),
            "rows_preview": rows[:max_rows],
            "elapsed_seconds": round(time.time() - start_time, 1),
        }
        if warnings:
            res["safety_warnings"] = warnings
        if len(rows) > max_rows:
            res["hint"] = f"共 {len(rows)} 行，仅返回前 {max_rows} 行。完整数据用 get_query_result(query_result_id={qr.get('id')}, max_rows=N)。"
        return res

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def get_query_result(query_result_id: int, max_rows: int = 100, offset: int = 0) -> dict:
        """按 ID 获取查询结果的完整数据（分页），无需重新执行查询。

        配合 execute_query / execute_sql 返回的 query_result_id 使用，
        解决 execute_query 只预览 5 行的问题。

        Args:
            query_result_id: 查询结果 ID
            max_rows: 本次返回的最大行数（默认 100，上限 1000，防止输出爆炸）
            offset: 起始行偏移（默认 0，配合 max_rows 翻页）
        """
        max_rows = max(1, min(max_rows, 1000))
        offset = max(0, offset)
        qr = get(f"/query_results/{query_result_id}").get("query_result", {})
        data = qr.get("data", {})
        rows = data.get("rows", [])
        return {
            "query_result_id": query_result_id,
            "retrieved_at": qr.get("retrieved_at"),
            "runtime": qr.get("runtime"),
            "columns": [c["name"] for c in data.get("columns", [])],
            "total_rows": len(rows),
            "offset": offset,
            "returned_rows": len(rows[offset:offset + max_rows]),
            "truncated": offset + max_rows < len(rows),
            "rows": rows[offset:offset + max_rows],
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def list_query_results(query_id: int) -> list:
        """查看查询的历史执行结果（缓存结果），无需重新执行。

        Args:
            query_id: 查询 ID
        """
        # Redash 没有专门的 list results API，通过 GET /queries/{id} 获取最新结果
        query_info = get(f"/queries/{query_id}")
        latest_qr_id = query_info.get("latest_query_data_id")

        results = []
        if latest_qr_id:
            try:
                qr = get(f"/query_results/{latest_qr_id}")
                data = qr.get("query_result", {})
                results.append({
                    "query_result_id": data.get("id"),
                    "retrieved_at": data.get("retrieved_at"),
                    "runtime": data.get("runtime"),
                    "row_count": len(data.get("data", {}).get("rows", [])),
                    "columns": [c["name"] for c in data.get("data", {}).get("columns", [])],
                    "data_source_id": data.get("data_source_id"),
                })
            except Exception:
                pass

        return results
