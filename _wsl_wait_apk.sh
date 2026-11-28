#!/bin/bash
# ============================================================================
# 守望构建：要么等到 APK 出现，要么等它挂掉
#   每 30 秒看一眼，最多守 150 分钟
# ============================================================================
set +e

LOG=/root/chuanye_build/build.log
BIN=/root/chuanye_build/bin

for i in $(seq 1 300); do
  if ls "$BIN"/*.apk >/dev/null 2>&1; then
    echo "=== APK_READY ==="
    ls -lh "$BIN"/*.apk
    exit 0
  fi
  if ! pgrep -f 'buildozer android debug' >/dev/null 2>&1; then
    echo "=== BUILD_DIED ==="
    echo "--- 日志最后 40 行 ---"
    tail -40 "$LOG" 2>/dev/null
    exit 1
  fi
  sleep 30
done

echo "=== TIMEOUT（守了 150 分钟）==="
tail -20 "$LOG" 2>/dev/null
exit 2
