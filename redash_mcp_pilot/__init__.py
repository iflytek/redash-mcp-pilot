#!/usr/bin/env python3
"""Redash MCP Server — 模块化架构"""

from .server.app import mcp_server, main

__all__ = ["mcp_server", "main"]
