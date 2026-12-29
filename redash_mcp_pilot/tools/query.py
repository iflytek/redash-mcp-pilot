#!/usr/bin/env python3
"""查询管理工具"""

import json
import urllib.parse

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from ..client import get, post, delete

PARAMETER_TYPES = ("text", "number", "date", "datetime-local", "enum", "query")

# 参数定义中需要保留的字段（其余 Redash 内部字段也原样透传）
_PARAMETER_DOC = """
参数定义字段说明（每个参数都是一个完整 JSON 对象）：
  - name: 参数名，对应 SQL 里的 {{参数名}} 占位符（必填）
  - title: 展示标题（留空默认用 name）
  - type: text / number / date / datetime-local / enum / query（必填）
  - value: 默认值。日期类型支持动态值 d_today / d_yesterday / d_last_week / d_last_month 等
  - enumOptions: 【仅 type=enum 必填】下拉选项，必须是【换行分隔的字符串】，
    例如 "安卓\\niOS\\n鸿蒙"。❌ 不要传 JSON 数组 ["安卓","iOS"]，
    数组会被 Redash 静默接受但不生效，执行查询时才报 400。
    （本工具会自动把数组转为换行字符串，但推荐直接传字符串）
  - queryId: 【仅 type=query 必填】下拉选项来源的查询 ID
""".strip()


def _normalize_parameter(p: dict) -> dict:
    """返回完整参数定义（保留 enumOptions/queryId 等全部字段）。"""
    if not isinstance(p, dict):
        raise ValueError(f"参数定义必须是 JSON 对象，收到: {type(p).__name__}")
    result = dict(p)
    result.setdefault("title", result.get("name", ""))
    result.setdefault("value", None)
    return result


def _validate_and_normalize(params) -> list:
    """校验参数列表并规范化（enumOptions 必须为换行字符串，非法格式直接报错）。"""
    if not isinstance(params, list):
        raise ValueError("parameters 必须是 JSON 数组字符串，如 '[{\"name\":\"日期\",\"type\":\"date\"}]'")
    normalized = []
    for i, p in enumerate(params):
        if not isinstance(p, dict):
            raise ValueError(f"第 {i + 1} 个参数不是 JSON 对象: {p!r}")
        name = p.get("name")
        ptype = p.get("type")
        if not name:
            raise ValueError(f"第 {i + 1} 个参数缺少 name 字段")
        if ptype not in PARAMETER_TYPES:
            raise ValueError(
                f"参数 '{name}' 的 type='{ptype}' 非法，可选值: {'/'.join(PARAMETER_TYPES)}"
            )
        p = dict(p)
        if ptype == "enum":
            opts = p.get("enumOptions")
            if isinstance(opts, (list, tuple)):
                raise ValueError(
                    f"参数 '{name}' 的 enumOptions 不能是 JSON 数组，必须是换行分隔字符串，"
                    f"如 \\\"选项A\\\\n选项B\\\"；当前数组不会被静默转换。"
                )
            if not isinstance(opts, str) or not opts.strip():
                raise ValueError(
                    f"参数 '{name}' 是 enum 类型，enumOptions 必须是【换行分隔的非空字符串】，"
                    f"如 \"选项A\\n选项B\"。当前值: {p.get('enumOptions')!r}"
                )
            # value 若给了默认值但不在选项里，Redash 执行时会报错，提前拦截
            value = p.get("value")
            if isinstance(value, str) and value and value not in opts.split("\n"):
                raise ValueError(
                    f"参数 '{name}' 的默认 value='{value}' 不在 enumOptions 选项中: {opts!r}"
                )
        if ptype == "query" and not p.get("queryId"):
            raise ValueError(f"参数 '{name}' 是 query 类型，必须提供 queryId（选项来源查询 ID）")
        # 注意：这里不补 title/value 默认值，避免 merge 时把未传的字段覆盖成 None
        normalized.append(p)
    return normalized


