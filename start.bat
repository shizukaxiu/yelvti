@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0\backend"

if not exist ".venv" (
    echo [start] 正在创建虚拟环境...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

if not exist "instance" mkdir instance

pip install -r ..\requirements.txt -q

if exist ".env" (
    echo [start] 已加载 .env
) else (
    echo [start] 未找到 .env，使用默认配置
)

echo [start] 启动叶绿体后端服务...
python run.py

pause
