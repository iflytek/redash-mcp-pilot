#!/usr/bin/env python3
"""帮助与导航工具"""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .screenshot import playwright_available


def register_help_tools(mcp: FastMCP):

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        )
    )
    def redash_help(category: str = "") -> dict:
        """Redash MCP 工具导航与使用指南（v1.2.0）。

        40 个工具按功能分类，帮助 AI 快速找到合适的工具。

        Args:
            category: 分类名称（留空返回所有分类概览）
                - "datasource" - 数据源管理
                - "query" - 查询管理（核心）
                - "execution" - 查询执行（含 ad-hoc SQL、结果分页）
                - "visualization" - 可视化管理
                - "dashboard" - 看板管理（含 widget 原地修改）
                - "workspace" - 我的工作区（我的查询/看板、收藏、回收站恢复）
                - "screenshot" - 截图（依赖 Playwright）
                - "quickstart" - 快速上手指南
        """

        screenshot_ok = playwright_available()
        screenshot_desc = "对看板截图（返回 PNG）"
        if not screenshot_ok:
            screenshot_desc += "【当前不可用：未安装 Playwright，调用会返回安装指引】"

        all_categories = {
            "datasource": {
                "name": "数据源管理",
                "tools": [
                    {"name": "test_connection", "desc": "测试 Redash 连通性", "risk": "只读"},
                    {"name": "list_data_sources", "desc": "列出所有数据源", "risk": "只读"},
                    {"name": "get_schema", "desc": "获取数据源 Schema（表名+字段）", "risk": "只读"},
                ],
                "workflow": "先 test_connection 确认连通，再 list_data_sources 拿 data_source_id",
            },
            "query": {
                "name": "查询管理（核心）",
                "tools": [
                    {"name": "get_query", "desc": "读取查询定义（SQL、完整参数定义含 enumOptions）", "risk": "只读"},
                    {"name": "list_queries", "desc": "搜索/列出查询（支持按名称、标签过滤，支持中文）", "risk": "只读"},
                    {"name": "create_query", "desc": "创建查询", "risk": "写入"},
                    {"name": "update_query", "desc": "更新查询（不传字段时返回当前值）", "risk": "写入"},
                    {"name": "delete_query", "desc": "删除（归档）查询", "risk": "写入"},
                    {"name": "fork_query", "desc": "复制查询（基于已有查询创建副本）", "risk": "写入"},
                    {"name": "set_query_parameters", "desc": "设置查询参数，merge=True 按名合并更新；返回完整参数定义", "risk": "写入"},
                    {"name": "get_query_tags", "desc": "获取所有已使用的标签列表", "risk": "只读"},
                ],
                "workflow": (
                    "1. 查找：list_queries(search='关键词') 或 get_query(query_id)\n"
                    "2. 创建：create_query(name, sql, data_source_id)\n"
                    "3. 修改：update_query(query_id, sql='新SQL')\n"
                    "4. 复制：fork_query(query_id, new_name='副本')\n"
                    "5. 参数化：set_query_parameters(query_id, '[{\"name\":\"日期\",\"type\":\"date\",\"value\":\"d_yesterday\"}]')\n"
                    "6. 只改/加一个参数：set_query_parameters(query_id, '[...]', merge=True) — 其他参数保留\n"
                    "7. 枚举下拉：{\"name\":\"平台\",\"type\":\"enum\",\"enumOptions\":\"安卓\\niOS\",\"value\":\"安卓\"}\n"
                    "   ⚠️ enumOptions 必须是换行分隔字符串，不是 JSON 数组"
                ),
            },
            "execution": {
                "name": "查询执行",
                "tools": [
                    {"name": "execute_query", "desc": "执行查询并等待结果（含 SQL 源码；失败返回 Redash 具体错误）", "risk": "只读"},
                    {"name": "execute_sql", "desc": "直接执行一段 SQL（无需建查询，带安全护栏 strict/warn/off）", "risk": "执行"},
                    {"name": "get_query_result", "desc": "按 query_result_id 分页获取完整结果（max_rows/offset）", "risk": "只读"},
                    {"name": "list_query_results", "desc": "查看历史执行结果（缓存，无需重新执行）", "risk": "只读"},
                ],
                "workflow": (
                    "1. 执行：execute_query(query_id) 或 execute_query(query_id, parameters='{\"日期\":\"2026-01-01\"}')\n"
                    "2. 临时探数：execute_sql(data_source_id=112, sql='SELECT ... LIMIT 10') — 不用建查询\n"
                    "3. 取完整数据：execute 只预览 5 行，用返回的 query_result_id 调 get_query_result(max_rows=100)\n"
                    "4. 查缓存：list_query_results(query_id) — 看上次执行结果，不重新跑\n"
                    "5. 排错：执行失败会返回 Redash 响应体里的具体 message/error"
                ),
            },
            "visualization": {
                "name": "可视化管理",
                "tools": [
                    {"name": "get_visualization", "desc": "读取图表配置（轴、颜色、类型等）", "risk": "只读"},
                    {"name": "create_visualization", "desc": "创建图表（CHART/TABLE/COUNTER/MAP/PIVOT）", "risk": "写入"},
                    {"name": "update_visualization", "desc": "更新图表名称或配置（options 与现有 key 级合并）", "risk": "写入"},
                    {"name": "delete_visualization", "desc": "删除图表", "risk": "写入"},
                ],
                "workflow": (
                    "1. 创建：create_visualization(query_id, 'CHART', '图表名', options)\n"
                    "2. 常用 options:\n"
                    "   - 折线图：{\"globalSeriesType\":\"line\",\"columnMapping\":{\"日期\":\"x\",\"金额\":\"y\"},\"xAxis\":{\"type\":\"category\"}}\n"
                    "   - 柱状图：{\"globalSeriesType\":\"column\",...}\n"
                    "   - 饼图：{\"globalSeriesType\":\"pie\",\"columnMapping\":{\"类型\":\"x\",\"数量\":\"y\"}}\n"
                    "3. 修改：update_visualization(vis_id, options={...}) — 只传要改的 key，其他保留\n"
                    "4. 查看配置：get_visualization(vis_id) 或 get_query(query_id).visualizations"
                ),
            },
            "dashboard": {
                "name": "看板管理",
                "tools": [
                    {"name": "list_dashboards", "desc": "列出看板（支持搜索/分页，看板多时务必翻页）", "risk": "只读"},
                    {"name": "get_dashboard", "desc": "获取看板详情；compact=True 只看布局不含 SQL", "risk": "只读"},
                    {"name": "create_dashboard", "desc": "创建看板", "risk": "写入"},
                    {"name": "update_dashboard", "desc": "更新看板属性（不传字段时返回当前值）", "risk": "写入"},
                    {"name": "delete_dashboard", "desc": "删除（归档）看板", "risk": "写入"},
                    {"name": "add_widget", "desc": "向看板添加 Widget（图表或文本）", "risk": "写入"},
                    {"name": "update_widget", "desc": "原地改 Widget 位置/尺寸/文本/参数映射（ID 不变）", "risk": "写入"},
                    {"name": "set_widget_parameters", "desc": "只改 Widget 的看板级参数映射（ID 不变）", "risk": "写入"},
                    {"name": "remove_widget", "desc": "从看板删除 Widget（硬删；改布局优先用 update_widget）", "risk": "写入"},
                ],
                "workflow": (
                    "1. 创建看板：create_dashboard('看板名')\n"
                    "2. 添加图表：add_widget(dashboard_id, visualization_id, col=0, row=0, size_x=6)\n"
                    "3. 全局参数：add_widget(..., param_names='开始日期,结束日期')\n"
                    "4. 布局：12 列网格，全宽=12, 半宽=6, 三等分=4\n"
                    "5. 查看：get_dashboard(dashboard_id)；只看布局用 compact=True\n"
                    "6. 改布局/参数映射不用删了重建：\n"
                    "   update_widget(widget_id, col=0, row=2, size_x=12) — 改位置尺寸\n"
                    "   set_widget_parameters(widget_id, param_names='开始日期,结束日期') — 改全局参数映射\n"
                    "   widget ID 保持不变"
                ),
            },
            "workspace": {
                "name": "我的工作区（个人资源）",
                "tools": [
                    {"name": "list_my_queries", "desc": "列出我创建的查询（支持搜索分页）", "risk": "只读"},
                    {"name": "list_my_dashboards", "desc": "列出我创建的看板（支持搜索分页）", "risk": "只读"},
                    {"name": "list_my_favorite_queries", "desc": "列出我收藏的查询", "risk": "只读"},
                    {"name": "list_my_favorite_dashboards", "desc": "列出我收藏的看板", "risk": "只读"},
                    {"name": "favorite_query", "desc": "收藏/取消收藏查询", "risk": "写入"},
                    {"name": "favorite_dashboard", "desc": "收藏/取消收藏看板", "risk": "写入"},
                    {"name": "list_archived_queries", "desc": "回收站：列出已归档（软删）的查询", "risk": "只读"},
                    {"name": "restore_query", "desc": "恢复被 delete_query 归档的查询", "risk": "写入"},
                    {"name": "restore_dashboard", "desc": "恢复被 delete_dashboard 归档的看板", "risk": "写入"},
                ],
                "workflow": (
                    "1. 找自己的东西：list_my_queries(search='日报') / list_my_dashboards()\n"
                    "   比 list_queries 全库搜索更精准，适合『我之前写的那个查询在哪』\n"
                    "2. 常用资源收藏：favorite_query(query_id) / favorite_dashboard(dashboard_id)\n"
                    "   取消收藏传 favorite=False\n"
                    "3. 误删恢复（重要）：delete_query / delete_dashboard 都是软删归档，不是真删\n"
                    "   list_archived_queries() 查回收站 → restore_query(query_id) 恢复\n"
                    "   看板误删直接 restore_dashboard(dashboard_id)\n"
                    "   恢复后原有可视化/看板引用仍然有效"
                ),
            },
            "screenshot": {
                "name": "截图（依赖 Playwright）",
                "available": screenshot_ok,
                "tools": [
                    {"name": "screenshot_dashboard", "desc": screenshot_desc, "risk": "只读"},
                    {"name": "screenshot_visualization", "desc": "对单个图表截图（返回 PNG）" + ("" if screenshot_ok else "【当前不可用：未安装 Playwright】"), "risk": "只读"},
                ],
                "workflow": (
                    "需要 Playwright 环境。截图前确保查询已执行过（有缓存数据）。\n"
                    + ("当前环境已安装 Playwright，可直接使用。" if screenshot_ok else
                       "当前环境未安装 Playwright。启用：pip install playwright && playwright install chromium --with-deps，然后重启服务。")
                ),
            },
            "quickstart": {
                "name": "快速上手指南",
                "tools": [],
                "workflow": (
                    "【完整流程：从 SQL 到看板】\n\n"
                    "1. 确认连通\n"
                    "   test_connection()\n\n"
                    "2. 找数据源\n"
                    "   list_data_sources() → 拿到 data_source_id\n\n"
                    "3. 创建查询\n"
                    "   create_query(name='日报', sql='SELECT ...', data_source_id=1)\n\n"
                    "4. 执行查询\n"
                    "   execute_query(query_id) → 确认 SQL 正确（失败会返回 Redash 具体错误）\n\n"
                    "5. 创建图表\n"
                    "   create_visualization(query_id, 'CHART', '趋势图',\n"
                    "       {'globalSeriesType':'line','columnMapping':{'日期':'x','金额':'y'},'xAxis':{'type':'category'}})\n\n"
                    "6. 创建看板\n"
                    "   create_dashboard('我的看板')\n\n"
                    "7. 添加图表到看板\n"
                    "   add_widget(dashboard_id, visualization_id, col=0, row=0, size_x=12)\n\n"
                    "【常见场景】\n"
                    "- 找我自己创建的：list_my_queries(search='日报') / list_my_dashboards()\n"
                    "- 我的收藏夹：list_my_favorite_queries() / list_my_favorite_dashboards()\n"
                    "- 误删了想找回：list_archived_queries() → restore_query(query_id)\n"
                    "- 查找已有查询：list_queries(search='关键词')\n"
                    "- 查看查询 SQL：get_query(query_id)\n"
                    "- 复制并修改查询：fork_query(query_id) → update_query(new_id, sql='...')\n"
                    "- 临时探数不建查询：execute_sql(data_source_id, sql)\n"
                    "- 取完整结果：get_query_result(query_result_id, max_rows=100)\n"
                    "- 查看看板所有 SQL：get_dashboard(dashboard_id)；只看布局：compact=True\n"
                    "- 添加日期筛选器：set_query_parameters + add_widget(param_names='开始日期,结束日期')\n"
                    "- 改 widget 布局/参数：update_widget / set_widget_parameters（ID 不变，不用删了重建）\n"
                    "- 只改一个查询参数：set_query_parameters(query_id, '[{...}]')（默认 merge=True）\n"
                    "- 如确需整体替换：先 merge=False 查看 would_remove，再传 confirm_replace=True；禁止静默删参数\n\n"
                    "【铁律：改完必重跑验证】\n"
                    "任何写入操作保存成功 ≠ 能正常工作，很多错误只在执行/渲染时才暴露：\n"
                    "- 改 SQL / 改参数（update_query / set_query_parameters）→ 必须 execute_query 重跑验证\n"
                    "- enum/query 参数：enumOptions 格式错、queryId 无效，保存时不报错，执行才报 400\n"
                    "- 改 widget（update_widget / set_widget_parameters）→ get_dashboard(compact=True) 确认布局与映射\n"
                    "- 改图表配置（update_visualization）→ get_visualization 确认合并结果，渲染核对效果\n"
                    "- 改已上看板的查询会影响所有引用它的图表，验证通过再交付"
                ),
            },
        }

        if not category:
            return {
                "version": "v1.2.0",
                "total_tools": 40,
                "categories": {
                    k: {
                        "name": v["name"],
                        "tool_count": len(v["tools"]),
                        "description": v["workflow"] if k != "quickstart" else "快速上手指南",
                        **({"available": v["available"]} if "available" in v else {}),
                    }
                    for k, v in all_categories.items()
                },
                "hint": "调用 redash_help(category='xxx') 查看具体分类的工具列表和使用流程",
                "recommended_categories": ["quickstart", "query", "dashboard", "workspace"],
            }

        cat = category.lower()
        if cat not in all_categories:
            return {
                "error": f"未知分类: {category}",
                "available_categories": list(all_categories.keys()),
            }

        info = all_categories[cat]
        result = {
            "category": cat,
            "name": info["name"],
            "tools": info["tools"],
            "workflow": info["workflow"],
            "hint": "根据 risk 字段判断工具安全性：只读（安全）、写入（需确认）",
        }
        if "available" in info:
            result["available"] = info["available"]
        return result
