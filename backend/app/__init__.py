"""
叶绿体 · Flask 应用工厂
"""

from flask import Flask

from app.config import get_config
from app.models import cleanup_wal_on_startup, init_db, migrate_db


def create_app() -> Flask:
    """创建并配置 Flask 应用实例。"""
    config = get_config()

    app = Flask(
        __name__,
        template_folder=config.TEMPLATE_FOLDER,
        static_folder=config.STATIC_FOLDER,
    )
    app.secret_key = config.SECRET_KEY
    app.config["DEBUG"] = config.DEBUG

    # 启动前清理 WAL 残留
    cleanup_wal_on_startup()

    # 初始化并迁移数据库
    init_db()
    migrate_db()

    # 注册 CORS 响应头
    @app.after_request
    def after_request(response):
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add("Access-Control-Allow-Headers", "Content-Type,Authorization")
        response.headers.add("Access-Control-Allow-Methods", "GET,PUT,POST,DELETE,OPTIONS")
        return response

    # 注册蓝图
    from app.routes import (
        advice,
        camera,
        config as config_bp,
        device,
        llm,
        mock,
        page,
        ping,
        plant,
        pump,
        sensor,
        status,
        weather,
    )

    app.register_blueprint(ping.bp)
    app.register_blueprint(page.bp)
    app.register_blueprint(sensor.bp)
    app.register_blueprint(status.bp)
    app.register_blueprint(plant.bp)
    app.register_blueprint(weather.bp)
    app.register_blueprint(config_bp.bp)
    app.register_blueprint(pump.bp)
    app.register_blueprint(advice.bp)
    app.register_blueprint(llm.bp)
    app.register_blueprint(mock.bp)
    app.register_blueprint(camera.bp)
    app.register_blueprint(device.bp)

    return app
