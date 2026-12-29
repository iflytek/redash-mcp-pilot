#!/usr/bin/env python3
"""可视化管理工具"""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from ..client import get, post, delete


def register_visualization_tools(mcp: FastMCP):

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def get_visualization(visualization_id: int) -> dict:
        """读取可视化图表配置（轴、颜色、类型等）。

        Args:
            visualization_id: 可视化 ID
        """
        # Redash 没有独立的 GET /visualizations/{id} API
        # 需要通过查询获取（可视化挂在查询下面）
        # 先尝试直接获取
        try:
            result = get(f"/visualizations/{visualization_id}")
            return {
                "id": result["id"],
                "name": result["name"],
                "type": result["type"],
                "query_id": result.get("query_id"),
                "options": result.get("options", {}),
                "created_at": result.get("created_at"),
                "updated_at": result.get("updated_at"),
            }
        except Exception:
            # 某些版本不支持直接 GET，返回提示
            return {
                "error": f"无法直接获取可视化 {visualization_id}。"
                f"请先用 get_query(query_id) 获取查询详情，"
                f"其中 visualizations 字段包含所有可视化信息。"
            }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def create_visualization(
        query_id: int,
        vis_type: str,
        name: str,
        options: dict = {},
    ) -> dict:
        """创建可视化图表。

        Args:
            query_id: 查询 ID
            vis_type: 类型（CHART/TABLE/COUNTER/MAP/PIVOT）
            name: 名称
            options: 配置，常用字段:
                     - globalSeriesType: "line"/"column"/"pie"
                     - columnMapping: {"日期":"x","指标":"y"}
                     - xAxis: {"type":"category"}
                     - missingValuesAsZero: false
        """
        result = post("/visualizations", {
            "query_id": query_id,
            "type": vis_type,
            "name": name,
            "options": options,
        })
        return {"id": result["id"], "type": result["type"], "name": result["name"]}

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def update_visualization(visualization_id: int, name: str = "", options: dict = {}) -> dict:
        """更新可视化的名称或配置。options 会与现有配置做 key 级合并（不是整体覆盖）。

        Args:
            visualization_id: 可视化 ID
            name: 新名称（留空不改）
            options: 新配置（留空不改），与现有配置按 key 合并：
                传入的 key 覆盖，未传的 key 保留，不会因只改一个字段而丢掉其他配置
        """
        data = {}
        if name:
            data["name"] = name
        if options:
            # 先读现有配置做合并，避免整体覆盖丢失其他 key
            merged = dict(options)
            try:
                current = get(f"/visualizations/{visualization_id}")
                merged = {**(current.get("options", {}) or {}), **options}
            except Exception:
                pass
            data["options"] = merged
        if not data:
            # 不传字段时返回当前值（提示用户用 get_query 查看）
            return {
                "visualization_id": visualization_id,
                "hint": "未传修改字段。请用 get_query(query_id) 获取查询详情，"
                        "其中 visualizations 字段含所有可视化的当前配置。"
            }
        result = post(f"/visualizations/{visualization_id}", data)
        return {"id": result["id"], "name": result["name"], "options": result.get("options", data.get("options", {})),
                "hint": "已更新。图表配置错误（如 columnMapping 列名不存在）只在渲染时暴露，"
                        "建议用 get_visualization 确认配置合并结果，并在看板页或 screenshot_visualization 核对展示效果。"}

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def delete_visualization(visualization_id: int) -> dict:
        """删除可视化图表。

        Args:
            visualization_id: 可视化 ID
        """
        delete(f"/visualizations/{visualization_id}")
        return {"visualization_id": visualization_id, "status": "deleted"}
