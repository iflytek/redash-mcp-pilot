#!/usr/bin/env python3
"""配置管理"""

import os


def get_redash_url() -> str:
    url = os.environ.get("REDASH_URL", "")
    if not url:
        raise ValueError("REDASH_URL environment variable is not set")
    return url.rstrip("/")


def get_public_url() -> str:
    return os.environ.get(
        "REDASH_PUBLIC_URL", os.environ.get("REDASH_URL", "")
    ).rstrip("/")


def get_default_api_key() -> str:
    return os.environ.get("REDASH_API_KEY", "")


def get_mcp_port() -> int:
    return int(os.environ.get("MCP_PORT", "8000"))


def get_api_timeout() -> int:
    return int(os.environ.get("REDASH_API_TIMEOUT", "120"))
