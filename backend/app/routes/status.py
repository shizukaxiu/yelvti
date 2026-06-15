"""
叶绿体 · 设备状态路由

/api/status        获取设备在线状态、电量、模式等
/api/watering-logs 浇水历史
"""

import time
from datetime import datetime

from flask import Blueprint, jsonify, request

from app.config import get_config
from app.models import db_conn, db_execute_write
from app.utils import api_error_handler

bp = Blueprint("status", __name__, url_prefix="/api")
_config = get_config()


@bp.route("/status", methods=["GET"])
@api_error_handler
def get_status():
    """获取设备当前状态。"""
    now = int(time.time())
    with db_conn() as conn:
        c = conn.cursor()
        c.execute(
            "SELECT * FROM device_status WHERE device_id NOT IN ('mock_state', 'web') ORDER BY timestamp DESC LIMIT 1"
        )
        row = c.fetchone()

        c.execute("SELECT watering_mode FROM config ORDER BY id DESC LIMIT 1")
        cfg_row = c.fetchone()
        watering_mode = cfg_row["watering_mode"] if cfg_row else _config.DEFAULT_WATERING_MODE

        if row:
            row = dict(row)
            online = (now - row["timestamp"]) < 300

            c.execute(
                """SELECT pump_duration, timestamp FROM device_status
                   WHERE pump_trigger = 'manual' AND water_command = 1
                   AND device_id = 'web'
                   AND timestamp > ? ORDER BY timestamp DESC LIMIT 1""",
                (now - 7200,),
            )
            manual_cmd = c.fetchone()

            water_command = bool(row.get("water_command", 0))
            pump_duration = row.get("pump_duration", 0)
            pump_trigger = row.get("pump_trigger", "auto")
            led_status = row.get("led_status", "green")

            if manual_cmd:
                manual_ts = manual_cmd["timestamp"]
                if manual_ts >= row["timestamp"]:
                    water_command = True
                    pump_duration = manual_cmd["pump_duration"]
                    pump_trigger = "manual"
                    led_status = "blue"

            return jsonify(
                {
                    "code": 200,
                    "online": online,
                    "led_status": led_status,
                    "water_command": water_command,
                    "pump_duration": pump_duration,
                    "pump_trigger": pump_trigger,
                    "run_mode": row.get("run_mode", _config.DEFAULT_RUN_MODE),
                    "watering_mode": watering_mode,
                    "last_seen": row["timestamp"],
                }
            )

    return jsonify(
        {
            "code": 200,
            "online": False,
            "led_status": "off",
            "water_command": False,
            "pump_duration": 0,
            "pump_trigger": "auto",
            "run_mode": _config.DEFAULT_RUN_MODE,
            "watering_mode": watering_mode,
        }
    )


@bp.route("/watering-logs", methods=["GET", "DELETE"])
@api_error_handler
def get_watering_logs():
    """返回最近 30 天浇水记录；DELETE 清空。"""
    if request.method == "DELETE":
        with db_conn() as conn:
            db_execute_write(conn, "DELETE FROM watering_logs")
        return jsonify({"code": 200, "msg": "浇水历史已清空"})

    try:
        limit = int(request.args.get("limit", 50))
        if limit < 1 or limit > 200:
            limit = 50
    except ValueError:
        limit = 50

    now = int(time.time())
    month_ago = now - 30 * 86400

    with db_conn() as conn:
        c = conn.cursor()
        c.execute(
            """SELECT triggered_by, reason, pump_duration, executed, soil_before, pwdi_before, timestamp
               FROM watering_logs WHERE timestamp > ? ORDER BY timestamp DESC LIMIT ?""",
            (month_ago, limit),
        )
        rows = c.fetchall()

        day_start = now - now % 86400
        c.execute(
            """SELECT COUNT(*) FROM watering_logs
               WHERE timestamp > ? AND triggered_by = 'auto' AND executed = 1""",
            (day_start,),
        )
        today_count = c.fetchone()[0]

        cooldown_deadline = now - _config.PUMP_COOLDOWN_SEC
        c.execute(
            """SELECT timestamp FROM watering_logs
               WHERE timestamp > ? AND triggered_by = 'auto' AND executed = 1
               ORDER BY timestamp DESC LIMIT 1""",
            (cooldown_deadline,),
        )
        last_row = c.fetchone()
        cooldown_remaining = 0
        if last_row:
            cooldown_remaining = max(0, _config.PUMP_COOLDOWN_SEC - (now - last_row[0]))

    logs = []
    for row in rows:
        logs.append(
            {
                "triggered_by": row["triggered_by"],
                "reason": row["reason"],
                "pump_duration": row["pump_duration"],
                "executed": bool(row["executed"]),
                "soil_before": row["soil_before"],
                "pwdi_before": row["pwdi_before"],
                "timestamp": row["timestamp"],
                "time_str": datetime.fromtimestamp(row["timestamp"]).strftime("%m-%d %H:%M"),
            }
        )

    return jsonify(
        {
            "code": 200,
            "logs": logs,
            "stats": {
                "today_count": today_count,
                "daily_max": _config.PUMP_DAILY_MAX_COUNT,
                "cooldown_remaining_sec": cooldown_remaining,
                "cooldown_seconds": _config.PUMP_COOLDOWN_SEC,
            },
        }
    )
