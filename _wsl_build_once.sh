#!/bin/bash
# ============================================================================
# 小鲸一次性打包脚本 —— 川叶视频模块 v2.9.0-mediuxer
# 用法：bash _wsl_build_once.sh
# ============================================================================
set -o pipefail

SRC="/mnt/d/代码/python/agent工作区/川叶视频模块"
DST="/root/chuanye_build"
BAK="$SRC/备份"
OUT="$SRC/APK输出"

echo "=========== 0) 先把 WSL 里的旧版 main.py 归档 ==========="
if [ -f "$DST/main.py" ]; then
  ver=$(grep -m1 -oE 'v2\.[0-9]+\.[0-9]+' "$DST/main.py" | head -1)
  ts=$(date -r "$DST/main.py" +%Y%m%d-%H%M)
  mkdir -p "$BAK"
  cp -v "$DST/main.py" "$BAK/main.$ts.py"
  echo "  ↑ WSL 里的旧版是 ${ver:-未知}，按时间戳 $ts 归档进 备份/"
else
  echo "  ℹ️ WSL 里没有 main.py，跳过归档"
fi

echo
echo "=========== 1) 同步新版工程文件 ==========="
cp -v "$SRC/main.py" "$DST/main.py"
cp -v "$SRC/buildozer.spec" "$DST/buildozer.spec"
echo "--- 版本确认 ---"
grep -E '^version' "$DST/buildozer.spec"
grep -m1 -oE 'v2\.[0-9]+\.[0-9]+-mediuxer' "$DST/main.py"
echo "--- 关键依赖文件 ---"
ls -la "$DST/libs/arm64-v8a/" 2>/dev/null
ls -la "$DST/assets/" 2>/dev/null

echo
echo "=========== 2) buildozer android debug ==========="
cd "$DST" || exit 1
yes | buildozer android debug > "$DST/build.log" 2>&1
rc=${PIPESTATUS[1]}
echo "--- buildozer 退出码: $rc ---"
tail -70 "$DST/build.log"

echo
echo "=========== 3) 取产物 ==========="
ls -la "$DST/bin/" 2>/dev/null
APK=$(ls -t "$DST"/bin/*.apk 2>/dev/null | head -1)
if [ -n "$APK" ]; then
  mkdir -p "$OUT"
  cp -v "$APK" "$OUT/"
  echo "✅ 已复制到 Windows 侧的 APK输出/"
  ls -la "$OUT/"
else
  echo "❌ 没有找到 APK"
  echo "--- 日志里的 error / traceback ---"
  grep -inE 'error|failed|traceback|exception' "$DST/build.log" | tail -30
fi
