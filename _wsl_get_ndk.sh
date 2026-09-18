#!/bin/bash
# ============================================================================
# 用国内镜像预置 Android NDK（绕过 dl.google.com 被墙）
# buildozer 硬编码从 dl.google.com 下载，国内不通 → 提前放好它就会跳过
# ============================================================================
set +e

NDK_VER=r25b
PLATFORM=/root/.buildozer/android/platform
ARCHIVE=android-ndk-${NDK_VER}-linux.zip
UNPACKED=android-ndk-${NDK_VER}
TARGET=${PLATFORM}/android-ndk-r${NDK_VER}

echo "=========================================="
echo "1) 先看 buildozer 期望的目录名"
echo "=========================================="
grep -n 'ndk_dir = ' /usr/local/lib/python3.12/dist-packages/buildozer/targets/android.py | head -5
echo "  （若已存在则跳过下载）: $TARGET"
if [ -d "$TARGET" ]; then
  echo "  ✅ NDK 已存在，无需下载"
  exit 0
fi

echo
echo "=========================================="
echo "2) 从国内镜像下载 NDK（约 600MB，后台可续传）"
echo "=========================================="
mkdir -p "$PLATFORM"
cd "$PLATFORM" || exit 1

MIRRORS=(
  "https://mirrors.cloud.tencent.com/AndroidSDK/${ARCHIVE}"
  "https://mirrors.aliyun.com/android.googlesource.com/android-ndk/${ARCHIVE}"
  "https://mirrors.tuna.tsinghua.edu.cn/android/repository/${ARCHIVE}"
)

OK=0
for url in "${MIRRORS[@]}"; do
  echo "--- 尝试: $url"
  if curl -L --fail --retry 3 --retry-delay 3 -C - --connect-timeout 15 \
          -o "$ARCHIVE" "$url" 2>&1 | tail -3; then
    SIZE=$(stat -c%s "$ARCHIVE" 2>/dev/null || echo 0)
    echo "    下载完成，大小: $((SIZE/1024/1024)) MB"
    if [ "$SIZE" -gt 100000000 ]; then
      OK=1
      break
    else
      echo "    文件太小，可能不是完整包，换镜像"
    fi
  else
    echo "    失败，换下一个镜像"
  fi
done

if [ "$OK" != "1" ]; then
  echo
  echo "❌ 所有镜像都失败"
  exit 1
fi

echo
echo "=========================================="
echo "3) 解压 NDK"
echo "=========================================="
if command -v unzip > /dev/null 2>&1; then
  unzip -q -o "$ARCHIVE" 2>&1 | tail -3
else
  python3 -c "import zipfile; zipfile.ZipFile('$ARCHIVE').extractall('.')" 2>&1 | tail -3
fi

if [ -d "$UNPACKED" ]; then
  rm -rf "$TARGET"
  mv "$UNPACKED" "$TARGET"
  echo "  ✅ 已就位: $TARGET"
else
  echo "  ❌ 解压后找不到 $UNPACKED"
  ls -d android-ndk* 2>/dev/null
  exit 1
fi

echo
echo "=========================================="
echo "4) 验证"
echo "=========================================="
echo "  目录大小: $(du -sh "$TARGET" 2>/dev/null | cut -f1)"
echo "  关键文件:"
ls "$TARGET" 2>/dev/null | head -8
echo
echo "  NDK 内 clang 是否存在:"
find "$TARGET" -name 'clang' -type f 2>/dev/null | head -3

echo
echo "✅ NDK 预置完成，buildozer 将跳过下载"
