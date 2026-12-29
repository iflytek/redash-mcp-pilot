#!/usr/bin/env python3
"""看板管理工具"""

import urllib.parse

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from ..client import get, post, delete
from ..config import get_public_url


def _build_dashboard_mappings(names: list, existing: dict | None = None) -> dict:
    """按参数名列表构造看板级参数映射，已存在的映射保留原配置。"""
    existing = existing or {}
    mappings = {}
    for name in names:
        old = existing.get(name)
        if old:
            mappings[name] = old
        else:
            mappings[name] = {
                "name": name, "type": "dashboard-level",
                "mapTo": name, "title": "", "value": None,
            }
    return mappings


def _get_widget(widget_id: int, dashboard_id: int = 0) -> dict:
    """获取 widget 当前完整定义（含 options）。

    优先直接 GET /widgets/{id}；部分 Redash 版本不支持该 API（返回 SPA HTML），
    此时通过看板反查：给了 dashboard_id 就直接查该看板，否则遍历看板列表查找。
    """
    try:
        w = get(f"/widgets/{widget_id}")
        if isinstance(w, dict) and w.get("id"):
            return w
    except Exception:
        pass

    def _scan(dash):
        for w in dash.get("widgets", []):
            if w.get("id") == widget_id:
                return w
        return None

    if dashboard_id:
        w = _scan(get(f"/dashboards/{dashboard_id}"))
        if w:
            return w
        raise ValueError(f"看板 {dashboard_id} 中不存在 widget {widget_id}")

    page = 1
    while page <= 20:
        result = get(f"/dashboards?page={page}&page_size=50")
        items = result.get("results", []) if isinstance(result, dict) else result
        for d in items:
            w = _scan(get(f"/dashboards/{d['id']}"))
            if w:
                return w
        if len(items) < 50:
            break
        page += 1
    raise ValueError(
        f"找不到 widget {widget_id}（该 Redash 版本不支持 GET /widgets/{{id}}，"
        f"已遍历所有看板）。请确认 widget_id 正确，或传 dashboard_id 参数加速定位。"
    )


def _widget_summary(w: dict, compact: bool = False) -> dict:
    info = {
        "id": w["id"],
        "position": w.get("options", {}).get("position", {}),
    }
    if not compact:
        info["text"] = w.get("text")
    elif w.get("text"):
        info["text_preview"] = w["text"][:80]
    vis = w.get("visualization")
    if vis:
        query = vis.get("query", {})
        vis_info = {
            "id": vis["id"],
            "name": vis["name"],
            "type": vis["type"],
            "query_id": query.get("id"),
            "query_name": query.get("name"),
        }
        if not compact:
            vis_info["query_sql"] = query.get("query", "")
        info["visualization"] = vis_info
    pm = w.get("options", {}).get("parameterMappings", {})
    if pm:
        info["parameterMappings"] = pm
    return info


