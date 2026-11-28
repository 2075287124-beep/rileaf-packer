#!/bin/bash
# ============================================================================
# 修复 NDK：clang 符号链接被解成了 8 字节的普通文件
#   zip 本身是好的，重新解压即可；顺带全量校验所有符号链接
# ============================================================================
set +e

PLAT=/root/.buildozer/android/platform
ZIP=$PLAT/android-ndk-r25b-linux.zip
NDK=$PLAT/android-ndk-r25b
BIN=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin

echo "========================================================"
echo "0) 先确认没有残留的 buildozer 在跑"
echo "========================================================"
pkill -f 'buildozer android debug' 2>/dev/null && echo "  已终止残留进程" || echo "  没有残留进程"

echo
echo "========================================================"
echo "1) zip 里有几个符号链接（作为校验基准）"
echo "========================================================"
zipinfo "$ZIP" 2>/dev/null | awk '$1 ~ /^l/ {print $NF}' > /tmp/ndk_links.txt
TOTAL=$(wc -l < /tmp/ndk_links.txt)
echo "  zip 里共 $TOTAL 个符号链接"
echo "  前 8 个："
head -8 /tmp/ndk_links.txt | sed 's/^/    /'

echo
echo "========================================================"
echo "2) 重新解压 NDK（zip 已验证完整，507MB）"
echo "========================================================"
cd "$PLAT" || exit 1
rm -rf "$NDK"
echo "  解压中，1~3 分钟…"
time unzip -q -o "$ZIP" 2>&1 | tail -3
echo "  解压结束"

echo
echo "========================================================"
echo "3) 校验：zip 里的符号链接，现在都还是符号链接吗"
echo "========================================================"
BAD=0
while read -r p; do
  [ -z "$p" ] && continue
  if [ ! -L "$PLAT/$p" ]; then
    BAD=$((BAD + 1))
    if [ "$BAD" -le 10 ]; then
      echo "  ❌ 仍是普通文件: $p"
    fi
  fi
done < /tmp/ndk_links.txt
echo "  ------------------------------"
echo "  坏的: $BAD / $TOTAL"
if [ "$BAD" = "0" ]; then
  echo "  ✅ 全部正常"
fi

echo
echo "========================================================"
echo "4) 重点复查 clang"
echo "========================================================"
ls -la "$BIN/clang" "$BIN/clang++" "$BIN/ld" 2>/dev/null
echo "  --- clang --version ---"
"$BIN/clang" --version 2>&1 | head -3
echo "  --- clang-14 文件大小（应为 130MB 左右）---"
ls -lh "$BIN/clang-14" 2>/dev/null | awk '{print "    " $5, $9}'

echo
echo "========================================================"
echo "5) NDK 现在的符号链接总数 / 大小"
echo "========================================================"
echo "  符号链接: $(find "$NDK" -type l 2>/dev/null | wc -l) 个"
echo "  总大小  : $(du -sh "$NDK" 2>/dev/null | awk '{print $1}')"

echo
echo "========================================================"
echo "6) 顺便确认编译缓存还在（重跑不用从头来）"
echo "========================================================"
du -sh /root/chuanye_build/.buildozer 2>/dev/null
echo "  已编译的 recipe:"
ls /root/chuanye_build/.buildozer/android/platform/build-arm64-v8a/build/other_builds/ 2>/dev/null | sed 's/^/    /'

echo
echo "✅ 修复完成"
