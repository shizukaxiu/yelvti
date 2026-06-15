"""
叶绿体 · 模拟数据服务

用于前端演示和测试：在不连接真实硬件时模拟干燥/湿润状态。
模拟数据仅存于内存，不写入数据库。
"""

import random
import time
from datetime import datetime
from typing import Dict, List, Optional

_MOCK_STATE: Optional[str] = None  # 'dry' 或 'wet' 或 None
_MOCK_DATA: Dict[str, List[Dict]] = {}


def set_mock_state(state: Optional[str]) -> None:
    """设置模拟状态，并预生成历史数据。"""
    global _MOCK_STATE, _MOCK_DATA
    if state not in (None, "dry", "wet"):
        raise ValueError("mock state must be None, 'dry' or 'wet'")
    _MOCK_STATE = state
    if state:
        _MOCK_DATA["24h"] = _generate_mock_history(state, duration_minutes=1440)
        _MOCK_DATA["5min"] = _generate_mock_history(state, duration_minutes=5)
    else:
        _MOCK_DATA.clear()


def get_mock_state() -> Optional[str]:
    return _MOCK_STATE


def get_mock_history(duration_key: str = "24h") -> List[Dict]:
    return _MOCK_DATA.get(duration_key, [])


def _generate_mock_history(mode: str, duration_minutes: int) -> List[Dict]:
    """生成模拟历史数据。"""
    now = int(time.time())
    if duration_minutes <= 5:
        interval_sec = 10
        count = 30
    else:
        interval_sec = 3600
        count = 24

    if mode == "dry":
        base_sm = 20.0
        base_temp = 32.0
        base_hum = 35.0
        base_light = 900.0
        base_pwdi = 80.0
        base_vpd = 3.0
    else:
        base_sm = 78.0
        base_temp = 23.0
        base_hum = 70.0
        base_light = 300.0
        base_pwdi = 18.0
        base_vpd = 0.8

    points = []
    for i in range(count):
        ts = now - (count - 1 - i) * interval_sec
        noise = lambda base, var: round(base + random.uniform(-var, var), 1)
        time_fmt = "%H:%M:%S" if duration_minutes <= 5 else "%H:%M"
        points.append(
            {
                "soil_moisture": noise(base_sm, 3.0),
                "temperature": noise(base_temp, 2.0),
                "humidity": noise(base_hum, 5.0),
                "light": noise(base_light, 50.0),
                "pwdi": noise(base_pwdi, 5.0),
                "vpd_kpa": noise(base_vpd, 0.3),
                "timestamp": ts,
                "time_str": datetime.fromtimestamp(ts).strftime(time_fmt),
            }
        )
    return points


def generate_mock_latest(mode: str) -> Dict:
    """生成模拟的最新数据点。"""
    now = int(time.time())
    if mode == "dry":
        return {
            "soil_moisture": round(20.0 + random.uniform(-2, 2), 1),
            "temperature": round(32.0 + random.uniform(-1, 1), 1),
            "humidity": round(35.0 + random.uniform(-3, 3), 1),
            "light": round(900.0 + random.uniform(-30, 30), 1),
            "dry_rate": round(6.5 + random.uniform(-0.5, 0.5), 2),
            "pwdi": round(80.0 + random.uniform(-3, 3), 1),
            "et0_mm_day": round(4.5 + random.uniform(-0.2, 0.2), 2),
            "vpd_kpa": round(3.0 + random.uniform(-0.1, 0.1), 3),
            "urgency_level": "urgent",
            "forecast": [],
            "timestamp": now,
        }
    else:
        return {
            "soil_moisture": round(78.0 + random.uniform(-2, 2), 1),
            "temperature": round(23.0 + random.uniform(-1, 1), 1),
            "humidity": round(70.0 + random.uniform(-3, 3), 1),
            "light": round(300.0 + random.uniform(-30, 30), 1),
            "dry_rate": round(1.0 + random.uniform(-0.3, 0.3), 2),
            "pwdi": round(18.0 + random.uniform(-3, 3), 1),
            "et0_mm_day": round(2.0 + random.uniform(-0.2, 0.2), 2),
            "vpd_kpa": round(0.8 + random.uniform(-0.1, 0.1), 3),
            "urgency_level": "good",
            "forecast": [],
            "timestamp": now,
        }
