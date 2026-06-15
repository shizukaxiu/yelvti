"""
叶绿体 · 大模型配置路由

/api/llm-config  读取/保存 LLM 配置
"""

import time

from flask import Blueprint, jsonify, request

from app.config import get_config
from app.models import db_conn, db_execute_write
from app.utils import api_error_handler

bp = Blueprint("llm", __name__, url_prefix="/api")
_config = get_config()

LLM_PRESETS = {
    "qwen": {
        "name": "通义千问（阿里）",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-turbo",
    },
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "baidu": {
        "name": "百度千帆（OpenAI兼容）",
        "base_url": "https://qianfan.baidubce.com/v2",
        "model": "ernie-speed",
    },
    "openai": {
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-3.5-turbo",
    },
    "doubao": {
        "name": "火山引擎（豆包）",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "model": "doubao-lite-4k",
    },
    "kimi": {
        "name": "Kimi（月之暗面）",
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-8k",
    },
    "custom": {
        "name": "自定义",
        "base_url": "",
        "model": "",
    },
}


def _mask_key(key):
    if not key:
        return ""
    if len(key) <= 8:
        return "****"
    return key[:4] + "****" + key[-4:]


@bp.route("/llm-config", methods=["GET", "POST"])
@api_error_handler
def llm_config():
    """读取或保存大模型配置。"""
    if request.method == "POST":
        data = request.get_json() or {}
        provider = data.get("provider", "custom")
        api_key = data.get("api_key", "")
        base_url = data.get("base_url", "")
        model = data.get("model", "")
        enabled = 1 if data.get("enabled", True) else 0

        preset = LLM_PRESETS.get(provider, LLM_PRESETS["custom"])
        if not base_url and preset["base_url"]:
            base_url = preset["base_url"]
        if not model and preset["model"]:
            model = preset["model"]

        with db_conn() as conn:
            c = conn.cursor()
            if api_key in ("__KEEP_OLD__", ""):
                c.execute("SELECT api_key FROM llm_config ORDER BY id DESC LIMIT 1")
                old_row = c.fetchone()
                if old_row and old_row["api_key"]:
                    api_key = old_row["api_key"]

            db_execute_write(conn, "DELETE FROM llm_config")
            db_execute_write(
                conn,
                """INSERT INTO llm_config (provider, api_key, base_url, model, enabled, timestamp)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (provider, api_key, base_url, model, enabled, int(time.time())),
            )
        return jsonify({"code": 200, "msg": "LLM 配置已保存"})

    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM llm_config ORDER BY id DESC LIMIT 1")
        row = c.fetchone()

    if row:
        return jsonify(
            {
                "code": 200,
                "config": {
                    "provider": row["provider"],
                    "base_url": row["base_url"],
                    "model": row["model"],
                    "api_key_masked": _mask_key(row["api_key"]),
                    "has_key": bool(row["api_key"]),
                    "enabled": bool(row["enabled"]),
                },
                "presets": LLM_PRESETS,
            }
        )

    return jsonify({"code": 200, "config": None, "presets": LLM_PRESETS})