def register_dashboard_tools(mcp: FastMCP):

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def list_dashboards(search: str = "", page: int = 1, page_size: int = 50, include_archived: bool = False) -> dict:
        """列出看板（支持搜索与分页）。

        Args:
            search: 按名称搜索（留空列出全部），支持中文
            page: 页码（从 1 开始）
            page_size: 每页条数（默认 50，注意 Redash 默认只返回 20 条，看板多时务必翻页）
            include_archived: 是否包含已归档看板（默认否）
        """
        qs = [("page", page), ("page_size", page_size)]
        if search:
            qs.append(("q", search))
        dashboards = get(f"/dashboards?{urllib.parse.urlencode(qs)}")
        items = dashboards.get("results", dashboards) if isinstance(dashboards, dict) else dashboards
        return {
            "count": dashboards.get("count", len(items)) if isinstance(dashboards, dict) else len(items),
            "page": page,
            "dashboards": [
                {"id": d["id"], "slug": d["slug"], "name": d["name"], "is_archived": d.get("is_archived", False)}
                for d in items
                if include_archived or not d.get("is_archived")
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
    def get_dashboard(dashboard_id: int, compact: bool = False) -> dict:
        """获取看板详情（含 widget 布局、可视化信息、查询 SQL 和参数映射）。

        Args:
            dashboard_id: 看板 ID
            compact: 精简模式（默认 False）。True 时省略每个 widget 的完整 SQL 和文本正文，
                只保留布局、可视化 id/名称/类型、query_id、参数映射。
                只看布局或准备 update_widget 时建议用 compact=True，输出量大幅减少。
        """
        d = get(f"/dashboards/{dashboard_id}")
        widgets = [_widget_summary(w, compact) for w in d.get("widgets", [])]

        public_url = get_public_url()
        return {
            "id": d["id"],
            "name": d["name"],
            "slug": d.get("slug"),
            "url": f"{public_url}/dashboards/{d['id']}",
            "tags": d.get("tags", []),
            "compact": compact,
            "widget_count": len(widgets),
            "widgets": widgets,
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def create_dashboard(name: str, tags: str = "") -> dict:
        """创建看板。

        Args:
            name: 看板名称
            tags: 标签（逗号分隔）
        """
        data = {"name": name}
        if tags:
            data["tags"] = [t.strip() for t in tags.split(",") if t.strip()]
        result = post("/dashboards", data)
        public_url = get_public_url()
        return {
            "id": result["id"],
            "slug": result["slug"],
            "name": result["name"],
            "url": f"{public_url}/dashboards/{result['id']}",
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def update_dashboard(dashboard_id: int, name: str = "", tags: str = "") -> dict:
        """更新看板属性（名称、标签等）。不传字段时返回当前值。

        Args:
            dashboard_id: 看板 ID
            name: 新名称（留空不改）
            tags: 新标签（逗号分隔，留空不改）
        """
        if not any([name, tags]):
            # 不传字段时返回当前值
            d = get(f"/dashboards/{dashboard_id}")
            return {
                "id": d["id"],
                "name": d["name"],
                "slug": d.get("slug"),
                "tags": d.get("tags", []),
                "is_archived": d.get("is_archived", False),
            }

        data = {}
        if name:
            data["name"] = name
        if tags:
            data["tags"] = [t.strip() for t in tags.split(",") if t.strip()]

        result = post(f"/dashboards/{dashboard_id}", data)
        return {
            "id": result["id"],
            "name": result["name"],
            "tags": result.get("tags", []),
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def delete_dashboard(dashboard_id: int) -> dict:
        """删除（归档）看板。

        Args:
            dashboard_id: 看板 ID
        """
        delete(f"/dashboards/{dashboard_id}")
        return {"dashboard_id": dashboard_id, "status": "archived"}

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def add_widget(
        dashboard_id: int,
        visualization_id: int = 0,
        text: str = "",
        col: int = 0,
        row: int = 0,
        size_x: int = 6,
        size_y: int = 14,
        param_names: str = "",
    ) -> dict:
        """向看板添加 Widget（图表或文本）。

        Redash 使用 12 列网格布局。常用: 全宽=12, 半宽=6, 三等分=4。

        Args:
            dashboard_id: 看板 ID
            visualization_id: 可视化 ID（图表必填，文本填 0）
            text: 文本内容（支持 Markdown）
            col: 列位置（0-11）
            row: 行位置
            size_x: 宽度（1-12）
            size_y: 高度（建议 14）
            param_names: 映射为看板级全局参数的参数名（逗号分隔）
        """
        options: dict = {
            "position": {
                "col": col, "row": row,
                "sizeX": size_x, "sizeY": size_y,
                "autoHeight": False,
            }
        }
        if param_names:
            names = [n.strip() for n in param_names.split(",") if n.strip()]
            if names:
                options["parameterMappings"] = _build_dashboard_mappings(names)

        data: dict = {"dashboard_id": dashboard_id, "width": 1, "options": options}
        if visualization_id:
            data["visualization_id"] = visualization_id
        else:
            data["visualization_id"] = None
        if text:
            data["text"] = text
        result = post("/widgets", data)
        return {
            "id": result["id"],
            "dashboard_id": result.get("dashboard_id"),
            "position": result.get("options", {}).get("position", options["position"]),
            "parameterMappings": result.get("options", {}).get("parameterMappings", options.get("parameterMappings", {})),
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def update_widget(
        widget_id: int,
        col: int = -1,
        row: int = -1,
        size_x: int = -1,
        size_y: int = -1,
        text: str = "",
        param_names: str = "",
        dashboard_id: int = 0,
    ) -> dict:
        """原地修改 Widget：位置、尺寸、文本、看板级参数映射（widget ID 不变）。

        不用删了重建，直接改。未传的字段保持原值。
        如果只想精细调整参数映射（如保留部分已有映射），用 set_widget_parameters。

        Args:
            widget_id: Widget ID（通过 get_dashboard 获取）
            col: 新列位置 0-11（-1 表示不改）
            row: 新行位置（-1 表示不改）
            size_x: 新宽度 1-12（-1 表示不改）
            size_y: 新高度（-1 表示不改）
            text: 新文本内容（仅文本 widget；留空不改）
            param_names: 看板级全局参数名（逗号分隔）。传了则整体替换 dashboard-level 映射；
                留空不改。已有同名映射保留原配置。
            dashboard_id: 所属看板 ID（可选）。部分 Redash 版本不支持直接 GET widget，
                传入可加速定位；不传则自动遍历看板查找。
        """
        w = _get_widget(widget_id, dashboard_id)
        options = dict(w.get("options", {}) or {})
        position = dict(options.get("position", {}) or {})

        for key, val in (("col", col), ("row", row), ("sizeX", size_x), ("sizeY", size_y)):
            if val >= 0:
                position[key] = val
        options["position"] = position

        if param_names:
            names = [n.strip() for n in param_names.split(",") if n.strip()]
            existing = options.get("parameterMappings", {}) or {}
            # 只整体替换 dashboard-level 映射，保留其他类型（widget-level/static）
            kept = {k: v for k, v in existing.items()
                    if isinstance(v, dict) and v.get("type") != "dashboard-level"}
            kept.update(_build_dashboard_mappings(names, existing))
            options["parameterMappings"] = kept

        data: dict = {
            "options": options,
            "width": w.get("width", 1),
            "dashboard_id": w.get("dashboard_id") or dashboard_id,
            "text": text if text else w.get("text"),
        }
        result = post(f"/widgets/{widget_id}", data)
        return {
            "id": result["id"],
            "dashboard_id": result.get("dashboard_id"),
            "position": result.get("options", {}).get("position", position),
            "parameterMappings": result.get("options", {}).get("parameterMappings", {}),
            "hint": f"已原地更新（widget ID 不变）。请用 get_dashboard(dashboard_id={result.get('dashboard_id')}, compact=True) "
                    f"确认布局与参数映射符合预期；若改了 param_names，建议再 execute_query 验证关联查询能带参跑通。",
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def set_widget_parameters(widget_id: int, param_names: str, dashboard_id: int = 0) -> dict:
        """设置 Widget 的看板级参数映射（widget ID 不变，只改参数映射）。

        与 update_widget 的区别：这个工具只动 parameterMappings，不碰位置/尺寸/文本。
        映射为 dashboard-level 后，看板顶部会出现全局参数筛选器，同时控制所有映射了的图表。

        Args:
            widget_id: Widget ID（通过 get_dashboard(compact=True) 获取）
            param_names: 需要提升为看板级全局参数的参数名（逗号分隔，如 "开始日期,结束日期"）。
                这是 dashboard-level 映射的全量列表：同名保留原配置，新增的自动创建，
                未列出的旧 dashboard-level 映射会被移除（降级回查询级参数）。
                传空字符串表示清除该 widget 全部 dashboard-level 映射。
                非 dashboard-level（widget-level/static）的映射始终保留。
            dashboard_id: 所属看板 ID（可选，加速定位，不传则自动遍历看板查找）。
        """
        w = _get_widget(widget_id, dashboard_id)
        options = dict(w.get("options", {}) or {})
        existing = options.get("parameterMappings", {}) or {}
        names = [n.strip() for n in param_names.split(",") if n.strip()]

        kept = {k: v for k, v in existing.items()
                if isinstance(v, dict) and v.get("type") != "dashboard-level"}
        kept.update(_build_dashboard_mappings(names, existing))
        options["parameterMappings"] = kept

        result = post(f"/widgets/{widget_id}", {
            "options": options,
            "width": w.get("width", 1),
            "dashboard_id": w.get("dashboard_id") or dashboard_id,
            "text": w.get("text"),
        })
        return {
            "id": result["id"],
            "dashboard_id": result.get("dashboard_id"),
            "dashboard_level_params": names,
            "parameterMappings": result.get("options", {}).get("parameterMappings", kept),
            "hint": f"参数映射已更新。请用 get_dashboard(dashboard_id={result.get('dashboard_id')}, compact=True) 确认映射生效；"
                    f"看板级参数名必须与查询 SQL 里的 {{{{参数名}}}} 完全一致，建议 execute_query 带参重跑验证。",
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def remove_widget(widget_id: int) -> dict:
        """从看板删除 Widget（硬删不可恢复；仅改布局/参数请优先用 update_widget）。

        Args:
            widget_id: Widget ID（通过 get_dashboard 获取）
        """
        delete(f"/widgets/{widget_id}")
        return {"deleted": widget_id}
