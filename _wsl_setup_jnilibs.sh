#!/bin/bash
# ============================================================================
# 下载静态 ffmpeg → 放进 libs/arm64-v8a/libffmpeg.so → 确认 yt-dlp 怎么认它
# ============================================================================
set +e

DEST="/mnt/d/代码/python/agent工作区/川叶视频模块/libs/arm64-v8a"
DL=/tmp/ffm-dl

echo "========================================================"
echo "1) 下载静态 aarch64 ffmpeg"
echo "========================================================"
rm -rf "$DL"; mkdir -p "$DL"; cd "$DL" || exit 1
pip download imageio-ffmpeg --only-binary=:all: \
    --platform manylinux2014_aarch64 -d "$DL" --no-deps 2>&1 | tail -3
for w in *.whl; do unzip -o -q "$w" -d ext 2>/dev/null; done
FF=$(find ext -type f -name 'ffmpeg-*' 2>/dev/null | head -1)
if [ -z "$FF" ]; then
  echo "  ❌ 没找到 ffmpeg"
  exit 1
fi
echo "  拿到: $FF"
file "$FF" | cut -c1-105 | sed 's/^/  /'

echo
echo "========================================================"
echo "2) 放进 libs/arm64-v8a/libffmpeg.so"
echo "========================================================"
mkdir -p "$DEST"
cp "$FF" "$DEST/libffmpeg.so"
chmod 755 "$DEST/libffmpeg.so"
ls -lh "$DEST/" | sed 's/^/    /'
echo "  NEEDED 条数: $(readelf -d "$DEST/libffmpeg.so" 2>/dev/null | grep -c NEEDED)"
echo "  INTERP 段数: $(readelf -l "$DEST/libffmpeg.so" 2>/dev/null | grep -c INTERP)"

echo
echo "========================================================"
echo "3) yt-dlp 怎么处理 ffmpeg_location（决定代码怎么写）"
echo "========================================================"
FFPY=$(python3 -c "import yt_dlp.postprocessor.ffmpeg as m; print(m.__file__)" 2>/dev/null)
echo "  源码: $FFPY"
echo
echo "  --- _determine_executables ---"
grep -n -A26 "def _determine_executables" "$FFPY" 2>/dev/null | head -34 | sed 's/^/    /'

echo
echo "  --- 相关常量 ---"
grep -n "ffmpeg.exe\|_executables" "$FFPY" 2>/dev/null | head -8 | sed 's/^/    /'

echo
echo "✅ 完成"
