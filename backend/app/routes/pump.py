"""
叶绿体 · 水泵控制路由

/api/pump  手动浇水
"""

import time

from flask import Blueprint, jsonify, request

from app.config import get_config
from app.models import db_conn, db_execute_write
from app.utils import api_error_handler

bp = Blueprint("pump", __name__, url_prefix="/api")
_config = get_config()


@bp.route("/pump", methods=["POST"])
@api_error_handler
def control_pump():
    """手动下发浇水指令。"""
    data = request.get_json()
    if not data:
        return jsonify({"code": 400, "msg": "No JSON received"}), 400

    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT watering_mode FROM config ORDER BY id DESC LIMIT 1")
        mode_row = c.fetchone()
        watering_mode = mode_row["watering_mode"] if mode_row else _config.DEFAULT_WATERING_MODE

        if watering_mode == "auto":
            return (
                jsonify(
                    {
                        "code": 403,
                        "msg": "当前为全自动浇水模式，禁止手动操作。如需手动浇水，请先切换到手动模式。",
                    }
                ),
                403,
            )

        duration = data.get("duration", 5)
        duration = max(1, min(int(duration), 60))
        now = int(time.time())

        c.execute(
            "SELECT battery, led_status, run_mode FROM device_status WHERE device_id NOT IN ('mock_state', 'web') ORDER BY timestamp DESC LIMIT 1"
        )
        row = c.fetchone()
        battery = row["battery"] if row else 100
        led_status = row["led_status"] if row else "blue"
        run_mode = row["run_mode"] if row else _config.DEFAULT_RUN_MODE

        msg = (
            f"手动浇水指令已保存，ESP32 将在下次唤醒时执行（运行 {duration} 秒）"
            if run_mode == "interval"
            else f"手动浇水指令已下发，水泵将运行 {duration} 秒"
        )

        db_execute_write(
            conn,
            """INSERT INTO device_status
               (online, battery, led_status, water_command, pump_duration, pump_trigger, run_mode, device_id, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (1, battery, led_status, 1, duration, "manual", run_mode, "web", now),
        )

    return jsonify(
        {
            "code": 200,
            "msg": msg,
            "command": {
                "water": True,
                "pump_duration": duration,
                "trigger": "manual",
                "run_mode": run_mode,
            },
        }
    )
