#!/bin/bash
# ============================================================================
# 验证 APK：确认这次的修复真的打进去了
# ============================================================================
set +e

APK=/root/chuanye_build/bin/chuanye_video-2.8.7-arm64-v8a-debug.apk
TMP=/tmp/apkverify

echo "========================================================"
echo "1) APK 本体"
echo "========================================================"
ls -lh "$APK"

echo
echo "========================================================"
echo "2) 顶层关键文件"
echo "========================================================"
unzip -l "$APK" 2>/dev/null | grep -E "private.tar|libpython|classes.dex|libssl|libcrypto|libffmpeg" | head -10

echo
echo "========================================================"
echo "3) 挖开 assets/private.tar（p4a 把工程塞在这里）"
echo "========================================================"
rm -rf "$TMP"; mkdir -p "$TMP"; cd "$TMP" || exit 1
unzip -q -o "$APK" assets/private.tar 2>/dev/null
tar xf assets/private.tar 2>/dev/null
echo "  里面的内容："
ls -la | head -20

echo
echo "========================================================"
echo "4) 🔍 核心验证：main.pyc 里有没有这次的修复"
echo "========================================================"
if [ -f main.pyc ]; then
  echo "  main.pyc 大小 : $(stat -c%s main.pyc) 字节"
  echo "  main.pyc 时间 : $(stat -c%y main.pyc | cut -c1-19)"
  echo
  # ⚠️ 注意：strings 只看 ASCII 可打印字符，中文串必须用 grep -a（把二进制当文本）
  printf "  %-38s %s\n" "_ensure_writable_streams 出现" "$(grep -ac '_ensure_writable_streams' main.pyc) 次"
  printf "  %-38s %s\n" "_YdlLogger 出现"              "$(grep -ac '_YdlLogger' main.pyc) 次"
  printf "  %-38s %s\n" "中文日志「已修复不可写」出现"    "$(grep -ac '已修复不可写' main.pyc) 次"
  printf "  %-38s %s\n" "版本串 2.8.7-stream-fix 出现"  "$(grep -ac '2.8.7-stream-fix' main.pyc) 次"
  echo
  echo "  --- 抓到的版本串 ---"
  strings main.pyc | grep -oE "v?2\.8\.[0-9]+[a-z-]*" | sort -u | head -5
else
  echo "  ❌ 没找到 main.pyc！"
fi

echo
echo "========================================================"
echo "5) 📦 内置 ffmpeg 还在不在（上次真机已确认它能用）"
echo "========================================================"
ls -lh assets/ 2>/dev/null | head -6
if [ -e assets/ffmpeg-bundle ]; then
  echo "  ✅ assets/ffmpeg-bundle 在（$(stat -c%s assets/ffmpeg-bundle) 字节）"
else
  echo "  ⚠️ assets/ffmpeg-bundle 不在"
fi

echo
echo "========================================================"
echo "6) 版本号对不对"
echo "========================================================"
AAPT=$(find /root/.buildozer/android/platform/android-sdk/build-tools -name aapt2 2>/dev/null | head -1)
if [ -n "$AAPT" ]; then
  "$AAPT" dump badging "$APK" 2>/dev/null | grep -E "^package|^application-label" | head -3
else
  echo "  （没找到 aapt2，跳过）"
fi

echo
echo "✅ 验证完成"
