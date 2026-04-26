@echo off
chcp 65001 >nul
cd /d "C:\Robots\7529"
echo 启动 7529 机器人...
python server.py --port 8001
pause
