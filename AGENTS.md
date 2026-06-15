# AGENTS.md · 叶绿体项目协作约定

> 本文件是给 Kimi / AI 协作机器人的补充说明，优先级仅次于用户在当前对话中的直接指令。

---

## 1. 项目背景

- **项目名称**：叶绿体（智能植物养护平台）
- **项目根目录**：`C:\Users\a1246\Desktop\叶绿体、`
- **参考旧项目**：`C:\Users\a1246\Desktop\yelvti`
- **性质**：物联网竞赛项目，需要在稳定性和可展示性之间取得平衡。

---

## 2. 核心原则

1. **稳定优先**：任何重构必须保持现有 API 路径、请求/响应字段、数据库表结构不变，除非用户明确同意修改。
2. **最小侵入**：先封装、再迁移，最后才删除旧代码。
3. **配置外置**：禁止在新的 backend/app 代码中硬编码 API key、阈值、路径等；统一放到 `config.py` / `.env`。
4. **先测后改**：修改业务逻辑前，先在 `backend/tests/` 补充测试或跑通现有测试。
5. **及时更新文档**：修改架构、配置、API 后，必须同步更新 `README.md`、`DEVELOPMENT.md` 和本文件。

---

## 3. 目录约定

| 路径 | 用途 |
|------|------|
| `backend/app/` | Python 后端源码 |
| `backend/app/models/` | 只放数据库访问相关代码 |
| `backend/app/services/` | 只放业务逻辑 |
| `backend/app/routes/` | 只放 Flask Blueprint 路由 |
| `backend/app/utils/` | 只放纯工具函数（无业务状态） |
| `backend/tests/` | pytest 测试 |
| `web/` | 前端 HTML/CSS/JS |
| `firmware/` | ESP32 Arduino 固件 |
| `docs/` | 项目书、设计文档、竞赛材料 |

---

## 4. 编码规范

- Python 版本：3.10+
- 框架：Flask 3.x
- 命名：函数/变量 `snake_case`，类 `PascalCase`，常量 `UPPER_SNAKE_CASE`
- 注释：复杂业务逻辑必须写中文注释
- 导入顺序：标准库 → 第三方 → 本项目

---

## 5. 禁止事项

- 不要直接修改 `C:\Users\a1246\Desktop\yelvti` 中的旧项目文件。
- 不要擅自删除旧项目中的备份文件 `.bak.*`。
- 不要在新项目中硬编码密钥、密码、API Token。
- 不要引入不必要的重型依赖（除非用户同意）。
- 不要修改 ESP32 固件中的 GPIO 定义，除非明确适配新硬件。

---

## 6. 工作流

1. 每轮工作开始前，先查看 `README.md` 中的 Todo List 和本文件。
2. 完成任务后，更新 Todo List 状态。
3. 如果修改了 API、配置、数据库结构，必须更新 `DEVELOPMENT.md`。
4. 所有代码修改必须通过 `pytest` 或手动 curl/浏览器验证。

---

## 7. 联系方式

- 项目所有者：用户 `a1246`
- 有任何冲突或不确定的地方，必须询问用户，不要擅自决定。
