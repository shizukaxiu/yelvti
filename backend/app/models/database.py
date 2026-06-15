"""
叶绿体 · 数据库访问层

封装 SQLite 连接、事务、迁移等底层操作。
业务代码统一通过 db_conn() 上下文获取连接。
"""

import sqlite3
import traceback
from contextlib import contextmanager
from pathlib import Path

from app.config import get_config
from app.extensions import get_db_write_lock

_config = get_config()


def get_db_connection():
    """创建并返回一个已配置 row_factory 的数据库连接。"""
    # 确保 instance 目录存在
    Path(_config.DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(_config.DATABASE_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def db_conn():
    """数据库连接上下文管理器，确保异常时连接一定关闭。"""
    conn = get_db_connection()
    try:
        yield conn
    finally:
        conn.close()


def db_execute_write(conn: sqlite3.Connection, sql: str, params=()):
    """线程安全的数据库写操作（带锁）。"""
    with get_db_write_lock():
        c = conn.cursor()
        c.execute(sql, params)
        conn.commit()
        return c


def cleanup_wal_on_startup():
    """启动前强制清理 WAL 残留，防止强制关闭后的锁定。"""
    try:
        Path(_config.DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(_config.DATABASE_PATH, timeout=5)
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.close()
        print("[DB] WAL 清理完成")
    except Exception as e:
        print(f"[DB] WAL 清理警告: {e}")


def init_db():
    """初始化数据库表结构。"""
    conn = get_db_connection()
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        c = conn.cursor()

        c.execute(
            """
            CREATE TABLE IF NOT EXISTS sensor_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pot_id INTEGER DEFAULT 1,
                soil_moisture REAL,
                temperature REAL,
                humidity REAL,
                light REAL,
                dry_rate REAL,
                pwdi REAL,
                et0_mm_day REAL,
                vpd_kpa REAL,
                urgency_level TEXT,
                forecast TEXT,
                timestamp INTEGER
            )
            """
        )

        c.execute(
            """
            CREATE TABLE IF NOT EXISTS device_status (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pot_id INTEGER DEFAULT 1,
                online INTEGER,
                battery REAL,
                led_status TEXT,
                water_command INTEGER DEFAULT 0,
                pump_duration INTEGER DEFAULT 0,
                pump_trigger TEXT DEFAULT 'auto',
                run_mode TEXT DEFAULT 'continuous',
                device_id TEXT DEFAULT 'esp32_001',
                timestamp INTEGER
            )
            """
        )

        c.execute(
            """
            CREATE TABLE IF NOT EXISTS config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pot_id INTEGER DEFAULT 1,
                plant_type TEXT,
                location TEXT DEFAULT 'nanjing',
                lat REAL DEFAULT 32.06,
                lon REAL DEFAULT 118.78,
                run_mode TEXT DEFAULT 'continuous',
                watering_mode TEXT DEFAULT 'manual'
            )
            """
        )

        c.execute(
            """
            CREATE TABLE IF NOT EXISTS weather_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT,
                forecast TEXT,
                fetched_at INTEGER
            )
            """
        )

        # 花盆信息表（多盆扩展）
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS pots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pot_id INTEGER UNIQUE NOT NULL,
                name TEXT,
                plant_type TEXT,
                location TEXT DEFAULT 'nanjing',
                lat REAL DEFAULT 32.06,
                lon REAL DEFAULT 118.78,
                created_at INTEGER
            )
            """
        )

        c.execute(
            """
            CREATE TABLE IF NOT EXISTS llm_config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider TEXT DEFAULT 'custom',
                api_key TEXT,
                base_url TEXT,
                model TEXT,
                enabled INTEGER DEFAULT 1,
                timestamp INTEGER
            )
            """
        )

        c.execute(
            """
            CREATE TABLE IF NOT EXISTS watering_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pot_id INTEGER DEFAULT 1,
                triggered_by TEXT DEFAULT 'auto',
                reason TEXT,
                pump_duration INTEGER,
                executed INTEGER DEFAULT 0,
                soil_before REAL,
                pwdi_before REAL,
                timestamp INTEGER
            )
            """
        )

        # 花盆信息表（多盆扩展）
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS pots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pot_id INTEGER UNIQUE NOT NULL,
                name TEXT,
                plant_type TEXT,
                location TEXT DEFAULT 'nanjing',
                lat REAL DEFAULT 32.06,
                lon REAL DEFAULT 118.78,
                created_at INTEGER
            )
            """
        )

        # 摄像头图片表
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS camera_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT,
                pot_id INTEGER DEFAULT 1,
                image_data BLOB,
                mime_type TEXT DEFAULT 'image/jpeg',
                captured_at INTEGER,
                uploaded_at INTEGER
            )
            """
        )

        conn.commit()
    finally:
        conn.close()


def migrate_db():
    """增量迁移：为旧数据库补充新增字段。"""
    conn = get_db_connection()
    try:
        c = conn.cursor()

        def _has_column(table: str, column: str) -> bool:
            c.execute(f"PRAGMA table_info({table})")
            return any(row[1] == column for row in c.fetchall())

        if not _has_column("device_status", "pump_trigger"):
            c.execute("ALTER TABLE device_status ADD COLUMN pump_trigger TEXT DEFAULT 'auto'")
            conn.commit()

        if not _has_column("device_status", "run_mode"):
            c.execute("ALTER TABLE device_status ADD COLUMN run_mode TEXT DEFAULT 'continuous'")
            conn.commit()

        if not _has_column("device_status", "device_id"):
            c.execute("ALTER TABLE device_status ADD COLUMN device_id TEXT DEFAULT 'esp32_001'")
            conn.commit()

        if not _has_column("config", "watering_mode"):
            c.execute("ALTER TABLE config ADD COLUMN watering_mode TEXT DEFAULT 'manual'")
            conn.commit()

        if not _has_column("config", "run_mode"):
            c.execute("ALTER TABLE config ADD COLUMN run_mode TEXT DEFAULT 'continuous'")
            conn.commit()

        c.execute("UPDATE config SET run_mode = 'continuous' WHERE run_mode IS NULL")
        conn.commit()

        # 多盆扩展：补充 pot_id 字段
        for table in ("sensor_data", "device_status", "watering_logs", "config"):
            if not _has_column(table, "pot_id"):
                c.execute(f"ALTER TABLE {table} ADD COLUMN pot_id INTEGER DEFAULT 1")
                conn.commit()

        # 创建 pots 表（旧数据库可能没有）
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS pots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pot_id INTEGER UNIQUE NOT NULL,
                name TEXT,
                plant_type TEXT,
                location TEXT DEFAULT 'nanjing',
                lat REAL DEFAULT 32.06,
                lon REAL DEFAULT 118.78,
                created_at INTEGER
            )
            """
        )

        # 创建 camera_images 表（旧数据库可能没有）
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS camera_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT,
                pot_id INTEGER DEFAULT 1,
                image_data BLOB,
                mime_type TEXT DEFAULT 'image/jpeg',
                captured_at INTEGER,
                uploaded_at INTEGER
            )
            """
        )
        conn.commit()
    except Exception as e:
        print(f"[DB] 迁移异常: {e}")
        traceback.print_exc()
    finally:
        conn.close()
