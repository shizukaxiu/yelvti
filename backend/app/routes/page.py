"""
叶绿体 · 页面路由
"""

from flask import Blueprint, render_template

bp = Blueprint("page", __name__)


@bp.route("/")
def index():
    return render_template("index.html")
