"""
叶绿体 · 摄像头图片路由

/api/capture       接收 ESP32 上传的图片（base64）
/api/images        图片列表
/api/images/<id>   查看单张图片
"""

import time

from flask import Blueprint, Response, jsonify, request, send_file

from app.services.camera_service import (
    delete_image,
    get_image_by_id,
    list_images,
    save_base64_image,
)
from app.utils import api_error_handler, require_api_token

bp = Blueprint("camera", __name__, url_prefix="/api")


@bp.route("/capture", methods=["POST"])
@api_error_handler
@require_api_token
def capture():
    """接收 ESP32 上传的 base64 图片。"""
    data = request.get_json()
    if not data:
        return jsonify({"code": 400, "msg": "No JSON received"}), 400

    image_b64 = data.get("image")
    if not image_b64:
        return jsonify({"code": 400, "msg": "缺少 image 字段"}), 400

    device_id = data.get("device_id", "")
    pot_id = int(data.get("pot_id", 1))
    mime_type = data.get("mime_type", "image/jpeg")
    captured_at = data.get("captured_at") or int(time.time())

    image_id = save_base64_image(image_b64, device_id, pot_id, mime_type, captured_at)
    return jsonify({"code": 200, "msg": "图片已保存", "image_id": image_id})


@bp.route("/images", methods=["GET"])
@api_error_handler
def list_images_route():
    """返回图片列表。"""
    pot_id = request.args.get("pot_id", type=int)
    limit = request.args.get("limit", 50, type=int)
    images = list_images(pot_id=pot_id, limit=limit)
    return jsonify({"code": 200, "images": images})


@bp.route("/images/<int:image_id>", methods=["GET", "DELETE"])
@api_error_handler
def image_detail(image_id):
    """查看或删除单张图片。"""
    if request.method == "DELETE":
        if delete_image(image_id):
            return jsonify({"code": 200, "msg": "图片已删除"})
        return jsonify({"code": 404, "msg": "图片不存在"}), 404

    image = get_image_by_id(image_id)
    if not image:
        return jsonify({"code": 404, "msg": "图片不存在"}), 404

    return Response(
        image["image_data"],
        mimetype=image["mime_type"],
        headers={"Content-Disposition": f"inline; filename=image_{image_id}.jpg"},
    )
