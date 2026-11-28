#!/bin/bash
# ============================================================================
# 启动/重启 APK 打包
# 用法: wsl -d Ubuntu -e bash "/mnt/d/代码/python/agent工作区/川叶打包助手/_wsl_build.sh"
# ============================================================================
set +e

DIR=/root/chuanye_build
cd "$DIR" || { echo "❌ 工程目录不存在: $DIR"; exit 1; }

echo "=========================================="
echo "1) 清理上一轮进程"
echo "=========================================="
pkill -f 'buildozer android debug' 2>/dev/null && echo "  已终止旧进程" || echo "  没有旧进程"

# 保留上一轮日志（带时间戳，遵守备份规范）
if [ -f build.log ]; then
  STAMP=$(date +%Y%m%d-%H%M%S)
  cp -f build.log "build.prev-$STAMP.log"
  echo "  上一轮日志已保留: build.prev-$STAMP.log"
fi
rm -f build.log

echo
echo "=========================================="
echo "2) 打包前关键配置确认"
echo "=========================================="
# 判断这次大概要多久 —— 编译缓存是快慢的关键
BUILD_CACHE=/root/chuanye_build/.buildozer/android/platform/build-arm64-v8a
if [ -d "$BUILD_CACHE" ]; then
  CACHE_SZ=$(du -sh /root/chuanye_build/.buildozer 2>/dev/null | awk '{print $1}')
  echo "  ♻️  有编译缓存 ($CACHE_SZ) → 增量构建，通常 3~10 分钟"
else
  echo "  🆕 没有编译缓存 → 首次构建要编译 CPython + 所有依赖，约 60~120 分钟"
fi
echo "  pip break-system-packages: $(python3 -m pip config get global.break-system-packages 2>/dev/null || echo '未设置')"
echo "  pip index-url            : $(python3 -m pip config get global.index-url 2>/dev/null || echo '默认')"
echo "  warn_on_root             : $(grep '^warn_on_root' buildozer.spec)"
echo "  pypi_url (spec)          : $(grep '^pypi_url' buildozer.spec)"
echo "  ffmpeg-bundle            : $(ls -lh assets/ffmpeg-bundle 2>/dev/null | awk '{print $5}')"
echo "  可用磁盘                 : $(df -h / | tail -1 | awk '{print $4}')"

echo
echo "=========================================="
echo "3) 启动打包（后台 + 脱离会话）"
echo "=========================================="
setsid nohup buildozer android debug > build.log 2>&1 < /dev/null &
BGPID=$!
echo "  PID: $BGPID"
sleep 12

echo
echo "=========================================="
echo "4) 启动后状态"
echo "=========================================="
if pgrep -f 'buildozer android debug' > /dev/null; then
  echo "  ✅ buildozer 进程存活"
else
  echo "  ⚠️ buildozer 进程已退出（可能立即失败，见下方日志）"
fi
echo
echo "--- 日志前 30 行 ---"
head -30 build.log 2>/dev/null

echo
echo "--- 日志最后 8 行 ---"
tail -8 build.log 2>/dev/null

echo
echo "查看进度: tail -f /root/chuanye_build/build.log"
