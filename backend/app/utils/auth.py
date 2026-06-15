"""
叶绿体 · API 鉴权工具

简单的 API Token 鉴权。未配置 API_TOKEN 时自动放行，
便于开发和本地调试；生产环境请在 .env 中设置 API_TOKEN。
"""

import functools

from flask import jsonify, request

from app.config import get_config


def require_api_token(f):
    """要求请求携带正确的 API Token（Header X-API-Token 或 Query token）。"""

    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        config = get_config()
        if not config.API_TOKEN_REQUIRED:
            return f(*args, **kwargs)

        token = request.headers.get("X-API-Token") or request.args.get("token") or request.form.get("token")
        if not token:
            return jsonify({"code": 401, "msg": "缺少 API Token"}), 401
        if token != config.API_TOKEN:
            return jsonify({"code": 403, "msg": "API Token 无效"}), 403

        return f(*args, **kwargs)

    return wrapper
