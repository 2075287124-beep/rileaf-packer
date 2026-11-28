#!/bin/bash
# ============================================================================
# 准备静态 ffmpeg + 确认 yt-dlp 怎么认它
# ============================================================================
set +e

DEST="/mnt/d/代码/python/agent工作区/川叶视频模块/libs/arm64-v8a"

echo "========================================================"
echo "1) yt-dlp 是怎么找 ffmpeg 的（决定我们怎么传路径）"
echo "========================================================"
FFPY=$(python3 -c "import yt_dlp.postprocessor.ffmpeg as m; print(m.__file__)" 2>/dev/null)
echo "  源码: $FFPY"

echo
echo "  --- ffmpeg_location 相关 ---"
grep -n "ffmpeg_location" "$FFPY" 2>/dev/null | head -12 | sed 's/^/    /'

echo
echo "  --- _determine_executables 的逻辑 ---"
grep -n -A28 "def _determine_executables" "$FFPY" 2>/dev/null | head -40 | sed 's/^/    /'

echo
echo "  --- 可执行文件名白名单 ---"
grep -n "_ffmpeg_executables\|'ffmpeg'" "$FFPY" 2>/dev/null | head -8 | sed 's/^/    /'

echo
echo "========================================================"
echo "2) 把静态 ffmpeg 放进 libs/arm64-v8a/"
echo "========================================================"
mkdir -p "$DEST"
cp /tmp/ffm-static-aarch64 "$DEST/libffmpeg.so"
chmod 755 "$DEST/libffmpeg.so"
ls -lh "$DEST/" | sed 's/^/    /'
echo
file "$DEST/libffmpeg.so" | cut -c1-110 | sed 's/^/    /'
echo "    大小: $(stat -c%s "$DEST/libffmpeg.so") 字节"

echo
echo "========================================================"
echo "3) 顺便确认它真的完全静态"
echo "========================================================"
echo "    NEEDED 条数: $(readelf -d "$DEST/libffmpeg.so" 2>/dev/null | grep -c NEEDED)"
echo "    INTERP 段  : $(readelf -l "$DEST/libffmpeg.so" 2>/dev/null | grep -c INTERP)"

echo
echo "✅ 完成"
