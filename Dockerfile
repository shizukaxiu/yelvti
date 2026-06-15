# 叶绿体 · Docker 镜像

FROM python:3.13-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖（如需编译某些 Python 包）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖并安装
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目代码
COPY backend/ ./backend/
COPY web/ ./web/

# 创建 instance 目录用于 SQLite
RUN mkdir -p /app/backend/instance

# 工作目录设置为 backend
WORKDIR /app/backend

# 暴露端口
EXPOSE 5000

# 使用 gunicorn 启动生产服务
CMD ["gunicorn", "-c", "gunicorn.conf.py", "run:app"]
