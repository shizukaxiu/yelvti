"""
叶绿体 · 扩展初始化

集中管理 Flask 扩展、锁、缓存等全局对象，避免循环导入。
"""

import threading

# 数据库写锁：串行化 INSERT/UPDATE/DELETE
_db_write_lock = threading.Lock()

# 大模型建议缓存锁
_advice_cache_lock = threading.Lock()

# 全自动模式延迟保护：切换到 auto 后若干秒内不上传 LLM
_auto_mode_enabled_at = 0


def get_db_write_lock():
    return _db_write_lock


def get_advice_cache_lock():
    return _advice_cache_lock


def get_auto_mode_enabled_at():
    return _auto_mode_enabled_at


def set_auto_mode_enabled_at(timestamp: int):
    global _auto_mode_enabled_at
    _auto_mode_enabled_at = timestamp
