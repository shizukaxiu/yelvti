# 叶绿体 · 开发文档

> 面向开发者和协作者的详细说明。  
> 本文档会随着重构进度同步更新。

---

## 1. 架构分层

本项目采用经典三层架构：

```
┌─────────────────────────────────────┐
│  Presentation Layer                 │
│  web/ (HTML/CSS/JS)                 │
├─────────────────────────────────────┤
│  API Layer                          │
│  backend/app/routes/ (Blueprint)    │
├─────────────────────────────────────┤
│  Service Layer                      │
│  backend/app/services/              │
├─────────────────────────────────────┤
│  Data Access Layer                  │
│  backend/app/models/ (DAO)          │
├─────────────────────────────────────┤
│  Database                           │
│  SQLite (backend/instance/)         │
└─────────────────────────────────────┘
```

---

## 2. 模块职责

| 目录 | 职责 | 说明 |
|------|------|------|
| `app/__init__.py` | 应用工厂 | 创建 Flask app，注册蓝图、初始化扩展 |
| `app/config.py` | 配置中心 | 所有环境变量、默认值、路径、阈值 |
| `app/extensions.py` | 扩展初始化 | 后续如数据库连接池、缓存、迁移等 |
| `app/models/` | 数据访问 | DAO / Repository，封装 SQLite 操作 |
| `app/services/` | 业务逻辑 | 建议、浇水、天气、植物、传感器处理 |
| `app/routes/` | API 路由 | Flask Blueprint，只做参数校验与返回 |
| `app/utils/` | 工具函数 | 时间格式化、异常装饰器、通用辅助 |
| `app/cli.py` | 命令行 | 数据库初始化、测试数据生成等 |
| `run.py` | 入口 | 启动开发服务器 |
| `tests/` | 测试 | pytest 单元 / 集成测试 |

---

## 3. 开发约定

### 3.1 编码风格

- 遵循 **PEP 8**。
- 函数名使用 `snake_case`，类名使用 `PascalCase`。
- 常量写在 `config.py` 中，不要散落在业务代码里。
- 所有 API 返回统一格式：

```json
{
  "code": 200,
  "msg": "OK",
  "data": {}
}
```

### 3.2 错误处理

- 路由层统一使用 `@api_error_handler` 装饰器捕获异常。
- 业务层抛出标准异常（如 `ValueError`、`ServiceError`），由路由层统一转 HTTP 响应。
- 不要在前端暴露敏感堆栈信息。

### 3.3 数据库操作

- 所有写操作通过 `db_execute_write` 或 DAO 封装，带锁保护。
- 使用 `db_conn()` 上下文管理器确保连接关闭。
- 不要在路由函数里直接拼接 SQL。

---

## 4. 配置说明

配置全部来自环境变量，优先级：

```
运行时 os.environ > .env 文件 > config.py 默认值
```

关键配置项：

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `FLASK_ENV` | 运行环境 | `development` |
| `FLASK_PORT` | 服务端口 | `5000` |
| `DATABASE_PATH` | SQLite 路径 | `instance/zhiguan.db` |
| `SECRET_KEY` | Flask session / token 签名 | 随机生成 |
| `SENIVERSE_KEY` | 心知天气 API Key | `None` |
| `LLM_API_KEY` | 大模型 API Key | `None` |
| `LLM_BASE_URL` | 大模型 Base URL | `None` |
| `LLM_MODEL` | 大模型名称 | `None` |
| `PUMP_MAX_DURATION_SEC` | 单次浇水上限 | `8` |
| `PUMP_COOLDOWN_SEC` | 浇水冷却时间 | `25` |
| `PUMP_DAILY_MAX_COUNT` | 日最大浇水次数 | `10` |

---

## 5. 数据库设计（v2）

