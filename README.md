# 叶绿体 · 智能植物养护平台（重构版）

> 一个面向物联网竞赛的模块化、可扩展智能花盆管理系统。  
> 本仓库是原 `yelvti / 植管` 项目的工程化重构版本，目标是把近 2000 行的单体 Flask 应用拆分为清晰的**分层架构**，同时保持对现有硬件（ESP32-S3 / HW-479）和前端 UI 的兼容。

---

## 📁 项目目录

```
叶绿体、
├── README.md                 # 本文件：总览与 Todo
├── DEVELOPMENT.md            # 开发文档：架构、规范、调试
├── AGENTS.md                 # AI 协作约定
├── .env.example              # 环境变量示例
├── requirements.txt          # Python 依赖
├── start.bat                 # Windows 一键启动脚本
├── Dockerfile                # Docker 镜像
├── docker-compose.yml        # Docker Compose 配置
├── .dockerignore             # Docker 构建忽略
├── docs/                     # 项目书、设计文档、竞赛材料
├── firmware/                 # ESP32 固件
│   ├── esp32_firmware_hw479/ # ESP32-S3 已验证固件
│   ├── esp32_p4/             # ESP32-P4 新硬件框架固件
│   └── test_*/               # 传感器/执行器独立测试程序
├── backend/                  # Flask 后端
│   ├── app/
│   │   ├── __init__.py       # 应用工厂
│   │   ├── config.py         # 配置（环境变量驱动）
│   │   ├── extensions.py     # 扩展初始化
│   │   ├── data/             # 静态数据（植物数据库等）
│   │   ├── models/           # 数据访问层（DAO / Repository）
│   │   ├── services/         # 业务逻辑层
│   │   ├── routes/           # API 路由（Blueprint）
│   │   ├── utils/            # 工具函数
│   │   ├── cli.py            # 命令行工具
│   │   ├── fusion.py         # 多源传感器融合算法（PWDI）
│   │   └── weather.py        # 天气 API 原始封装
│   ├── run.py                # 程序入口
│   ├── gunicorn.conf.py      # Gunicorn 生产配置
│   ├── tests/                # 单元 / 集成测试
│   └── instance/             # SQLite 数据库（运行期生成）
└── web/                      # 前端资源
    ├── templates/
    └── static/
        ├── css/
        └── js/
```

---

## 🚀 快速开始

```powershell
# 1. 进入后端目录
cd "C:\Users\a1246\Desktop\叶绿体、\backend"

# 2. 创建/激活虚拟环境（推荐）
python -m venv .venv
.\.venv\Scripts\activate

# 3. 安装依赖
pip install -r ..\requirements.txt

# 4. 复制环境变量示例并按需修改
copy ..\.env.example .env

# 5. 启动服务
python run.py
```

或使用一键脚本：

```powershell
.\start.bat
```

访问控制台打印的地址，例如 `http://192.168.137.1:5000`。

### Docker 启动（可选）

```bash
# 构建并启动
docker-compose up --build -d

# 查看日志
docker-compose logs -f backend

# 停止
docker-compose down
```

---

## ✅ 开发计划（Todo List）

> 按阶段推进，每完成一个阶段会在对应条目打勾，并更新本文件和 `DEVELOPMENT.md` 中的进度章节。

### Phase 1 — 项目结构梳理与保护
- [x] 建立新版目录结构
- [x] 从旧项目迁移文档与固件
- [x] 迁移前端静态资源（保持 UI 不变）
- [x] 建立测试基线（先跑通旧逻辑）
- [x] 编写 `.env.example`、`.gitignore`、`requirements.txt`

### Phase 2 — 配置管理抽离
- [x] 设计 `config.py`：环境变量 + 默认值
- [x] 抽离数据库路径、API Key、LLM 参数、水泵阈值等硬编码
- [x] 确保 `start.bat` 启动方式可用

### Phase 3 — 数据库层封装
- [x] 设计 `models/` 下的 DAO/Repository
- [x] 保留现有 SQLite 表结构，封装增删改查
- [x] 统一连接池、事务、WAL 清理、迁移脚本

### Phase 4 — 业务服务拆分
- [x] `sensor_service`：传感器数据处理与历史查询
- [x] `advice_service`：AI 建议生成与缓存（当前为 fallback，LLM 调用待接入）
- [x] `pump_service`：浇水控制与保护逻辑
- [x] `plant_service`：植物数据库查询
- [x] `weather_service`：天气缓存与摘要

### Phase 5 — 路由蓝图拆分与 `app.py` 瘦身
- [x] 用 Flask Blueprint 拆分 API 路由
- [x] `run.py` 只保留应用工厂与启动
- [x] 保持所有现有端点路径、请求/响应格式不变

### Phase 6 — 端到端验证与工程化
- [x] 跑通 `pytest` 测试（16 个测试全部通过）
- [x] 统一 `start.bat`
- [x] 更新 `README.md` 与 `DEVELOPMENT.md`
- [ ] 整理竞赛提交文档

### Phase 7 — 可选增强
- [x] 多盆（pot_id）数据模型扩展
- [x] 简单 API Token 鉴权
- [x] Docker / docker-compose 支持
- [x] ESP32-P4 新硬件固件框架与后端接口

---

## 🛠 技术栈

- **后端**：Python 3.10+、Flask 3.x
- **数据库**：SQLite（开发/竞赛演示），预留迁移到 PostgreSQL 的接口
- **前端**：原生 HTML5 / CSS3 / JavaScript（Chart.js）
- **硬件**：ESP32-S3 / ESP32-P4，Arduino 框架
- **通信**：HTTP REST API + JSON

---

## 📌 注意事项

1. 本项目是竞赛项目，**稳定性优先**，重构以“最小侵入、最大清晰”为原则。
2. 任何会改变现有 API 行为或数据库表结构的修改，必须先写测试并通过。
3. 所有配置不应硬编码，必须通过环境变量或 `.env` 文件注入。
4. 参考旧项目位置：`C:\Users\a1246\Desktop\yelvti`。

---

## 📝 更新记录

| 日期 | 内容 | 负责人 |
|------|------|--------|
| 2026-06-15 | 初始化新版目录结构，编写 README / DEVELOPMENT / AGENTS | Kimi |
| 2026-06-15 | 完成 Phase 1~5 重构，所有核心 API 通过测试 | Kimi |
| 2026-06-15 | 完成 Phase 7：LLM、mock、多盆、鉴权、Docker、ESP32-P4 固件框架、前端 UI 预留 | Kimi |
