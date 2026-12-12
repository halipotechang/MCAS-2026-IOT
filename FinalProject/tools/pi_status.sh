#!/usr/bin/env bash
# 每 5 秒顯示樹莓派溫度、時脈與是否降頻（測試時開另一個 SSH 視窗執行）
while true; do
  t=$(vcgencmd measure_temp | cut -d= -f2)
  c=$(vcgencmd measure_clock arm | awk -F= '{printf "%.0f MHz", $2/1e6}')
  th=$(vcgencmd get_throttled | cut -d= -f2)
  echo "$(date +%T)  溫度 $t  CPU $c  throttled=$th  (0x0 = 正常)"
  sleep 5
done
