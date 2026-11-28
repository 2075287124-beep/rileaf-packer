#!/bin/bash
# ============================================================================
# 诊断 NDK 符号链接被解坏的问题
# ============================================================================
set +e

PLAT=/root/.buildozer/android/platform
NDK=$PLAT/android-ndk-r25b
BIN=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin
ZIP=$PLAT/android-ndk-r25b-linux.zip

echo "========================================================"
echo "1) 那个 8 字节的 clang 里写着什么"
echo "========================================================"
cat "$BIN/clang" 2>/dev/null
echo "   ↑ 这就是它该指向的目标名"

echo
echo "========================================================"
echo "2) bin 目录里的 clang* 都是什么"
echo "========================================================"
ls -la "$BIN" 2>/dev/null | grep -i clang | head -20

echo
echo "========================================================"
echo "3) zip 里怎么记录 clang 的"
echo "========================================================"
echo "  --- unzip -l ---"
unzip -l "$ZIP" 2>/dev/null | grep -E 'bin/clang(-[0-9]+)?$' | head -10
echo "  --- zipinfo（看属性，l=符号链接）---"
zipinfo "$ZIP" 2>/dev/null | grep -E 'bin/clang' | head -10

echo
echo "========================================================"
echo "4) 整个 NDK 里有多少「疑似被解坏的符号链接」"
echo "========================================================"
echo "  小于 200 字节的普通文件数："
find "$NDK" -type f -size -200c 2>/dev/null | wc -l
echo "  前 15 个："
find "$NDK" -type f -size -200c 2>/dev/null | head -15
echo
echo "  NDK 里的真符号链接数（没坏的）："
find "$NDK" -type l 2>/dev/null | wc -l

echo
echo "========================================================"
echo "5) 对比：NDK 里别的重要工具还好吗"
echo "========================================================"
for f in clang clang++ ld lld llvm-ar llvm-ranlib; do
  p="$BIN/$f"
  if [ -e "$p" ]; then
    printf "  %-14s %8s bytes  %s\n" "$f" "$(stat -c%s "$p" 2>/dev/null)" "$(stat -c%A "$p" 2>/dev/null)"
  else
    printf "  %-14s 不存在\n" "$f"
  fi
done

echo
echo "========================================================"
echo "6) zip 是从哪来的（校验一下完整性）"
echo "========================================================"
ls -lh "$ZIP"
echo "  --- 测试 zip 完整性（可能较慢）---"
unzip -t "$ZIP" 2>&1 | tail -3

echo
echo "✅ 诊断完成"
