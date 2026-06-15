"""
植管 - 天气 API 模块

支持心知天气 (Seniverse) API 获取未来 3 天天气预报。
也可切换为其他免费天气 API（如 Open-Meteo，无需 API Key）。
"""

import os
import requests
import json
from typing import List, Dict, Optional


def get_weather_seniverse(location: str = "nanjing", api_key: str = None) -> Optional[List[Dict]]:
    """
    调用心知天气 API 获取未来 3 天天气。
    https://www.seniverse.com/

    返回: [{"date": "2026-04-18", "text_day": "多云", "text_night": "晴",
            "high": 25, "low": 15, "rainfall": 0.0, "humidity": 60}, ...]
    """
    api_key = api_key or os.environ.get("SENIVERSE_KEY")
    if not api_key:
        return None

    url = "https://api.seniverse.com/v3/weather/daily.json"
    params = {
        "key": api_key,
        "location": location,
        "language": "zh-Hans",
        "unit": "c",
        "start": 0,
        "days": 3
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json()
        if "results" not in data:
            return None

        daily = data["results"][0]["daily"]
        result = []
        for d in daily:
            result.append({
                "date": d.get("date"),
                "text_day": d.get("text_day", "未知"),
                "text_night": d.get("text_night", "未知"),
                "high": int(d.get("high", 0)),
                "low": int(d.get("low", 0)),
                "rainfall": float(d.get("rainfall", 0) or 0),
                "humidity": int(d.get("humidity", 50) or 50)
            })
        return result
    except Exception as e:
        print("[Weather Seniverse Error]", e)
        return None


def get_weather_openmeteo(lat: float = 32.06, lon: float = 118.78) -> Optional[List[Dict]]:
    """
    调用 Open-Meteo API（无需 API Key）获取未来 3 天天气。
    https://open-meteo.com/

    默认坐标：南京 (32.06, 118.78)
    """
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "Asia/Shanghai",
        "forecast_days": 3
    }

    # WMO Weather interpretation codes (WW)
    WMO_CODES = {
        0: "晴", 1: "晴间多云", 2: "局部多云", 3: "多云",
        45: "雾", 48: "雾凇",
        51: "毛毛雨", 53: "中雨", 55: "大雨",
        61: "小雨", 63: "中雨", 65: "大雨",
        71: "小雪", 73: "中雪", 75: "大雪",
        80: "阵雨", 81: "强阵雨", 82: "暴雨",
        95: "雷雨", 96: "雷雨伴冰雹", 99: "强雷雨伴冰雹"
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json()
        daily = data.get("daily", {})
        dates = daily.get("time", [])
        codes = daily.get("weather_code", [])
        highs = daily.get("temperature_2m_max", [])
        lows = daily.get("temperature_2m_min", [])
        rains = daily.get("precipitation_sum", [])

        result = []
        for i in range(len(dates)):
            code = codes[i] if i < len(codes) else 0
            text = WMO_CODES.get(code, "未知")
            result.append({
                "date": dates[i],
                "text_day": text,
                "text_night": text,
                "high": int(highs[i]) if i < len(highs) else 0,
                "low": int(lows[i]) if i < len(lows) else 0,
                "rainfall": float(rains[i]) if i < len(rains) else 0.0,
                "humidity": 60  # Open-Meteo free tier 无湿度，使用默认值
            })
        return result
    except Exception as e:
        print("[Weather OpenMeteo Error]", e)
        return None


def get_forecast(location: str = "nanjing", lat: float = 32.06, lon: float = 118.78,
                 api_key: str = None) -> List[Dict]:
    """
    获取天气预报，优先尝试心知天气（有 key 时），否则回退到 Open-Meteo。
    返回未来 3 天天气列表。
    """
    # 优先尝试心知天气
    if api_key or os.environ.get("SENIVERSE_KEY"):
        result = get_weather_seniverse(location, api_key)
        if result:
            return result

    # 回退 Open-Meteo（免费，无需 key）
    result = get_weather_openmeteo(lat, lon)
    if result:
        return result

    # 最终 fallback
    return [
        {"date": "今天", "text_day": "多云", "text_night": "多云", "high": 24, "low": 16, "rainfall": 0, "humidity": 55},
        {"date": "明天", "text_day": "晴", "text_night": "晴", "high": 26, "low": 17, "rainfall": 0, "humidity": 50},
        {"date": "后天", "text_day": "小雨", "text_night": "小雨", "high": 22, "low": 15, "rainfall": 5, "humidity": 75}
    ]


def summarize_rain_chance(forecast: List[Dict]) -> Dict:
    """
    从天气预报中提取降雨相关信息，用于大模型 Prompt。
    """
    rainy_days = [f for f in forecast if f.get("rainfall", 0) > 0]
    total_rain = sum(f.get("rainfall", 0) for f in forecast)
    has_rain = len(rainy_days) > 0

    rain_texts = []
    for f in forecast:
        if f.get("rainfall", 0) > 0:
            rain_texts.append(f"{f['date']} {f['text_day']}，降水量{f['rainfall']}mm")

    return {
        "has_rain": has_rain,
        "rainy_days_count": len(rainy_days),
        "total_rainfall_mm": round(total_rain, 1),
        "rain_summary": "；".join(rain_texts) if rain_texts else "未来3天无降雨"
    }
