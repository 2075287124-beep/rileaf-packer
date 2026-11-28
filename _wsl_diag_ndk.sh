#!/bin/bash
# ============================================================================
# 诊断：构建失败的 "Couldn't find executable for CC"（NDK clang 找不到）
# ============================================================================
set +e

NDK=/root/.buildozer/android/platform/android-ndk-r25b
PLAT=/root/.buildozer/android/platform
P4A=/root/chuanye_build/.buildozer/android/platform/python-for-android

echo "========================================================"
echo "1) platform 目录里都有什么"
echo "========================================================"
ls -la "$PLAT" 2>/dev/null

echo
echo "========================================================"
echo "2) NDK 目录"
echo "========================================================"
if [ -d "$NDK" ]; then
  echo "  ✅ 存在: $NDK"
  echo "  大小  : $(du -sh "$NDK" 2>/dev/null | awk '{print $1}')"
  echo "  顶层  : $(ls "$NDK" 2>/dev/null | tr '\n' ' ')"
else
  echo "  ❌ 不存在: $NDK"
fi

echo
echo "========================================================"
echo "3) 那个 clang 到底在不在"
echo "========================================================"
CLANG="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/clang"
if [ -e "$CLANG" ]; then
  ls -la "$CLANG"
  [ -x "$CLANG" ] && echo "  ✅ 可执行" || echo "  ⚠️ 没有执行权限！"
  "$CLANG" --version 2>&1 | head -2
else
  echo "  ❌ 不存在: $CLANG"
fi
echo "  --- prebuilt 下有什么 ---"
ls -la "$NDK/toolchains/llvm/prebuilt/" 2>/dev/null
echo "  --- 全盘找 clang（最多 5 个）---"
find "$PLAT" -maxdepth 8 -name 'clang' -type f 2>/dev/null | head -5

echo
echo "========================================================"
echo "4) NDK 版本信息"
echo "========================================================"
cat "$NDK/source.properties" 2>/dev/null

echo
echo "========================================================"
echo "5) p4a 是哪个版本（这次是重新 clone 的 master）"
echo "========================================================"
if [ -f "$P4A/pythonforandroid/__init__.py" ]; then
  grep -h '__version__' "$P4A/pythonforandroid/__init__.py"
  cd "$P4A" || exit
  echo "  git  : $(git log -1 --format='%h  %ad  %s' --date=short 2>/dev/null)"
  echo "  分支 : $(git rev-parse --abbrev-ref HEAD 2>/dev/null)"
  echo "  标签 : $(git describe --tags 2>/dev/null)"
else
  echo "  ❌ p4a 不在 $P4A"
fi

echo
echo "========================================================"
echo "6) p4a 推荐的 NDK 版本"
echo "========================================================"
grep -n 'recommended_ndk' "$P4A/pythonforandroid/recommendations.py" 2>/dev/null | head -5

echo
echo "========================================================"
echo "7) p4a 在哪儿抛的这个错"
echo "========================================================"
grep -rn "find executable for CC" "$P4A/pythonforandroid/" 2>/dev/null | head -3

echo
echo "========================================================"
echo "8) 编译缓存现在多大（CPython 编译到哪了）"
echo "========================================================"
du -sh /root/chuanye_build/.buildozer 2>/dev/null
ls /root/chuanye_build/.buildozer/android/platform/build-arm64-v8a/build/other_builds/ 2>/dev/null | head -20

echo
echo "✅ 诊断完成"
