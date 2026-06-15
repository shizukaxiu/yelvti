"""
叶绿体 · 配置路由

/api/config     植物类型与位置配置
/api/run-mode   运行模式切换
/api/mode       浇水模式切换（auto / manual）
"""

import time

from flask import Blueprint, jsonify, request

from app.config import get_config
from app.extensions import set_auto_mode_enabled_at
from app.models import db_conn, db_execute_write
from app.services.plant_service import get_plant_by_name
from app.utils import api_error_handler

bp = Blueprint("config", __name__, url_prefix="/api")
_config = get_config()


@bp.route("/config", methods=["POST"])
@api_error_handler
def set_config():
    """保存植物类型与地理位置。"""
    data = request.get_json() or {}
    plant_type = data.get("plant_type", "")
    location = data.get("location", "nanjing")
    lat = data.get("lat", 32.06)
    lon = data.get("lon", 118.78)

    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT run_mode FROM config ORDER BY id DESC LIMIT 1")
        row = c.fetchone()
        run_mode = row["run_mode"] if row else _config.DEFAULT_RUN_MODE
        db_execute_write(
            conn,
            "INSERT INTO config (plant_type, location, lat, lon, run_mode) VALUES (?, ?, ?, ?, ?)",
            (plant_type, location, lat, lon, run_mode),
        )

    plant_detail = get_plant_by_name(plant_type)
    return jsonify(
        {
            "code": 200,
            "msg": "Config saved",
            "plant": plant_detail,
        }
    )


@bp.route("/run-mode", methods=["GET", "POST"])
@api_error_handler
def run_mode_api():
    """读取或设置运行模式（interval / continuous）。"""
    with db_conn() as conn:
        c = conn.cursor()
        if request.method == "POST":
            data = request.get_json() or {}
            mode = data.get("run_mode", "interval")
            if mode not in ("interval", "continuous"):
                return jsonify({"code": 400, "msg": "run_mode must be 'interval' or 'continuous'"}), 400
            db_execute_write(
                conn,
                "UPDATE config SET run_mode = ? WHERE id = (SELECT MAX(id) FROM config)",
                (mode,),
            )
            if c.rowcount == 0:
                db_execute_write(
                    conn,
                    "INSERT INTO config (plant_type, location, run_mode) VALUES ('绿萝', 'nanjing', ?)",
                    (mode,),
                )
            return jsonify({"code": 200, "msg": "Run mode set to " + mode, "run_mode": mode})

        c.execute("SELECT run_mode FROM config ORDER BY id DESC LIMIT 1")
        row = c.fetchone()
        mode = row["run_mode"] if row else _config.DEFAULT_RUN_MODE
        return jsonify({"code": 200, "run_mode": mode})


@bp.route("/mode", methods=["GET", "POST"])
@api_error_handler
def watering_mode_api():
    """读取或设置浇水模式（auto / manual）。"""
    if request.method == "POST":
        data = request.get_json() or {}
        mode = data.get("mode", "manual")
        if mode not in ("auto", "manual"):
            return jsonify({"code": 400, "msg": "Invalid mode"}), 400
        with db_conn() as conn:
            db_execute_write(
                conn,
                "UPDATE config SET watering_mode = ? WHERE id = (SELECT id FROM config ORDER BY id DESC LIMIT 1)",
                (mode,),
            )
        if mode == "auto":
            set_auto_mode_enabled_at(int(time.time()))
            print("[Mode] 切换到 auto 模式，延迟保护启动")
        return jsonify({"code": 200, "msg": f"Mode set to {mode}"})

    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT watering_mode FROM config ORDER BY id DESC LIMIT 1")
        row = c.fetchone()
        mode = row["watering_mode"] if row else _config.DEFAULT_WATERING_MODE
    return jsonify({"code": 200, "mode": mode})
