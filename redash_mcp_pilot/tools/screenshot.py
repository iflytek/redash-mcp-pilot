#!/usr/bin/env python3
"""截图工具（依赖 Playwright，默认 Docker 镜像未安装）"""

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.utilities.types import Image
from mcp.types import ToolAnnotations

from ..client import get
from ..auth import get_api_key
from ..config import get_redash_url

_INSTALL_GUIDE = (
    "截图功能依赖 Playwright，当前环境未安装，无法使用。\n"
    "启用方式（在 MCP server 所在容器/机器上执行）：\n"
    "  1. pip install playwright\n"
    "  2. playwright install chromium --with-deps\n"
    "  3. 重启 redash-mcp 服务\n"
    "Docker 部署时可在 Dockerfile 的 pip install 之后追加：\n"
    "  RUN pip install playwright && playwright install chromium --with-deps\n"
    "（注意会显著增大镜像体积并需要系统依赖，故默认镜像不携带。）"
)


def playwright_available() -> bool:
    try:
        import playwright.async_api  # noqa: F401
        return True
    except ImportError:
        return False


def _require_playwright():
    if not playwright_available():
        raise RuntimeError(_INSTALL_GUIDE)


def register_screenshot_tools(mcp: FastMCP):

    async def _playwright_screenshot(url: str, width: int) -> bytes:
        _require_playwright()
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            raise RuntimeError(_INSTALL_GUIDE)
        async with async_playwright() as p:
            try:
                browser = await p.chromium.launch(args=["--no-sandbox"])
            except Exception as e:
                raise RuntimeError(
                    f"Playwright 已安装但 Chromium 浏览器启动失败: {e}\n"
                    f"请执行 playwright install chromium --with-deps 安装浏览器后重启服务。"
                )
            page = await browser.new_page(viewport={"width": width, "height": 900})
            await page.goto(url, wait_until="networkidle", timeout=60000)
            await page.wait_for_timeout(10000)
            png_bytes = await page.screenshot(full_page=True)
            await browser.close()
        return png_bytes

    # The Redash embed page can execute the saved query on a cache miss.
    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    async def screenshot_dashboard(dashboard_id: int, width: int = 1400) -> Image:
        """对看板截图。【依赖 Playwright，未安装时会返回明确的安装指引】

        Args:
            dashboard_id: 看板 ID
            width: 截图宽度（默认 1400）
        """
        _require_playwright()
        redash_url = get_redash_url()
        api_key = get_api_key()
        dashboard = get(f"/dashboards/{dashboard_id}")
        for w in dashboard.get("widgets", []):
            vis = w.get("visualization")
            if vis:
                query_id = vis.get("query", {}).get("id")
                vis_id = vis.get("id")
                if query_id and vis_id:
                    url = f"{redash_url}/embed/query/{query_id}/visualization/{vis_id}?api_key={api_key}"
                    return Image(data=await _playwright_screenshot(url, width), format="png")
        raise ValueError(f"Dashboard {dashboard_id} has no visualizations")

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        )
    )
    async def screenshot_visualization(query_id: int, visualization_id: int, width: int = 1400) -> Image:
        """对单个可视化图表截图。【依赖 Playwright，未安装时会返回明确的安装指引】

        Args:
            query_id: 查询 ID
            visualization_id: 可视化 ID
            width: 截图宽度（默认 1400）
        """
        _require_playwright()
        redash_url = get_redash_url()
        api_key = get_api_key()
        url = f"{redash_url}/embed/query/{query_id}/visualization/{visualization_id}?api_key={api_key}"
        return Image(data=await _playwright_screenshot(url, width), format="png")
