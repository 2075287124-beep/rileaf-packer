#!/bin/bash
# ============================================================================
# 验证 v2.8.8 APK：静态 ffmpeg 有没有真的打进 lib/arm64-v8a/
# ============================================================================
set +e

APK=/root/chuanye_build/bin/chuanye_video-2.8.8-arm64-v8a-debug.apk
TMP=/tmp/apk288

echo "========================================================"
echo "1) APK 本体"
echo "========================================================"
ls -lh "$APK" | sed 's/^/  /'

echo
echo "========================================================"
echo "2) 🎯 关键：libffmpeg.so 打进 APK 了吗"
echo "========================================================"
unzip -l "$APK" 2>/dev/null | grep -iE "ffmpeg" | sed 's/^/  /'

echo
echo "========================================================"
echo "3) lib/arm64-v8a/ 里都有什么"
echo "========================================================"
unzip -l "$APK" 2>/dev/null | awk '/lib\/arm64-v8a\//{printf "  %12s B   %s\n", $1, $4}' | head -20

echo
echo "========================================================"
echo "4) main.pyc 里的新代码（挖开 private.tar）"
echo "========================================================"
rm -rf "$TMP"; mkdir -p "$TMP"; cd "$TMP" || exit 1
unzip -q -o "$APK" assets/private.tar 2>/dev/null
tar xf assets/private.tar 2>/dev/null
if [ -f main.pyc ]; then
  echo "  main.pyc 大小: $(stat -c%s main.pyc) 字节"
  printf "  %-32s %s 次\n" "_android_native_lib_dir"  "$(grep -ac '_android_native_lib_dir' main.pyc)"
  printf "  %-32s %s 次\n" "nativeLibraryDir"        "$(grep -ac 'nativeLibraryDir' main.pyc)"
  printf "  %-32s %s 次\n" "libffmpeg.so"            "$(grep -ac 'libffmpeg' main.pyc)"
  printf "  %-32s %s 次\n" "版本串 2.8.8"            "$(grep -ac '2.8.8' main.pyc)"
else
  echo "  ❌ 没找到 main.pyc"
fi

echo
echo "========================================================"
echo "5) 版本号"
echo "========================================================"
AAPT=$(find /root/.buildozer/android/platform/android-sdk/build-tools -name aapt2 2>/dev/null | head -1)
if [ -n "$AAPT" ]; then
  "$AAPT" dump badging "$APK" 2>/dev/null | grep -E "^package:|^application-label:" | sed 's/^/  /'
fi

echo
echo "========================================================"
echo "6) 确认它是【静态】的（NEEDED 应该 = 0）"
echo "========================================================"
if [ -f /tmp/ffm-dl/ext/imageio_ffmpeg/binaries/* ]; then
  FF=$(ls /tmp/ffm-dl/ext/imageio_ffmpeg/binaries/* 2>/dev/null | head -1)
  echo "  参考文件: $FF"
  echo "  NEEDED 条数: $(readelf -d "$FF" 2>/dev/null | grep -c NEEDED)"
fi
echo "  libs/ 里的那份:"
ls -lh "/mnt/d/代码/python/agent工作区/川叶视频模块/libs/arm64-v8a/" 2>/dev/null | sed 's/^/    /'

echo
echo "✅ 验证完成"
