"""
叶绿体 · 通用工具函数
"""

import functools
import socket
import traceback
from typing import Callable

from flask import jsonify


def api_error_handler(f: Callable) -> Callable:
    """
    API 异常兜底装饰器。
    捕获未处理异常，返回统一 JSON 错误响应，避免暴露 HTML 500 页面。
    """

    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except Exception as e:
            print(f"[API Error] {f.__name__}: {e}")
            traceback.print_exc()
            return jsonify({"code": 500, "msg": "服务器内部错误，请稍后重试"}), 500

    return wrapper


def get_local_ip() -> str:
    """获取本机局域网 IP，用于启动时提示访问地址。"""
    try:
        # 方法 1：通过 UDP 连接外部地址推断本地 IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        # 方法 2：解析主机名
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"
