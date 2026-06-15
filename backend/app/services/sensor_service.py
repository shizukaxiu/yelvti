"""
叶绿体 · 传感器服务

处理传感器数据存储、查询、历史记录等。
"""

import json
import time
from datetime import datetime
from typing import Dict, List, Optional

from app.config import get_config
from app.fusion import fuse_for_advice
from app.models import db_conn, db_execute_write

_config = get_config()


def save_sensor_data(data: Dict, pot_id: int = 1) -> int:
    """
    保存一次传感器上传数据，并返回插入记录的 id。

    data 字段参考 ESP32 上传格式：
        soil_moisture, temperature, humidity, light,
        dry_rate, water_level, battery, led_status, etc.
    """
    sm = data.get("soil_moisture", 0)
    temp = data.get("temperature", 0)
    hum = data.get("humidity", 0)
    light = data.get("light", 0)
    dry_rate = data.get("dry_rate", 0)

    # 计算融合指标
    fusion = fuse_for_advice(sm, temp, hum, light, dry_rate)

    timestamp = data.get("timestamp") or int(time.time())

    with db_conn() as conn:
        c = db_execute_write(
            conn,
            """
            INSERT INTO sensor_data
            (pot_id, soil_moisture, temperature, humidity, light, dry_rate,
             pwdi, et0_mm_day, vpd_kpa, urgency_level, forecast, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pot_id,
                sm,
                temp,
                hum,
                light,
                dry_rate,
                fusion.get("pwdi"),
                fusion.get("et0_mm_day"),
                fusion.get("vpd_kpa"),
                fusion.get("urgency_level"),
                json.dumps([], ensure_ascii=False),
                timestamp,
            ),
        )
        return c.lastrowid


def get_latest_sensor_data(pot_id: int = 1) -> Optional[Dict]:
    """返回指定花盆的最新一条传感器数据。"""
    with db_conn() as conn:
        c = conn.cursor()
        c.execute(
            """
            SELECT pot_id, soil_moisture, temperature, humidity, light, dry_rate,
                   pwdi, et0_mm_day, vpd_kpa, urgency_level, timestamp
            FROM sensor_data
            WHERE pot_id = ?
            ORDER BY timestamp DESC, id DESC
            LIMIT 1
            """,
            (pot_id,),
        )
        row = c.fetchone()
        if not row:
            return None
        return dict(row)


def get_sensor_history(hours: int = 24, points: int = 24, pot_id: int = 1) -> List[Dict]:
    """
    获取指定花盆最近 hours 小时的传感器历史数据，按时间顺序返回最多 points 个点。
    """
    now = int(time.time())
    since = now - hours * 3600

    with db_conn() as conn:
        c = conn.cursor()
        c.execute(
            """
            SELECT pot_id, soil_moisture, temperature, humidity, light, dry_rate,
                   pwdi, et0_mm_day, vpd_kpa, urgency_level, timestamp
            FROM sensor_data
            WHERE pot_id = ? AND timestamp >= ?
            ORDER BY timestamp ASC
            """,
            (pot_id, since),
        )
        rows = c.fetchall()

    if not rows:
        return []

    # 等间距采样
    if len(rows) <= points:
        selected = rows
    else:
        step = len(rows) / points
        selected = [rows[int(i * step)] for i in range(points)]

    result = []
    for r in selected:
        item = dict(r)
        item["time_str"] = datetime.fromtimestamp(item["timestamp"]).strftime("%H:%M")
        result.append(item)
    return result


def get_latest_for_frontend(pot_id: int = 1) -> Optional[Dict]:
    """返回指定花盆前端需要的最新数据格式（包含历史）。"""
    latest = get_latest_sensor_data(pot_id)
    if not latest:
        return None

    latest["time_str"] = datetime.fromtimestamp(latest["timestamp"]).strftime("%H:%M")
    latest["history"] = get_sensor_history(hours=24, points=24, pot_id=pot_id)
    return latest


def save_pots_data(pots: list, base_data: Dict) -> list:
    """
    保存多盆传感器数据。
    返回保存的记录 id 列表。
    """
    ids = []
    if not pots:
        # 兼容单盆旧格式
        ids.append(save_sensor_data(base_data))
        return ids

    for p in pots:
        pot_id = int(p.get("pot_id", 1))
        data = dict(base_data)
        data.update(p)
        data["pot_id"] = pot_id
        ids.append(save_sensor_data(data, pot_id=pot_id))
    return ids


def get_all_latest_sensor_data() -> list:
    """返回每个花盆的最新数据。"""
    with db_conn() as conn:
        c = conn.cursor()
        c.execute(
            """
            SELECT pot_id, MAX(timestamp) as max_ts
            FROM sensor_data
            GROUP BY pot_id
            """
        )
        rows = c.fetchall()

    result = []
    for row in rows:
        latest = get_latest_sensor_data(row["pot_id"])
        if latest:
            result.append(latest)
    return result
