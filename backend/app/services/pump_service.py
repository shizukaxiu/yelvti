"""
叶绿体 · 水泵服务

封装浇水冷却保护、日志记录等逻辑。
"""

import time
import traceback
from typing import Tuple

from app.config import get_config
from app.models import db_conn, db_execute_write

_config = get_config()


def check_pump_cooldown() -> Tuple[bool, str]:
    """
    检查水泵是否处于冷却期。
    返回 (can_run: bool, reason: str)。
    """
    with db_conn() as conn:
        c = conn.cursor()
        now = int(time.time())

        cooldown_deadline = now - _config.PUMP_COOLDOWN_SEC
        c.execute(
            """SELECT COUNT(*) FROM watering_logs
               WHERE timestamp > ? AND triggered_by = 'auto' AND executed = 1""",
            (cooldown_deadline,),
        )
        recent_count = c.fetchone()[0]
        if recent_count > 0:
            return False, f"冷却保护：{_config.PUMP_COOLDOWN_SEC}秒内已浇过水"

        day_start = now - now % 86400
        c.execute(
            """SELECT COUNT(*) FROM watering_logs
               WHERE timestamp > ? AND triggered_by = 'auto' AND executed = 1""",
            (day_start,),
        )
        daily_count = c.fetchone()[0]
        if daily_count >= _config.PUMP_DAILY_MAX_COUNT:
            return False, f"日限保护：今日已自动浇水 {daily_count} 次，达到上限"

        return True, ""


def record_watering(
    triggered_by: str,
    reason: str,
    duration: int,
    executed: bool,
    soil_before: float,
    pwdi_before: float,
    timestamp: int = None,
) -> None:
    """记录一次浇水事件。"""
    try:
        ts = timestamp if timestamp is not None else int(time.time())
        with db_conn() as conn:
            db_execute_write(
                conn,
                """INSERT INTO watering_logs
                   (triggered_by, reason, pump_duration, executed, soil_before, pwdi_before, timestamp)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    triggered_by,
                    reason,
                    duration,
                    1 if executed else 0,
                    soil_before,
                    pwdi_before,
                    ts,
                ),
            )
        print(
            f"[Watering] 浇水记录已写入: triggered_by={triggered_by}, "
            f"duration={duration}s, soil_before={soil_before}, timestamp={ts}"
        )
    except Exception as e:
        print(f"[Watering] 浇水记录写入失败: {e}")
        traceback.print_exc()