```sql
-- 传感器数据（已支持多盆 pot_id）
CREATE TABLE sensor_data (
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
);

-- 设备状态
CREATE TABLE device_status (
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
);

-- 用户配置
CREATE TABLE config (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pot_id INTEGER DEFAULT 1,
    plant_type TEXT,
    location TEXT DEFAULT 'nanjing',
    lat REAL DEFAULT 32.06,
    lon REAL DEFAULT 118.78,
    run_mode TEXT DEFAULT 'continuous',
    watering_mode TEXT DEFAULT 'manual'
);

-- 天气缓存
CREATE TABLE weather_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    location TEXT,
    forecast TEXT,
    fetched_at INTEGER
);

-- 大模型配置
CREATE TABLE llm_config (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT DEFAULT 'custom',
    api_key TEXT,
    base_url TEXT,
    model TEXT,
    enabled INTEGER DEFAULT 1,
    timestamp INTEGER
);

-- 浇水日志
CREATE TABLE watering_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pot_id INTEGER DEFAULT 1,
    triggered_by TEXT DEFAULT 'auto',
    reason TEXT,
    pump_duration INTEGER,
    executed INTEGER DEFAULT 0,
    soil_before REAL,
    pwdi_before REAL,
    timestamp INTEGER
);

-- 花盆信息（多盆扩展）
CREATE TABLE pots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pot_id INTEGER UNIQUE NOT NULL,
    name TEXT,
    plant_type TEXT,
    location TEXT DEFAULT 'nanjing',
    lat REAL DEFAULT 32.06,
    lon REAL DEFAULT 118.78,
    created_at INTEGER
);

-- 摄像头图片
CREATE TABLE camera_images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT,
    pot_id INTEGER DEFAULT 1,
    image_data BLOB,
    mime_type TEXT DEFAULT 'image/jpeg',
    captured_at INTEGER,
    uploaded_at INTEGER
);
```

---

## 6. 启动与调试

### 6.1 开发模式

```powershell
cd backend
python run.py
```

### 6.2 运行测试

```powershell
cd backend
pytest tests/ -v
```

### 6.3 数据库初始化

```powershell
cd backend
python -m app.cli init-db
```

---

## 7. 关键 API 列表

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/ping` | 连通性测试 |
| POST | `/api/data` | ESP32 上传传感器数据 |
| GET | `/api/latest` | 获取最新传感器数据 |
| GET | `/api/status` | 获取设备状态 |
| POST | `/api/pump` | 手动浇水 |
| GET | `/api/advice` | 获取 AI 建议 |
| GET | `/api/forecast` | 获取天气预报 |
| GET/POST | `/api/config` | 读取/更新配置 |
| GET/POST | `/api/run-mode` | 读取/更新运行模式 |
| GET/POST | `/api/llm-config` | 读取/更新 LLM 配置 |
| GET | `/api/plants` | 植物列表 |
| GET | `/api/plants/<name>` | 植物详情 |
| GET | `/api/all-latest` | 所有花盆最新数据 |
| POST | `/api/capture` | 上传摄像头图片（base64） |
| GET | `/api/images` | 图片列表 |
| GET/DELETE | `/api/images/<id>` | 查看/删除图片 |
| GET | `/api/devices` | 设备列表 |
| GET | `/api/devices/<device_id>` | 设备详情 |
| GET/POST | `/api/pots` | 花盆列表/创建 |
| GET/PUT/DELETE | `/api/pots/<pot_id>` | 花盆详情/更新/删除 |

完整请求/响应格式见旧项目文档 `docs/API接口说明.md`。

---

## 8. 进度

- [x] 目录结构搭建
- [x] 配置中心实现（`app/config.py` + `.env`）
- [x] 数据库 DAO 封装（`app/models/database.py`）
- [x] Service 层拆分（sensor/advice/pump/plant/weather）
- [x] Blueprint 路由拆分（`app/routes/`）
- [x] 测试覆盖（32 个测试全部通过）
- [x] Docker / docker-compose 支持
- [x] ESP32-P4 新硬件固件框架与后端接口
- [x] 前端 UI 为新硬件功能预留容器与事件绑定
- [ ] 文档定稿（竞赛提交版）
