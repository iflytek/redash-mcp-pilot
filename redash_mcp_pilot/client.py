#!/usr/bin/env python3
"""HTTP 客户端封装"""

import json
import urllib.error
import urllib.request

from .config import get_redash_url, get_api_timeout
from .auth import get_api_key


class RedashApiError(RuntimeError):
    """Redash API 错误，包含 HTTP 状态码与 Redash 响应体中的错误详情。"""

    def __init__(self, status: int, message: str, detail: str = ""):
        self.status = status
        self.detail = detail
        text = f"Redash API HTTP {status}: {message}"
        if detail and detail not in message:
            text += f" | detail: {detail}"
        super().__init__(text)


def _extract_error_detail(raw: str) -> str:
    """从 Redash 错误响应体中提取 message/error 等关键信息。"""
    raw = (raw or "").strip()
    if not raw:
        return ""
    try:
        body = json.loads(raw)
    except (ValueError, TypeError):
        # 非 JSON（如 nginx HTML 错误页），截断返回
        return raw[:500]
    if isinstance(body, dict):
        for key in ("message", "error", "error_message", "detail"):
            val = body.get(key)
            if val:
                return str(val) if not isinstance(val, (dict, list)) else json.dumps(val, ensure_ascii=False)
        # job 失败时错误藏在 job.error 里
        job = body.get("job")
        if isinstance(job, dict) and job.get("error"):
            return str(job["error"])
        return json.dumps(body, ensure_ascii=False)[:500]
    return str(body)[:500]


def api_request(method: str, path: str, data: dict | None = None) -> dict:
    """发送 HTTP 请求到 Redash API。

    失败时抛出 RedashApiError，包含 Redash 响应体里的 message/error 详情，
    便于区分参数定义错误、SQL 错误、权限错误等。

    Args:
        method: HTTP 方法（GET/POST/PUT/DELETE）
        path: API 路径（如 /queries/123）
        data: 请求体 JSON 数据
    """
    url = get_redash_url()
    api_key = get_api_key()
    full_url = f"{url}/api{path}"
    headers = {
        "Authorization": f"Key {api_key}",
        "Content-Type": "application/json",
    }
    body = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(full_url, data=body, headers=headers, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=get_api_timeout()) as resp:
            raw = resp.read().decode("utf-8")
            if not raw:
                return {}
            try:
                return json.loads(raw)
            except ValueError:
                # 部分 Redash 版本不支持的 API 会返回 SPA HTML 页面（HTTP 200）
                raise RedashApiError(
                    resp.status, f"{method} {path} 返回了非 JSON 响应（该 Redash 版本可能不支持此 API）",
                    raw[:200],
                )
    except urllib.error.HTTPError as e:
        raw = ""
        try:
            raw = e.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        detail = _extract_error_detail(raw)
        raise RedashApiError(e.code, f"{method} {path} -> {e.reason}", detail) from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"无法连接 Redash ({url}): {e.reason}") from e


def get(path: str) -> dict:
    return api_request("GET", path)


def post(path: str, data: dict) -> dict:
    return api_request("POST", path, data)


def delete(path: str) -> dict:
    return api_request("DELETE", path)


def put(path: str, data: dict) -> dict:
    return api_request("PUT", path, data)
