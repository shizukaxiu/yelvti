"""
叶绿体 · 浇水建议路由

/api/advice          获取当前建议
/api/advice/refresh  强制刷新建议
"""

from flask import Blueprint, jsonify

from app.config import get_config
from app.models import db_conn
from app.services.advice_service import clear_advice_cache, generate_advice
from app.services.mock_service import generate_mock_latest, get_mock_state
from app.services.plant_service import get_plant_by_name
from app.services.sensor_service import get_latest_sensor_data
from app.services.weather_service import get_cached_forecast
from app.utils import api_error_handler

bp = Blueprint("advice", __name__, url_prefix="/api")
_config = get_config()


def _load_config():
    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT plant_type, location, lat, lon FROM config ORDER BY id DESC LIMIT 1")
        return c.fetchone()


@bp.route("/advice", methods=["GET"])
@api_error_handler
def get_advice():
    """获取当前植物浇水建议。"""
    cfg = _load_config()
    plant_type = cfg["plant_type"] if cfg else ""
    plant = get_plant_by_name(plant_type)
    plant_name = plant_type if plant else "植物"

    forecast = get_cached_forecast(
        cfg["location"] if cfg else "nanjing",
        cfg["lat"] if cfg else 32.06,
        cfg["lon"] if cfg else 118.78,
    )

    mock_state = get_mock_state()
    if mock_state:
        row = generate_mock_latest(mock_state)
        advice, error = generate_advice(plant_name, row, forecast)
        advice["plant"] = plant_name
        return jsonify(
            {
                "code": 200,
                "advice": advice,
                "plant": plant,
                "llm_error": error,
                "mock_mode": mock_state,
            }
        )

    latest = get_latest_sensor_data()
    advice, error = generate_advice(plant_name, latest, forecast)
    advice["plant"] = plant_name

    return jsonify(
        {
            "code": 200,
            "advice": advice,
            "plant": plant,
            "llm_error": error,
        }
    )


@bp.route("/advice/refresh", methods=["POST"])
@api_error_handler
def refresh_advice():
    """强制清空缓存并重新生成建议。"""
    clear_advice_cache()

    cfg = _load_config()
    plant_type = cfg["plant_type"] if cfg else ""
    plant = get_plant_by_name(plant_type)
    plant_name = plant_type if plant else "植物"

    forecast = get_cached_forecast(
        cfg["location"] if cfg else "nanjing",
        cfg["lat"] if cfg else 32.06,
        cfg["lon"] if cfg else 118.78,
    )

    mock_state = get_mock_state()
    if mock_state:
        row = generate_mock_latest(mock_state)
        advice, error = generate_advice(plant_name, row, forecast, force_refresh=True)
        advice["plant"] = plant_name
        return jsonify(
            {
                "code": 200,
                "advice": advice,
                "plant": plant,
                "llm_error": error,
                "mock_mode": mock_state,
                "cached": False,
            }
        )

    latest = get_latest_sensor_data()
    advice, error = generate_advice(plant_name, latest, forecast, force_refresh=True)
    advice["plant"] = plant_name

    return jsonify(
        {
            "code": 200,
            "advice": advice,
            "plant": plant,
            "llm_error": error,
            "cached": False,
        }
    )
