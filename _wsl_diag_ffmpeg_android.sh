#!/bin/bash
# ============================================================================
# 诊断内置 ffmpeg：为什么 yt-dlp 说 "ffmpeg is not installed"
# ============================================================================
set +e

BUNDLE="/mnt/d/代码/python/agent工作区/川叶视频模块/assets/ffmpeg-bundle"
WORK=/tmp/ffm-test
rm -rf "$WORK"; mkdir -p "$WORK"; cd "$WORK" || exit 1

echo "========================================================"
echo "1) 解包 ffmpeg-bundle"
echo "========================================================"
tar xzf "$BUNDLE" 2>&1 | tail -3
echo "  解出来的文件："
ls -la | head -20

echo
echo "========================================================"
echo "2) ffmpeg 主程序"
echo "========================================================"
if [ -f ffmpeg ]; then
  file ffmpeg
  echo "  大小: $(stat -c%s ffmpeg) 字节"
  echo "  权限: $(stat -c%A ffmpeg)"
else
  echo "  ❌ 没解出 ffmpeg"
fi

echo
echo "========================================================"
echo "3) ffmpeg 需要哪些动态库（NEEDED）"
echo "========================================================"
readelf -d ffmpeg 2>/dev/null | grep -E "NEEDED|RPATH|RUNPATH" | sed 's/^/  /'

echo
echo "========================================================"
echo "4) 各库文件的 SONAME（关键！）"
echo "========================================================"
for f in *.so*; do
  [ -f "$f" ] || continue
  son=$(readelf -d "$f" 2>/dev/null | grep SONAME | sed 's/.*\[\(.*\)\]/\1/')
  printf "  %-42s SONAME=%s\n" "$f" "${son:-（无）}"
done

echo
echo "========================================================"
echo "5) 有没有 qemu 可以模拟跑 aarch64"
echo "========================================================"
if which qemu-aarch64-static >/dev/null 2>&1; then
  echo "  ✅ qemu-aarch64-static 在"
  QEMU=qemu-aarch64-static
elif which qemu-aarch64 >/dev/null 2>&1; then
  echo "  ✅ qemu-aarch64 在"
  QEMU=qemu-aarch64
else
  echo "  ❌ 没装（需要 qemu-user-static 才能模拟跑）"
  QEMU=""
fi

echo
echo "========================================================"
echo "6) 用 qemu 试着运行 ffmpeg（模拟 Android 上的情况）"
echo "========================================================"
if [ -n "$QEMU" ] && [ -f ffmpeg ]; then
  echo "  --- 直接跑（不设 LD_LIBRARY_PATH）---"
  $QEMU ./ffmpeg -version 2>&1 | head -5
  echo
  echo "  --- 设了 LD_LIBRARY_PATH 再跑 ---"
  LD_LIBRARY_PATH="$WORK" $QEMU ./ffmpeg -version 2>&1 | head -5
else
  echo "  （跳过：没有 qemu 或没有 ffmpeg）"
fi

echo
echo "✅ 诊断完成"
