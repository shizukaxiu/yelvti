"""
叶绿体 · 摄像头图片服务

保存、查询 ESP32 上传的摄像头图片。
"""

import base64
import time
from typing import Dict, List, Optional

from app.models import db_conn, db_execute_write


def save_image(
    image_data: bytes,
    device_id: str = "",
    pot_id: int = 1,
    mime_type: str = "image/jpeg",
    captured_at: int = None,
) -> int:
    """保存一张图片到数据库，返回图片 id。"""
    if captured_at is None:
        captured_at = int(time.time())
    uploaded_at = int(time.time())

    with db_conn() as conn:
        c = db_execute_write(
            conn,
            """
            INSERT INTO camera_images
            (device_id, pot_id, image_data, mime_type, captured_at, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (device_id, pot_id, image_data, mime_type, captured_at, uploaded_at),
        )
        return c.lastrowid


def save_base64_image(
    b64_data: str,
    device_id: str = "",
    pot_id: int = 1,
    mime_type: str = "image/jpeg",
    captured_at: int = None,
) -> int:
    """保存 base64 编码的图片。"""
    image_bytes = base64.b64decode(b64_data)
    return save_image(image_bytes, device_id, pot_id, mime_type, captured_at)


def get_image_by_id(image_id: int) -> Optional[Dict]:
    """根据 id 获取图片二进制和元数据。"""
    with db_conn() as conn:
        c = conn.cursor()
        c.execute(
            "SELECT id, device_id, pot_id, image_data, mime_type, captured_at, uploaded_at FROM camera_images WHERE id=?",
            (image_id,),
        )
        row = c.fetchone()
        if not row:
            return None
        return dict(row)


def list_images(pot_id: int = None, limit: int = 50) -> List[Dict]:
    """返回图片列表（不含二进制数据）。"""
    with db_conn() as conn:
        c = conn.cursor()
        if pot_id is not None:
            c.execute(
                """
                SELECT id, device_id, pot_id, mime_type, captured_at, uploaded_at
                FROM camera_images
                WHERE pot_id=?
                ORDER BY uploaded_at DESC
                LIMIT ?
                """,
                (pot_id, limit),
            )
        else:
            c.execute(
                """
                SELECT id, device_id, pot_id, mime_type, captured_at, uploaded_at
                FROM camera_images
                ORDER BY uploaded_at DESC
                LIMIT ?
                """,
                (limit,),
            )
        rows = c.fetchall()
    return [dict(r) for r in rows]


def delete_image(image_id: int) -> bool:
    """删除指定图片。"""
    with db_conn() as conn:
        c = conn.cursor()
        c.execute("DELETE FROM camera_images WHERE id=?", (image_id,))
        conn.commit()
        return c.rowcount > 0
