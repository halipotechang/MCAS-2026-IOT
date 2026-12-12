#!/usr/bin/env bash
# 背景啟動監測系統（SSH 斷線也不會停）。參數會傳給 app.py，例如：bash tools/start.sh --preview
cd "$(dirname "$0")/.."
bash tools/stop.sh >/dev/null 2>&1
mkdir -p logs
nohup ~/dms-venv/bin/python app.py "$@" > logs/app.out 2>&1 &
echo $! > logs/app.pid
sleep 6
grep -a -E "儀表板|紀錄檔|Error|Traceback" logs/app.out || tail -5 logs/app.out
