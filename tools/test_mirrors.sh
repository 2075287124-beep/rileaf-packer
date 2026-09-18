#!/bin/bash
# ============================================================================
# 用「官方清单里的正确文件名」重测腾讯镜像
#   如果这些都通 → 没 VPN 的用户也能一键装齐 SDK
# ============================================================================
set +e

echo "========================================================"
echo "腾讯镜像 vs 官方（HEAD 范围请求 0-500 字节）"
echo "========================================================"
for f in \
  platform-34-ext7_r03.zip \
  platform-33-ext3_r03.zip \
  build-tools_r35_linux.zip \
  build-tools_r34-linux.zip \
  platform-tools_r37.0.1-linux.zip \
  commandlinetools-linux-16111833_latest.zip \
  commandlinetools-linux-11076708_latest.zip \
  android-ndk-r25b-linux.zip ; do

  printf "  %-46s" "$f"
  for base in \
      "https://mirrors.cloud.tencent.com/AndroidSDK" \
      "https://dl.google.com/android/repository" ; do
    code=$(curl -sS -m 15 -o /dev/null -w '%{http_code}' -r 0-500 -L "$base/$f" 2>/dev/null)
    got=$(curl -sS -m 15 -o /dev/null -w '%{size_download}' -r 0-500 -L "$base/$f" 2>/dev/null)
    printf "  [%s/%sB]" "${code:-ERR}" "${got:-0}"
  done
  echo "   (左=腾讯 右=官方)"
done

echo
echo "========================================================"
echo "腾讯镜像的文件名规律（试常见前缀）"
echo "========================================================"
for f in \
  repository2-3.xml repository2-1.xml \
  android-ndk-r25b-linux.zip android-ndk-r26d-linux.zip \
  platform-35_r01.zip platform-35-ext1_r01.zip \
  build-tools_r36_linux.zip ; do
  code=$(curl -sS -m 15 -o /dev/null -w '%{http_code}' -r 0-500 -L "https://mirrors.cloud.tencent.com/AndroidSDK/$f" 2>/dev/null)
  printf "  [%s] %s\n" "${code:-ERR}" "$f"
done

echo
echo "========================================================"
echo "本机 SDK 里已装组件的真实目录名（对照用）"
echo "========================================================"
ls /root/.buildozer/android/platform/android-sdk/platforms/ 2>/dev/null | sed 's/^/  platforms\//'
ls /root/.buildozer/android/platform/android-sdk/build-tools/ 2>/dev/null | sed 's/^/  build-tools\//'
ls /root/.buildozer/android/platform/android-sdk/ 2>/dev/null | sed 's/^/  /'
for p in platforms/android-34 build-tools/35.0.0 platform-tools; do
  f="/root/.buildozer/android/platform/android-sdk/$p/source.properties"
  if [ -f "$f" ]; then
    echo "  --- $p/source.properties ---"
    cat "$f" | sed 's/^/      /'
  fi
done

echo
echo "✅ 完成"
