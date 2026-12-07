#!/usr/bin/env python3
"""认证与会话管理"""

import contextvars
import json
import urllib.parse
import urllib.request

from .config import get_redash_url

# 每连接 API Key（通过 contextvars 实现会话隔离）
_current_api_key: contextvars.ContextVar[str] = contextvars.ContextVar("_current_api_key")

# 缓存：email -> api_key
_api_key_cache: dict[str, str] = {}


def set_api_key(key: str):
    _current_api_key.set(key)


def get_api_key() -> str:
    """获取当前连接的 API Key"""
    from .config import get_default_api_key
    try:
        return _current_api_key.get()
    except LookupError:
        key = get_default_api_key()
        if not key:
            raise ValueError(
                "未提供 Redash API Key。请在客户端配置 "
                'headers: {"X-Redash-Api-Key": "你的Key"}'
            )
        return key


def login_and_get_api_key(email: str, password: str) -> str:
    """用邮箱密码登录 Redash，返回该用户的 API Key。"""
    if email in _api_key_cache:
        return _api_key_cache[email]

    redash_url = get_redash_url()
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(),
    )

    # 获取 CSRF token
    opener.open(f"{redash_url}/login", timeout=30)
    csrf_token = ""
    for handler in opener.handlers:
        if hasattr(handler, "cookiejar"):
            for c in handler.cookiejar:
                if c.name == "csrf_token":
                    csrf_token = c.value
                    break

    if not csrf_token:
        raise ValueError("无法获取 CSRF token")

    # 登录
    login_data = urllib.parse.urlencode({
        "email": email, "password": password, "csrf_token": csrf_token,
    }).encode()
    login_req = urllib.request.Request(
        f"{redash_url}/login",
        data=login_data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    opener.open(login_req, timeout=30)

    # 获取用户 ID
    resp = opener.open(urllib.request.Request(f"{redash_url}/api/session"), timeout=30)
    session_data = json.loads(resp.read().decode())
    user_id = session_data.get("user", {}).get("id")
    if not user_id:
        raise ValueError(f"登录失败: {email}")

    # 获取 API Key
    resp = opener.open(urllib.request.Request(f"{redash_url}/api/users/{user_id}"), timeout=30)
    user_data = json.loads(resp.read().decode())
    api_key = user_data.get("api_key", "")
    if not api_key:
        raise ValueError(f"用户 {email} 没有 API Key")

    _api_key_cache[email] = api_key
    return api_key
