#!/usr/bin/env python3
"""数据源管理工具"""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from ..client import get


def register_datasource_tools(mcp: FastMCP):

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def test_connection() -> dict:
        """测试 Redash API 连通性，返回当前用户信息。"""
        result = get("/session")
        return {
            "status": "ok",
            "user": result.get("user", {}).get("name", "unknown"),
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def list_data_sources() -> list:
        """列出所有数据源。"""
        sources = get("/data_sources")
        return [{"id": s["id"], "name": s["name"], "type": s["type"]} for s in sources]

    # A schema cache miss can enqueue work in Redash.
    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def get_schema(data_source_id: int) -> dict:
        """获取数据源的 Schema（表名和字段信息）。

        Args:
            data_source_id: 数据源 ID
        """
        return get(f"/data_sources/{data_source_id}/schema")
