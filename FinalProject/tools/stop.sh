#!/usr/bin/env bash
cd "$(dirname "$0")/.."
[ -f logs/app.pid ] && kill "$(cat logs/app.pid)" 2>/dev/null && echo "已停止" ; rm -f logs/app.pid
