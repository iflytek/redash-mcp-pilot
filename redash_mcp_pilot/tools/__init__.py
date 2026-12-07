#!/usr/bin/env python3
"""工具注册入口"""

from .query import register_query_tools
from .execution import register_execution_tools
from .visualization import register_visualization_tools
from .dashboard import register_dashboard_tools
from .datasource import register_datasource_tools
from .screenshot import register_screenshot_tools
from .workspace import register_workspace_tools
from .help import register_help_tools

__all__ = [
    "register_query_tools",
    "register_execution_tools",
    "register_visualization_tools",
    "register_dashboard_tools",
    "register_datasource_tools",
    "register_screenshot_tools",
    "register_workspace_tools",
    "register_help_tools",
]
