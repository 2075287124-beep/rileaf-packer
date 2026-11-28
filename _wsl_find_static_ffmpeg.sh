#!/bin/bash
# ============================================================================
# 找「静态编译的 aarch64 ffmpeg」—— 单文件、无依赖，最适合塞进 jniLibs
#   imageio-ffmpeg 这个包会在 wheel 里带不同平台的静态 ffmpeg
# ============================================================================
set +e

DL=/tmp/ffm-dl
rm -rf "$DL"; mkdir -p "$DL"; cd "$DL" || exit 1

echo "========================================================"
echo "1) 试下载 imageio-ffmpeg（aarch64 版）"
echo "========================================================"
pip download imageio-ffmpeg --only-binary=:all: \
    --platform manylinux2014_aarch64 -d "$DL" --no-deps 2>&1 | tail -6
echo "  下载到的文件："
ls -la | sed 's/^/    /'

echo
echo "========================================================"
echo "2) 解出里面的 ffmpeg"
echo "========================================================"
for w in *.whl; do
  [ -f "$w" ] || continue
  unzip -o -q "$w" -d ext 2>/dev/null
done
echo "  找到的 ffmpeg："
find ext -type f -name 'ffmpeg*' 2>/dev/null | sed 's/^/    /'

FF=$(find ext -type f -name 'ffmpeg*' 2>/dev/null | head -1)
if [ -z "$FF" ]; then
  echo "  ❌ 没找到，换个来源"
  exit 1
fi

echo
echo "========================================================"
echo "3) 它是什么货色（架构 / 静态还是动态）"
echo "========================================================"
file "$FF" | sed 's/^/  /'
echo "  大小: $(du -h "$FF" | awk '{print $1}')"
echo
echo "  --- 动态库需求（NEEDED）---"
readelf -d "$FF" 2>/dev/null | grep NEEDED | sed 's/^/    /'
echo "  --- 程序解释器（interpreter）---"
readelf -l "$FF" 2>/dev/null | grep -A1 "INTERP" | head -4 | sed 's/^/    /'
echo "  --- 有没有 .so 版本（动态）还是全静态 ---"
readelf -d "$FF" 2>/dev/null | grep -c NEEDED

echo
echo "========================================================"
echo "4) 复制出来备用"
echo "========================================================"
cp "$FF" /tmp/ffm-static-aarch64 2>/dev/null && \
  echo "  ✅ 已复制到 /tmp/ffm-static-aarch64（$(stat -c%s /tmp/ffm-static-aarch64) 字节）"

echo
echo "✅ 完成"
