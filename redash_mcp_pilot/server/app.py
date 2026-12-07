#!/usr/bin/env python3
"""FastMCP 应用"""

import os

import anyio
import uvicorn
from starlette.applications import Starlette

from mcp.server.fastmcp import FastMCP
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager

from ..middleware import ApiKeyMiddleware
from ..config import get_mcp_port
from ..tools import (
    register_query_tools,
    register_execution_tools,
    register_visualization_tools,
    register_dashboard_tools,
    register_datasource_tools,
    register_screenshot_tools,
    register_workspace_tools,
    register_help_tools,
)

_INSTRUCTIONS = """Redash MCP v1.2.0 — 40 个 Redash 数据可视化运维工具

⚡ 新用户第一步：调用 redash_help() 查看所有分类，或 redash_help(category="quickstart") 看快速上手指南。

📚 8 大分类（调用 redash_help(category="xxx") 看详情）：
  • datasource     数据源管理（3 个）
  • query          查询管理（8 个，核心）
  • execution      查询执行（4 个：execute_query / execute_sql / get_query_result / list_query_results）
  • visualization  可视化管理（4 个）
  • dashboard      看板管理（9 个，含 update_widget / set_widget_parameters 原地改 widget）
  • workspace      我的工作区（9 个：我的查询/看板、收藏、回收站与恢复）
  • screenshot     截图（2 个，依赖 Playwright，未安装会返回安装指引）
  • help           导航（1 个）

🎯 常见场景速查：
  • 我的查询/看板：list_my_queries() / list_my_dashboards()（只看自己创建的）
  • 我的收藏：list_my_favorite_queries() / list_my_favorite_dashboards()
  • 收藏管理：favorite_query(query_id) / favorite_dashboard(dashboard_id, favorite=False 取消)
  • 回收站与恢复：list_archived_queries() → restore_query(query_id)（delete_query 是软删，可恢复）
  • 找查询：list_queries(search="关键词")
  • 看查询 SQL：get_query(query_id)（返回完整参数定义含 enumOptions）
  • 改 SQL：update_query(query_id, sql="...")
  • 复制查询：fork_query(query_id, new_name="副本")
  • 看板含 SQL：get_dashboard(dashboard_id)；只看布局用 get_dashboard(dashboard_id, compact=True)
  • 执行带源码：execute_query(query_id) — 返回结果含 query_sql，失败返回 Redash 具体错误
  • 临时跑 SQL：execute_sql(data_source_id, sql) — 无需建查询，带安全护栏
  • 改 widget 布局/参数映射：update_widget(widget_id, ...) / set_widget_parameters(widget_id, param_names) — 不用删了重建
  • 改查询参数：set_query_parameters(query_id, params, merge=True) — merge 模式只改指定参数，其他保留

⚠️ 参数 enum 类型：enumOptions 必须是【换行分隔字符串】（如 "安卓\\niOS"），不是 JSON 数组。

⚠️ 铁律：改完必重跑验证。保存成功 ≠ 能跑通——
  • 改 SQL/参数后必须 execute_query 重跑（enum/query 参数配置错误只在执行时暴露）
  • set_query_parameters 默认 merge=True；整体替换必须先确认 would_remove，再传 confirm_replace=True
  • 改 widget 后 get_dashboard(compact=True) 确认布局与映射
  • 改图表配置后 get_visualization 确认合并结果并核对渲染

⚠️ 风险工具：
  • delete_query / delete_dashboard（软删归档，可用 restore_query / restore_dashboard 恢复）
  • remove_widget / delete_visualization（硬删不可恢复；改布局请用 update_widget）

详细文档：调用 redash_help() 查看分类导航。
"""

mcp_server = FastMCP("Redash", instructions=_INSTRUCTIONS)

# 注册所有工具
register_datasource_tools(mcp_server)
register_query_tools(mcp_server)
register_execution_tools(mcp_server)
register_visualization_tools(mcp_server)
register_dashboard_tools(mcp_server)
register_workspace_tools(mcp_server)
register_screenshot_tools(mcp_server)
register_help_tools(mcp_server)


def main():
    session_manager = StreamableHTTPSessionManager(app=mcp_server._mcp_server)
    app = Starlette(
        debug=False,
        routes=[],
        lifespan=lambda app: session_manager.run(),
    )
    app = ApiKeyMiddleware(app, session_manager=session_manager)

    port = get_mcp_port()
    print(f"Starting Redash MCP Server on http://0.0.0.0:{port}")
    config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="info")
    anyio.run(uvicorn.Server(config).serve)
