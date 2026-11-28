#!/bin/bash
# ============================================================================
# 看看构建过程中还需不需要「翻墙」级别的网络
# ============================================================================
set +e
cd /root/chuanye_build || exit 1
L=build.log

echo "========================================================"
echo "1) 当前进度（最后 5 行）"
echo "========================================================"
tail -5 "$L" | sed 's/\x1b\[[0-9;]*m//g' | cut -c1-120

echo
echo "========================================================"
echo "2) 已经从 GitHub clone 过什么（这些已完成，不用再连）"
echo "========================================================"
grep -oE "Cloning into '[^']+'" "$L" | sed "s/Cloning into //" | tail -8
echo "  总计 clone 次数: $(grep -c 'Cloning into' "$L")"

echo
echo "========================================================"
echo "3) 最近还有没有在下载东西"
echo "========================================================"
echo "  --- pip / 源码下载 ---"
grep -oE "Downloading [^ ]{1,60}" "$L" | tail -6
echo "  --- 最近 20 行里有没有网络动作 ---"
tail -20 "$L" | sed 's/\x1b\[[0-9;]*m//g' | grep -iE "download|cloning|fetch|http" | tail -5 || echo "    （没有，在本地编译）"

echo
echo "========================================================"
echo "4) 编译进度"
echo "========================================================"
echo "  已 Prebuilding 的 recipe 数: $(grep -c 'Prebuilding' "$L")"
echo "  已 Building 的 recipe 数   : $(grep -c 'Building.*for arm64-v8a' "$L")"
echo "  已完成的 recipe            :"
ls /root/chuanye_build/.buildozer/android/platform/build-arm64-v8a/build/other_builds/ 2>/dev/null | sed 's/^/    /'

echo
echo "========================================================"
echo "5) 关键：后面一定还需要联网的环节"
echo "========================================================"
echo "  · Gradle 拉 Maven 依赖 → 已配【阿里镜像】✅ 国内直连"
echo "  · pip 装 python 包     → 已配【清华镜像】✅ 国内直连"
echo "  · SDK/NDK/Gradle 本体  → 早就下好了 ✅ 不再联网"
echo "  · 少数 recipe 从 GitHub 拉源码 → ⚠️ 这个要能连 github"

echo
echo "✅ 检查完成"
