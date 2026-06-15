"""
叶绿体 · 设备与花盆管理路由

/api/devices       设备列表
/api/devices/<id>  设备详情/更新
/api/pots          花盆列表/创建
/api/pots/<id>     花盆详情/更新
"""

import time

from flask import Blueprint, jsonify, request

from app.models import db_conn, db_execute_write
from app.utils import api_error_handler

bp = Blueprint("device", __name__, url_prefix="/api")


@bp.route("/devices", methods=["GET"])
@api_error_handler
def list_devices():
    """返回所有设备列表。"""
    with db_conn() as conn:
        c = conn.cursor()
        c.execute(
            """
            SELECT device_id, MAX(timestamp) as last_seen, battery, run_mode
            FROM device_status
            GROUP BY device_id
            ORDER BY last_seen DESC
            """
        )
        rows = c.fetchall()
    return jsonify({"code": 200, "devices": [dict(r) for r in rows]})


@bp.route("/devices/<device_id>", methods=["GET"])
@api_error_handler
def device_detail(device_id):
    """返回指定设备最新状态。"""
    with db_conn() as conn:
        c = conn.cursor()
        c.execute(
            "SELECT * FROM device_status WHERE device_id=? ORDER BY timestamp DESC LIMIT 1",
            (device_id,),
        )
        row = c.fetchone()
    if not row:
        return jsonify({"code": 404, "msg": "设备不存在"}), 404
    return jsonify({"code": 200, "device": dict(row)})


@bp.route("/pots", methods=["GET", "POST"])
@api_error_handler
def pots_route():
    """获取或创建花盆信息。"""
    if request.method == "POST":
        data = request.get_json() or {}
        pot_id = int(data.get("pot_id", 1))
        name = data.get("name", f"花盆 {pot_id}")
        plant_type = data.get("plant_type", "")
        location = data.get("location", "nanjing")
        lat = data.get("lat", 32.06)
        lon = data.get("lon", 118.78)

        with db_conn() as conn:
            c = conn.cursor()
            c.execute("SELECT id FROM pots WHERE pot_id=?", (pot_id,))
            if c.fetchone():
                return jsonify({"code": 409, "msg": f"花盆 {pot_id} 已存在"}), 409
            db_execute_write(
                conn,
                """
                INSERT INTO pots (pot_id, name, plant_type, location, lat, lon, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (pot_id, name, plant_type, location, lat, lon, int(time.time())),
            )
        return jsonify({"code": 200, "msg": "花盆已创建"})

    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM pots ORDER BY pot_id")
        rows = c.fetchall()
    return jsonify({"code": 200, "pots": [dict(r) for r in rows]})


@bp.route("/pots/<int:pot_id>", methods=["GET", "PUT", "DELETE"])
@api_error_handler
def pot_detail(pot_id):
    """获取、更新或删除花盆信息。"""
    if request.method == "DELETE":
        with db_conn() as conn:
            c = conn.cursor()
            c.execute("DELETE FROM pots WHERE pot_id=?", (pot_id,))
            conn.commit()
            if c.rowcount > 0:
                return jsonify({"code": 200, "msg": "花盆已删除"})
        return jsonify({"code": 404, "msg": "花盆不存在"}), 404

    if request.method == "PUT":
        data = request.get_json() or {}
        with db_conn() as conn:
            c = conn.cursor()
            c.execute("SELECT id FROM pots WHERE pot_id=?", (pot_id,))
            if not c.fetchone():
                return jsonify({"code": 404, "msg": "花盆不存在"}), 404
            db_execute_write(
                conn,
                """
                UPDATE pots
                SET name=?, plant_type=?, location=?, lat=?, lon=?
                WHERE pot_id=?
                """,
                (
                    data.get("name"),
                    data.get("plant_type"),
                    data.get("location", "nanjing"),
                    data.get("lat", 32.06),
                    data.get("lon", 118.78),
                    pot_id,
                ),
            )
        return jsonify({"code": 200, "msg": "花盆已更新"})

    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM pots WHERE pot_id=?", (pot_id,))
        row = c.fetchone()
    if not row:
        return jsonify({"code": 404, "msg": "花盆不存在"}), 404
    return jsonify({"code": 200, "pot": dict(row)})
