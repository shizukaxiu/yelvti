"""
叶绿体 · 连通性测试路由
"""

import time

from flask import Blueprint, jsonify

bp = Blueprint("ping", __name__, url_prefix="/api")


@bp.route("/ping", methods=["GET", "OPTIONS"])
def ping():
    """ESP32 可用此端点快速测试与后端的网络连通性。"""
    return jsonify({"code": 200, "msg": "pong", "time": int(time.time())})
