"""
叶绿体 · 植物路由

/api/plants       搜索/列表
/api/plants/<name> 详情
"""

from flask import Blueprint, jsonify, request

from app.services.plant_service import (
    get_all_plants,
    get_categories,
    get_plant_by_name,
    get_plants_by_category,
    search_plants,
)
from app.utils import api_error_handler

bp = Blueprint("plant", __name__, url_prefix="/api")


@bp.route("/plants", methods=["GET"])
@api_error_handler
def list_plants():
    """返回植物列表，支持关键词搜索和分类筛选。"""
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()

    if category:
        results = get_plants_by_category(category)
    else:
        results = get_all_plants()

    if q:
        results = [p for p in results if q in p["name"] or q in p["desc"] or q in p["category"]]

    return jsonify(
        {
            "code": 200,
            "plants": results,
            "categories": get_categories(),
        }
    )


@bp.route("/plants/<name>", methods=["GET"])
@api_error_handler
def plant_detail(name):
    """根据名称返回植物详情。"""
    plant = get_plant_by_name(name)
    if not plant:
        return jsonify({"code": 404, "msg": "Plant not found"}), 404
    return jsonify({"code": 200, "plant": plant})
