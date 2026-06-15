"""
叶绿体 · 传感器数据路由

/api/data     ESP32 上传数据
/api/latest   获取最新数据与历史
"""

import time

from flask import Blueprint, jsonify, request

from app.config import get_config
from app.models import db_conn, db_execute_write
from app.services import sensor_service
from app.services.advice_service import generate_advice
from app.services.mock_service import generate_mock_latest, get_mock_history, get_mock_state
from app.services.plant_service import get_plant_by_name
from app.utils import api_error_handler, require_api_token

bp = Blueprint("sensor", __name__, url_prefix="/api")
_config = get_config()


@bp.route("/data", methods=["POST"])
@api_error_handler
@require_api_token
def receive_data():
    """接收 ESP32 上传的传感器数据，生成建议并返回控制命令。"""
    data = request.get_json()
    if not data:
        return jsonify({"code": 400, "msg": "No JSON received"}), 400

    pot_id = int(data.get("pot_id", 1))

    # 保存传感器数据（兼容单盆和多盆 pots 数组）
    pots = data.get("pots")
    if pots and isinstance(pots, list):
        sensor_service.save_pots_data(pots, data)
    else:
        sensor_service.save_sensor_data(data, pot_id=pot_id)

    # 获取植物配置
    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT plant_type, run_mode FROM config ORDER BY id DESC LIMIT 1")
        cfg = c.fetchone()
    plant_type = cfg["plant_type"] if cfg else ""
    run_mode = cfg["run_mode"] if cfg else _config.DEFAULT_RUN_MODE
    plant = get_plant_by_name(plant_type)

    # 获取最新数据用于生成建议
    latest = sensor_service.get_latest_sensor_data(pot_id=pot_id)

    # 生成建议
    advice, _ = generate_advice(plant_type, latest)

    # 更新设备状态
    led_status = data.get("led_status", "green")
    battery = data.get("battery", 100)
    water_command = 1 if advice.get("water") else 0
    pump_duration = int(advice.get("pump_duration", 0))

    with db_conn() as conn:
        db_execute_write(
            conn,
            """
            INSERT INTO device_status
            (online, battery, led_status, water_command, pump_duration, pump_trigger, run_mode, device_id, pot_id, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                1,
                battery,
                led_status,
                water_command,
                pump_duration,
                "auto",
                run_mode,
                data.get("device_id", _config.DEFAULT_DEVICE_ID),
                pot_id,
                int(time.time()),
            ),
        )

    # 从配置中读取补光灯/舵机设置，或根据建议推断
    light_on = False
    shade_angle = 0

    return jsonify(
        {
            "code": 200,
            "msg": "OK",
            "command": {
                "water": bool(water_command),
                "pump_duration": pump_duration,
                "pot_id": pot_id,
                "text": advice.get("text", ""),
                "led_status": led_status,
                "light_on": light_on,
                "light_brightness": 255,
                "shade_angle": shade_angle,
            },
            "run_mode": run_mode,
            "sleep_interval_us": 0,
        }
    )


@bp.route("/latest", methods=["GET"])
@api_error_handler
def get_latest():
    """返回最新传感器数据与历史记录。"""
    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT plant_type, run_mode FROM config ORDER BY id DESC LIMIT 1")
        cfg = c.fetchone()

    plant_type = cfg["plant_type"] if cfg else ""
    run_mode = cfg["run_mode"] if cfg else _config.DEFAULT_RUN_MODE
    plant_detail = get_plant_by_name(plant_type)

    # 模拟模式：返回预生成的模拟数据
    mock_state = get_mock_state()
    if mock_state:
        duration_key = "5min" if run_mode == "continuous" else "24h"
        latest_data = generate_mock_latest(mock_state)
        latest_data["time_str"] = time.strftime("%H:%M", time.localtime(latest_data["timestamp"]))
        return jsonify(
            {
                "code": 200,
                "latest": latest_data,
                "history": get_mock_history(duration_key),
                "plant_type": plant_type,
                "plant": plant_detail,
                "mock_mode": mock_state,
                "run_mode": run_mode,
            }
        )

    pot_id = int(request.args.get("pot_id", 1))
    data = sensor_service.get_latest_for_frontend(pot_id=pot_id)

    return jsonify(
        {
            "code": 200,
            "latest": data,
            "history": data.get("history", []) if data else [],
            "plant_type": plant_type,
            "plant": plant_detail,
            "run_mode": run_mode,
        }
    )


@bp.route("/all-latest", methods=["GET"])
@api_error_handler
def get_all_latest():
    """返回所有花盆的最新数据。"""
    rows = sensor_service.get_all_latest_sensor_data()
    return jsonify({"code": 200, "data": rows})
