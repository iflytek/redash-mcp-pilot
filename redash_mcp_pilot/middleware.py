#!/usr/bin/env python3
"""ASGI 中间件 — 从请求头提取凭据"""

from starlette.types import ASGIApp, Receive, Scope, Send

from .auth import set_api_key, login_and_get_api_key


class ApiKeyMiddleware:
    """
    支持两种认证方式（按优先级）：
    1. X-Redash-Api-Key: 直接传入 API Key
    2. X-Redash-Email + X-Redash-Password: 自动登录获取 API Key
    """

    def __init__(self, app: ASGIApp, session_manager=None):
        self.app = app
        self.session_manager = session_manager

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] == "http":
            headers_list = list(scope.get("headers", []))
            headers = dict(headers_list)
            user_key = headers.get(b"x-redash-api-key", b"").decode()

            if not user_key:
                email = headers.get(b"x-redash-email", b"").decode()
                password = headers.get(b"x-redash-password", b"").decode()
                if email and password:
                    user_key = login_and_get_api_key(email, password)

            if user_key:
                set_api_key(user_key)

            # 修补 Accept 头
            accept = headers.get(b"accept", b"").decode()
            accept_types = [t.strip() for t in accept.split(",")]
            needs_fix = (
                not any(t.startswith("application/json") for t in accept_types)
                or not any(t.startswith("text/event-stream") for t in accept_types)
            )
            if needs_fix:
                new_headers = [(k, v) for k, v in headers_list if k != b"accept"]
                new_headers.append((b"accept", b"application/json, text/event-stream"))
                scope["headers"] = new_headers

            # /mcp 请求直接交给 session_manager
            if self.session_manager and scope.get("path") == "/mcp":
                await self.session_manager.handle_request(scope, receive, send)
                return

        await self.app(scope, receive, send)
