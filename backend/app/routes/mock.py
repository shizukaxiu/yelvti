"""
叶绿体 · 模拟数据路由

/api/mock-dry    切换到干燥模拟
/api/mock-wet    切换到湿润模拟
/api/mock-reset  清除模拟状态
"""

from flask import Blueprint, jsonify

from app.services.mock_service import generate_mock_latest, get_mock_history, get_mock_state, set_mock_state
from app.utils import api_error_handler

bp = Blueprint("mock", __name__, url_prefix="/api")


@bp.route("/mock", methods=["POST"])
@api_error_handler
def mock_deprecated():
    """旧版模拟接口已废弃。"""
    return jsonify({"code": 410, "msg": "该接口已废弃，请使用 /api/mock-dry 或 /api/mock-wet"}), 410


@bp.route("/mock-dry", methods=["POST"])
@api_error_handler
def mock_dry():
    """切换到干燥模拟状态。"""
    set_mock_state("dry")
    return jsonify(
        {
            "code": 200,
            "msg": "模拟干燥状态已启用",
            "mock_mode": "dry",
            "latest": generate_mock_latest("dry"),
            "history": get_mock_history("24h"),
        }
    )


@bp.route("/mock-wet", methods=["POST"])
@api_error_handler
def mock_wet():
    """切换到湿润模拟状态。"""
    set_mock_state("wet")
    return jsonify(
        {
            "code": 200,
            "msg": "模拟湿润状态已启用",
            "mock_mode": "wet",
            "latest": generate_mock_latest("wet"),
            "history": get_mock_history("24h"),
        }
    )


@bp.route("/mock-reset", methods=["POST"])
@api_error_handler
def mock_reset():
    """清除模拟状态。"""
    set_mock_state(None)
    return jsonify({"code": 200, "msg": "模拟状态已清除", "mock_mode": None})


@bp.route("/mock-state", methods=["GET"])
@api_error_handler
def mock_state():
    """获取当前模拟状态。"""
    state = get_mock_state()
    result = {"code": 200, "mock_mode": state}
    if state:
        result["latest"] = generate_mock_latest(state)
        result["history"] = get_mock_history("24h")
    return jsonify(result)
