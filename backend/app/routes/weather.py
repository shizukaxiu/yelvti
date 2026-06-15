"""
叶绿体 · 天气路由

/api/forecast  获取天气预报与降雨摘要
"""

from flask import Blueprint, jsonify

from app.models import db_conn
from app.services.weather_service import get_cached_forecast, get_rain_summary
from app.utils import api_error_handler

bp = Blueprint("weather", __name__, url_prefix="/api")


@bp.route("/forecast", methods=["GET"])
@api_error_handler
def api_forecast():
    """获取天气预报。"""
    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT location, lat, lon FROM config ORDER BY id DESC LIMIT 1")
        cfg = c.fetchone()

    location = cfg["location"] if cfg else "nanjing"
    lat = cfg["lat"] if cfg else 32.06
    lon = cfg["lon"] if cfg else 118.78

    forecast = get_cached_forecast(location, lat, lon)
    rain_info = get_rain_summary(forecast)

    return jsonify(
        {
            "code": 200,
            "forecast": forecast,
            "rain_summary": rain_info,
        }
    )
