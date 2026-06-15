"""
叶绿体 · 天气服务

封装天气数据获取与缓存逻辑。
"""

import json
import time
from typing import Dict, List

from app.config import get_config
from app.models import db_conn, db_execute_write
from app.weather import get_forecast, summarize_rain_chance

_config = get_config()


def get_cached_forecast(
    location: str = None,
    lat: float = None,
    lon: float = None,
) -> List[Dict]:
    """
    获取天气预报，优先使用缓存（默认 1 小时内有效）。
    """
    location = location or _config.DEFAULT_LOCATION
    lat = lat if lat is not None else _config.DEFAULT_LAT
    lon = lon if lon is not None else _config.DEFAULT_LON

    with db_conn() as conn:
        c = conn.cursor()
        now = int(time.time())
        c.execute(
            "SELECT forecast, fetched_at FROM weather_cache WHERE location=? ORDER BY fetched_at DESC LIMIT 1",
            (location,),
        )
        row = c.fetchone()

        if row and (now - row["fetched_at"]) < _config.WEATHER_CACHE_TTL:
            return json.loads(row["forecast"])

        forecast = get_forecast(location, lat, lon, api_key=_config.SENIVERSE_KEY)
        db_execute_write(
            conn,
            "INSERT INTO weather_cache (location, forecast, fetched_at) VALUES (?, ?, ?)",
            (location, json.dumps(forecast, ensure_ascii=False), now),
        )
        return forecast


def get_rain_summary(forecast: List[Dict] = None) -> Dict:
    """获取降雨摘要。"""
    if forecast is None:
        forecast = get_cached_forecast()
    return summarize_rain_chance(forecast)