def register_query_tools(mcp: FastMCP):

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def get_query(query_id: int) -> dict:
        """读取查询定义（SQL、完整参数定义、数据源等）。

        parameters 字段返回每个参数的完整定义，包含 enumOptions（下拉选项）、
        queryId（query 类型参数的来源查询）等，可原样用于 set_query_parameters 修改。

        Args:
            query_id: 查询 ID
        """
        q = get(f"/queries/{query_id}")
        params = q.get("options", {}).get("parameters", [])
        return {
            "id": q["id"],
            "name": q["name"],
            "description": q.get("description", ""),
            "query": q.get("query", ""),
            "data_source_id": q.get("data_source_id"),
            "schedule": q.get("schedule"),
            "tags": q.get("tags", []),
            "is_archived": q.get("is_archived", False),
            "created_at": q.get("created_at"),
            "updated_at": q.get("updated_at"),
            "parameters": [_normalize_parameter(p) for p in params],
            "visualizations": [
                {"id": v["id"], "name": v["name"], "type": v["type"]}
                for v in q.get("visualizations", [])
            ],
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def list_queries(search: str = "", page: int = 1, page_size: int = 25, tags: str = "") -> dict:
        """搜索/列出查询。

        Args:
            search: 按名称搜索（留空列出全部），支持中文
            page: 页码（从 1 开始）
            page_size: 每页条数
            tags: 按标签过滤（逗号分隔，如 "广告,日报"）
        """
        qs = [("page", page), ("page_size", page_size)]
        if search:
            qs.append(("q", search))
        if tags:
            for tag in tags.split(","):
                if tag.strip():
                    qs.append(("tags", tag.strip()))
        result = get(f"/queries?{urllib.parse.urlencode(qs)}")
        items = result.get("results", result) if isinstance(result, dict) else result
        if isinstance(items, dict):
            items = items.get("results", [])
        return {
            "count": result.get("count", len(items)) if isinstance(result, dict) else len(items),
            "page": page,
            "queries": [
                {
                    "id": q["id"],
                    "name": q["name"],
                    "data_source_id": q.get("data_source_id"),
                    "tags": q.get("tags", []),
                    "is_archived": q.get("is_archived", False),
                    "created_at": q.get("created_at"),
                    "updated_at": q.get("updated_at"),
                }
                for q in (items if isinstance(items, list) else [])
            ],
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def create_query(name: str, sql: str, data_source_id: int, description: str = "", tags: str = "") -> dict:
        """创建查询。

        注意：当查询结果用于图表且横轴为日期时，日期字段必须输出为字符串格式（如 MM.DD），
        不能使用纯数字格式（如 20260223），否则 Redash 会显示为科学计数法。

        Args:
            name: 查询名称
            sql: SQL 语句
            data_source_id: 数据源 ID
            description: 描述
            tags: 标签（逗号分隔，如 "广告,日报"）
        """
        data = {
            "name": name,
            "query": sql,
            "data_source_id": data_source_id,
            "description": description,
        }
        if tags:
            data["tags"] = [t.strip() for t in tags.split(",") if t.strip()]
        result = post("/queries", data)
        return {
            "id": result["id"],
            "name": result["name"],
            "data_source_id": result["data_source_id"],
            "hint": f"查询已创建。下一步：1) 如有 {{{{参数}}}} 先 set_query_parameters；"
                    f"2) execute_query(query_id={result['id']}) 重跑验证 SQL 正确；"
                    f"3) 验证通过后再 create_visualization / add_widget，避免把跑不通的查询挂上众多看板。",
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def update_query(
        query_id: int,
        name: str = "",
        sql: str = "",
        description: str = "",
        tags: str = "",
    ) -> dict:
        """更新查询。不传字段时返回当前值，传了才修改。

        Args:
            query_id: 查询 ID
            name: 新名称（留空不改）
            sql: 新 SQL（留空不改）
            description: 新描述（留空不改）
            tags: 新标签（逗号分隔，留空不改）
        """
        # 如果没传任何修改字段，返回当前值（直接调底层 API）
        if not any([name, sql, description, tags]):
            q = get(f"/queries/{query_id}")
            return {
                "id": q["id"],
                "name": q["name"],
                "description": q.get("description", ""),
                "query": q.get("query", ""),
                "data_source_id": q.get("data_source_id"),
                "tags": q.get("tags", []),
                "parameters": q.get("options", {}).get("parameters", []),
            }

        data = {}
        if name:
            data["name"] = name
        if sql:
            data["query"] = sql
        if description:
            data["description"] = description
        if tags:
            data["tags"] = [t.strip() for t in tags.split(",") if t.strip()]

        result = post(f"/queries/{query_id}", data)
        return {
            "id": result["id"],
            "name": result["name"],
            "query": result.get("query", ""),
            "data_source_id": result.get("data_source_id"),
            "tags": result.get("tags", []),
            "hint": f"已修改。请用 execute_query(query_id={query_id}) 重跑验证 SQL 正确后再交付；"
                    f"若该查询已挂在看板上，改动会影响所有引用它的图表。",
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def delete_query(query_id: int) -> dict:
        """删除（归档）查询。

        Args:
            query_id: 查询 ID
        """
        delete(f"/queries/{query_id}")
        return {"query_id": query_id, "status": "archived"}

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def fork_query(query_id: int, new_name: str = "") -> dict:
        """复制查询（基于已有查询创建副本）。

        Args:
            query_id: 源查询 ID
            new_name: 新查询名称（留空则自动命名为 "Copy of 原名"）
        """
        result = post(f"/queries/{query_id}/fork", {})
        new_id = result["id"]
        if new_name:
            post(f"/queries/{new_id}", {"name": new_name})
            result["name"] = new_name
        return {
            "id": new_id,
            "name": result.get("name"),
            "source_query_id": query_id,
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def set_query_parameters(
        query_id: int,
        parameters: str,
        merge: bool = True,
        confirm_replace: bool = False,
    ) -> dict:
        """为查询设置参数（如日期筛选、枚举下拉）。

        SQL 中使用 {{参数名}} 占位符。返回保存后的完整参数定义（含 enumOptions），
        可直接确认下拉配置是否真正保存。

        Args:
            query_id: 查询 ID
            parameters: JSON 字符串（参数对象数组）。完整字段说明：
                - name/title/type/value 为基本字段
                - type=enum 时必须有 enumOptions，格式为【换行分隔字符串】，
                  如 "安卓\\niOS"。传 JSON 数组会直接拒绝
                - type=query 时必须有 queryId
            merge: 合并更新模式（默认 True，安全模式）。
                True 时按 name upsert：同名参数覆盖、新参数追加、未提及的已有参数原样保留。
                False 表示整体替换，可能删除已有参数；必须同时传 confirm_replace=True，
                工具会返回将被删除的参数清单并要求再次确认，不会静默破坏看板筛选。
            confirm_replace: 仅 merge=False 时有效。确认允许删除未出现在新列表中的已有参数。
        """
        params = json.loads(parameters) if isinstance(parameters, str) else parameters
        params = _validate_and_normalize(params)

        # 保留 options 里的其他配置（如 apply_auto_limit），避免整体覆盖丢失
        existing_options = get(f"/queries/{query_id}").get("options", {}) or {}
        existing = existing_options.get("parameters", []) or []
        existing_names = [p.get("name") for p in existing if p.get("name")]
        incoming_names = [p.get("name") for p in params if p.get("name")]
        removed_names = [name for name in existing_names if name not in incoming_names]
        if not merge and not confirm_replace:
            return {
                "query_id": query_id,
                "merge": False,
                "would_remove": removed_names,
                "parameters": [_normalize_parameter(p) for p in existing],
                "requires_confirmation": bool(removed_names),
                "hint": "merge=False 会整体替换参数。请确认 would_remove 清单后，重新传 confirm_replace=True；"
                        "如只是新增或修改参数，请使用默认 merge=True。",
            }
        if merge:
            by_name = {p.get("name"): dict(p) for p in existing}
            order = [p.get("name") for p in existing]
            for p in params:
                name = p["name"]
                if name in by_name:
                    merged = dict(by_name[name])
                    merged.update(p)
                    by_name[name] = merged
                else:
                    by_name[name] = p
                    order.append(name)
            params = [_normalize_parameter(by_name[n]) for n in order if n in by_name]
        else:
            params = [_normalize_parameter(p) for p in params]

        new_options = dict(existing_options)
        new_options["parameters"] = params
        result = post(f"/queries/{query_id}", {"options": new_options})
        saved = result.get("options", {}).get("parameters", [])
        return {
            "query_id": query_id,
            "merge": merge,
            "parameter_count": len(saved),
            "parameters": [_normalize_parameter(p) for p in saved],
            "hint": f"参数已保存。务必用 execute_query(query_id={query_id}) 重跑验证——"
                    f"enum/query 类型参数的配置错误（如 enumOptions 格式、queryId 无效）只在执行时才暴露，"
                    f"保存成功不代表能跑通。",
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def get_query_tags() -> list:
        """获取所有已使用的查询标签列表。"""
        result = get("/queries/tags")
        if isinstance(result, dict):
            return result.get("tags", [])
        return result if isinstance(result, list) else []
