# 植管 - 工作日志

> **项目位置**: `C:\Users\a1246\Desktop\植管`（以桌面此文件夹为准，历史测试目录已清理）
> **建议打开方式**: Python（Flask 后端 + 前端 HTML/JS）

---

## 2026-05-29 工作记录

### ✅ 已完成的任务

#### 1. 清理过时项目
- 历史测试目录已清理
- 后续所有工作以桌面 `C:\Users\a1246\Desktop\植管` 为准

#### 2. 修复模拟数据污染（核心）

**后端 `app.py`：**
- `_generate_advice()` — 土壤湿度从硬编码 `sm = 22` 改为真实数据 `row.get("soil_moisture")`
- `_generate_advice()` — VPD 从 `random.uniform()` 改为真实数据 `row.get("vpd_kpa")`
- `/api/advice` — 删除写死的 `mock_sm = 22.0` 和随机 VPD，改为调用 `_generate_advice()` 使用真实传感器数据
- `/api/mock` — 废弃，返回 410（保留接口占位）
- `/api/mock-dry`、`/api/mock-wet`、`/api/mock-reset` — **保留**，作为显式模拟功能

**前端 `static/js/app.js`：**
- `loadLatest()` — 土壤湿度显示从固定 `22` → `latest.soil_moisture`
- `loadLatest()` — 进度条从固定 `22` → `latest.soil_moisture`
- `loadLatest()` — 更新时间从固定 `'20:45'` → `formatTime(latest.timestamp)`
- `updateFusionMetrics()` — VPD 从 `Math.random()` → `latest.vpd_kpa`
- `loadStatus()` — 上次通信时间从固定 `'20:45'` → `formatTime(data.last_seen)`
- `loadStatus()` — 水泵状态从本地变量 `pumpDisplayState` → 后端真实 `water_command` / `led_status`
- `loadAdvice()` — 从写死 HTML（"迷迭香当前土壤湿度76%..."）→ 真实请求 `/api/advice` 接口，根据返回动态渲染
- `updateChart()` — 删除固定最后一个时间标签 `'20:45'`

#### 3. 全自动/手动浇水模式分离

**后端：**
- `/api/pump` — 新增模式检查：若 `watering_mode == 'auto'` 返回 403，拒绝手动浇水
- `/api/status` — 修复 bug：`watering_mode` 从 `config` 表查询（原代码从 `device_status` 表取，但表中无此字段）

**前端：**
- `updateWateringModeUI()` — 重写：auto 模式隐藏所有手动按钮，manual 模式显示
- `loadStatus()` — 获取到后端模式后同步更新 UI
- `manualPump()` — 新增前端校验：auto 模式弹窗拒绝

#### 4. 传感器页面数据调用优化

**新增机制：**
- 视图感知刷新：`showView('Sensors')` 时立即加载数据
- 定时轮询：停留在 Sensors 页面时每 5 秒自动刷新，离开时停止
- 并发保护：`sensorDataLoading` 标记防止重复请求

**状态管理：**
- `showSensorStatus()` — 统一管理 loading / error / empty / none 四种状态提示条
- 加载中：显示 `⏳ 正在获取传感器数据...`
- 错误：显示红色提示条 + 重试按钮
- 空数据：显示引导"暂无传感器数据，请确认 ESP32 已通电并上传数据"

---

### 📁 修改过的文件

| 文件 | 路径 | 修改内容 |
|------|------|---------|
| `app.py` | `zhiguan/app.py` | 后端：真实传感器数据、模式分离、传感器 API |
| `app.js` | `zhiguan/static/js/app.js` | 前端：真实数据渲染、模式 UI 控制、轮询刷新 |
| 项目书 | `植管_项目书.md` | 已按新版硬件架构重写，突出模块化、离线自治、微信小程序/在线网页 |
| 技术路线 | `植管项目技术路线总结.md` | 已更新为 ESP32-P4 + 多盆 + 离线自治架构 |
| 传感器测试 | `传感器独立测试说明.md` | 已更新为 AHT20 + 多路 BH1750 + 多路土壤湿度 + 浮球 |
| 工作记录 | `植管项目-工作记录.md` | 已更新硬件配置与文件路径 |

---

### 🔧 项目结构（当前）

```
植管/
├── zhiguan/                    ← Flask 后端项目（以此为准）
│   ├── app.py                  ← 主后端（真实传感器数据、模式分离、多盆扩展中）
│   ├── fusion.py               ← 多源传感器融合算法（PWDI）
│   ├── weather.py              ← 天气 API 模块
│   ├── test_esp32_api.py       ← ESP32 通信诊断脚本
│   ├── requirements.txt
│   ├── render.yaml
│   ├── start.bat
│   ├── templates/
│   │   └── index.html          ← 前端页面
│   ├── static/
│   │   ├── css/style.css
│   │   └── js/app.js           ← 前端逻辑
│   └── zhiguan.db              ← SQLite 数据库
├── esp32_firmware/
│   └── esp32_firmware_hw479/   ← 当前验证固件（ESP32-S3/AHT20/BH1750/土壤湿度）
│       ├── config_hw479.h      ← ESP32 配置文件
│       └── esp32_firmware_hw479.ino  ← ESP32 固件
├── start_web.bat               ← 启动脚本
└── *.md                         ← 项目说明文档（已按新版硬件架构更新）
```

---

### 🚀 启动方式

```bash
cd "C:\Users\a1246\Desktop\植管\zhiguan"
.\.venv\Scripts\python.exe app.py
```

浏览器访问：`http://<本机IP>:5000`

---

### 📌 待办 / 下次继续

- [ ] 新硬件适配（ESP32-P4、多盆、OLED、舵机、LED 补光灯、摄像头）
- [ ] 微信小程序开发（与在线网页并行）
- [ ] 代码架构拆分（`app.py` 模块化）
- [ ] 配置管理优化（提取 hardcode 参数到环境变量/config）
- [ ] 数据库层优化（支持多盆与图片存储）
- [ ] API 安全（认证/鉴权、API Key 加密存储）
- [ ] 部署优化（Docker、README、启动脚本统一）
