"""
叶绿体 · 后端入口

启动方式：
    cd backend
    python run.py
"""

from app import create_app
from app.config import get_config
from app.utils import get_local_ip


if __name__ == "__main__":
    config = get_config()
    app = create_app()

    host = "0.0.0.0"
    port = config.FLASK_PORT
    local_ip = get_local_ip()

    print("=" * 50)
    print("🌱 叶绿体 · 智能植物养护平台")
    print("=" * 50)
    print(f"本地访问: http://127.0.0.1:{port}")
    print(f"局域网访问: http://{local_ip}:{port}")
    print("=" * 50)

    app.run(host=host, port=port, debug=config.DEBUG)
