"""API 路由包（Flask Blueprint）"""

from . import (
    advice,
    camera,
    config,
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

__all__ = [
    "advice",
    "camera",
    "config",
    "device",
    "llm",
    "mock",
    "page",
    "ping",
    "plant",
    "pump",
    "sensor",
    "status",
    "weather",
]
