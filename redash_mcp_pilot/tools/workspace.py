#!/usr/bin/env python3
"""个人工作区工具 — 我的查询/看板、收藏、归档回收站"""

import urllib.parse

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from ..client import get, post, delete
from ..config import get_public_url

def _query_brief(q: dict) -> dict:
    return {
        "id": q.get("id"),
        "name": q.get("name"),
        "data_source_id": q.get("data_source_id"),
        "tags": q.get("tags", []),
        "is_archived": q.get("is_archived", False),
        "is_draft": q.get("is_draft", False),
        "created_at": q.get("created_at"),
        "updated_at": q.get("updated_at"),
    }


def _dashboard_brief(d: dict) -> dict:
    public_url = get_public_url()
    return {
        "id": d.get("id"),
        "name": d.get("name"),
        "slug": d.get("slug"),
        "url": f"{public_url}/dashboards/{d.get('id')}",
        "tags": d.get("tags", []),
        "is_archived": d.get("is_archived", False),
        "is_draft": d.get("is_draft", False),
        "created_at": d.get("created_at"),
        "updated_at": d.get("updated_at"),
    }


def _paged(path: str, page: int, page_size: int, search: str = "") -> dict:
    qs = [("page", page), ("page_size", page_size)]
    if search:
        qs.append(("q", search))
    return get(f"{path}?{urllib.parse.urlencode(qs)}")


def register_workspace_tools(mcp: FastMCP):

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def list_my_queries(search: str = "", page: int = 1, page_size: int = 25) -> dict:
        """列出【我创建的】查询（当前 API Key 所属用户）。

        用于"我之前写的那个查询在哪"这类场景，比 list_queries 全库搜索更精准。
        注意：只返回未归档的查询；要找被删除（归档）的，用 list_archived_queries。

        Args:
            search: 按名称搜索（留空列出全部），支持中文
            page: 页码（从 1 开始）
            page_size: 每页条数
        """
        result = _paged("/queries/my", page, page_size, search)
        items = result.get("results", []) if isinstance(result, dict) else []
        return {
            "count": result.get("count", len(items)) if isinstance(result, dict) else len(items),
            "page": page,
            "page_size": page_size,
            "queries": [_query_brief(q) for q in items],
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def list_my_dashboards(search: str = "", page: int = 1, page_size: int = 25) -> dict:
        """列出【我创建的】看板（当前 API Key 所属用户）。

        Args:
            search: 按名称搜索（留空列出全部），支持中文
            page: 页码（从 1 开始）
            page_size: 每页条数
        """
        result = _paged("/dashboards/my", page, page_size, search)
        items = result.get("results", []) if isinstance(result, dict) else []
        return {
            "count": result.get("count", len(items)) if isinstance(result, dict) else len(items),
            "page": page,
            "page_size": page_size,
            "dashboards": [_dashboard_brief(d) for d in items],
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def list_my_favorite_queries(page: int = 1, page_size: int = 25) -> dict:
        """列出我收藏的查询。

        Args:
            page: 页码（从 1 开始）
            page_size: 每页条数
        """
        result = _paged("/queries/favorites", page, page_size)
        items = result.get("results", []) if isinstance(result, dict) else []
        return {
            "count": result.get("count", len(items)) if isinstance(result, dict) else len(items),
            "page": page,
            "page_size": page_size,
            "queries": [_query_brief(q) for q in items],
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def list_my_favorite_dashboards(page: int = 1, page_size: int = 25) -> dict:
        """列出我收藏的看板。

        Args:
            page: 页码（从 1 开始）
            page_size: 每页条数
        """
        result = _paged("/dashboards/favorites", page, page_size)
        items = result.get("results", []) if isinstance(result, dict) else []
        return {
            "count": result.get("count", len(items)) if isinstance(result, dict) else len(items),
            "page": page,
            "page_size": page_size,
            "dashboards": [_dashboard_brief(d) for d in items],
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def favorite_query(query_id: int, favorite: bool = True) -> dict:
        """收藏 / 取消收藏查询。

        Args:
            query_id: 查询 ID
            favorite: True=收藏（默认），False=取消收藏
        """
        path = f"/queries/{query_id}/favorite"
        if favorite:
            post(path, {})
        else:
            delete(path)
        return {
            "query_id": query_id,
            "favorite": favorite,
            "status": "favorited" if favorite else "unfavorited",
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def favorite_dashboard(dashboard_id: int, favorite: bool = True) -> dict:
        """收藏 / 取消收藏看板。

        Args:
            dashboard_id: 看板 ID
            favorite: True=收藏（默认），False=取消收藏
        """
        path = f"/dashboards/{dashboard_id}/favorite"
        if favorite:
            post(path, {})
        else:
            delete(path)
        return {
            "dashboard_id": dashboard_id,
            "favorite": favorite,
            "status": "favorited" if favorite else "unfavorited",
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        )
    )
    def list_archived_queries(page: int = 1, page_size: int = 25) -> dict:
        """列出已归档（被 delete_query 软删）的查询 — 相当于回收站。

        delete_query 只是归档而非真删，误删后可在这里找到，再用 restore_query 恢复。

        Args:
            page: 页码（从 1 开始）
            page_size: 每页条数
        """
        result = _paged("/queries/archive", page, page_size)
        items = result.get("results", []) if isinstance(result, dict) else []
        return {
            "count": result.get("count", len(items)) if isinstance(result, dict) else len(items),
            "page": page,
            "page_size": page_size,
            "queries": [_query_brief(q) for q in items],
            "hint": "误删的查询用 restore_query(query_id) 可恢复（恢复后原有可视化/看板引用仍然有效）。",
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def restore_query(query_id: int) -> dict:
        """恢复被 delete_query 归档的查询（取消归档）。

        Args:
            query_id: 查询 ID
        """
        result = post(f"/queries/{query_id}", {"is_archived": False})
        return {
            "id": result.get("id", query_id),
            "name": result.get("name"),
            "is_archived": result.get("is_archived", False),
            "status": "restored",
            "hint": f"查询已恢复。建议 execute_query(query_id={query_id}) 重跑一次，"
                    f"确认归档期间依赖的表/权限仍然可用。",
        }

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    def restore_dashboard(dashboard_id: int) -> dict:
        """恢复被 delete_dashboard 归档的看板（取消归档）。

        Args:
            dashboard_id: 看板 ID
        """
        result = post(f"/dashboards/{dashboard_id}", {"is_archived": False})
        public_url = get_public_url()
        return {
            "id": result.get("id", dashboard_id),
            "name": result.get("name"),
            "is_archived": result.get("is_archived", False),
            "url": f"{public_url}/dashboards/{result.get('id', dashboard_id)}",
            "status": "restored",
            "hint": f"看板已恢复。建议 get_dashboard(dashboard_id={dashboard_id}, compact=True) "
                    f"确认 widget 布局和参数映射完好。",
        }
