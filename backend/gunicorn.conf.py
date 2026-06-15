"""
叶绿体 · Gunicorn 配置文件

用于 Docker / 生产环境启动。
"""

import os
import sys

# 确保 backend 目录在 Python Path 中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

bind = f"0.0.0.0:{os.environ.get('FLASK_PORT', '5000')}"
workers = int(os.environ.get("GUNICORN_WORKERS", "2"))
worker_class = "sync"
worker_connections = 1000
keepalive = 5
timeout = 30
accesslog = "-"
errorlog = "-"
capture_output = True
enable_stdio_inheritance = True

# 应用入口
from app import create_app

app = create_app()
