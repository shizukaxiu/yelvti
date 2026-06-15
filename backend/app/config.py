"""
叶绿体 · 配置中心

所有配置统一从此模块读取，优先级：
    os.environ > .env 文件 > 本文件默认值

业务代码中禁止硬编码任何可变参数。
"""

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

# 尝试加载 .env；backend/.env 优先，项目根目录次之
_BACKEND_DIR = Path(__file__).resolve().parent.parent
_PROJECT_ROOT = _BACKEND_DIR.parent
for env_path in (_BACKEND_DIR / ".env", _PROJECT_ROOT / ".env"):
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=False)
        break


class Config:
    """基础配置"""

    # 路径
    BACKEND_DIR: Path = _BACKEND_DIR
    PROJECT_ROOT: Path = _PROJECT_ROOT
    INSTANCE_DIR: Path = _BACKEND_DIR / "instance"
    DATABASE_PATH: str = os.environ.get(
        "DATABASE_PATH",
        str(INSTANCE_DIR / "zhiguan.db"),
    )

    # Flask
    SECRET_KEY: str = os.environ.get("SECRET_KEY") or secrets.token_urlsafe(32)
    FLASK_ENV: str = os.environ.get("FLASK_ENV", "development")
    FLASK_PORT: int = int(os.environ.get("FLASK_PORT", "5000"))
    DEBUG: bool = FLASK_ENV == "development"

    # API 安全（在 __init__ 中动态读取，支持测试环境动态切换）
    API_TOKEN: str = ""
    API_TOKEN_REQUIRED: bool = False

    # 天气 API
    SENIVERSE_KEY: str = os.environ.get("SENIVERSE_KEY", "")
    DEFAULT_LOCATION: str = os.environ.get("DEFAULT_LOCATION", "nanjing")
    DEFAULT_LAT: float = float(os.environ.get("DEFAULT_LAT", "32.06"))
    DEFAULT_LON: float = float(os.environ.get("DEFAULT_LON", "118.78"))
    WEATHER_CACHE_TTL: int = int(os.environ.get("WEATHER_CACHE_TTL", "3600"))

    # LLM
    LLM_API_KEY: str = os.environ.get("LLM_API_KEY", "")
    LLM_BASE_URL: str = os.environ.get("LLM_BASE_URL", "")
    LLM_MODEL: str = os.environ.get("LLM_MODEL", "")
    LLM_ENABLED: bool = bool(LLM_API_KEY and LLM_BASE_URL and LLM_MODEL)
    LLM_ADVICE_CACHE_TTL: int = int(os.environ.get("LLM_ADVICE_CACHE_TTL", "300"))
    LLM_AUTO_MODE_DELAY_SEC: int = int(os.environ.get("LLM_AUTO_MODE_DELAY_SEC", "7"))

    # 水泵安全保护
    PUMP_MAX_DURATION_SEC: int = int(os.environ.get("PUMP_MAX_DURATION_SEC", "8"))
    PUMP_COOLDOWN_SEC: int = int(os.environ.get("PUMP_COOLDOWN_SEC", "25"))
    PUMP_DAILY_MAX_COUNT: int = int(os.environ.get("PUMP_DAILY_MAX_COUNT", "10"))

    # 设备/运行默认值
    DEFAULT_DEVICE_ID: str = os.environ.get("DEFAULT_DEVICE_ID", "esp32_001")
    DEFAULT_RUN_MODE: str = os.environ.get("DEFAULT_RUN_MODE", "continuous")
    DEFAULT_WATERING_MODE: str = os.environ.get("DEFAULT_WATERING_MODE", "manual")

    # 前端模板/静态文件路径（默认指向 web/，便于前后端分离开发）
    TEMPLATE_FOLDER: str = os.environ.get(
        "TEMPLATE_FOLDER",
        str(PROJECT_ROOT / "web" / "templates"),
    )
    STATIC_FOLDER: str = os.environ.get(
        "STATIC_FOLDER",
        str(PROJECT_ROOT / "web" / "static"),
    )


def get_config() -> Config:
    """返回配置类实例（方便后续支持多环境）"""
    cfg = Config()
    cfg.API_TOKEN = os.environ.get("API_TOKEN", "")
    cfg.API_TOKEN_REQUIRED = bool(cfg.API_TOKEN)
    return cfg
