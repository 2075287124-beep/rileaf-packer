#!/bin/bash
# ============================================================================
# 把 Termux 的 ffmpeg 改造成「能放进 Android jniLibs」的形式
#
#   为什么：Android 10+ 禁止 App 从自己的数据目录执行文件（W^X），
#          唯一允许执行的是 nativeLibraryDir（lib/arm64-v8a/）。
#          而 jniLibs 只接受 lib*.so 命名 → 必须改名 + patchelf 改 NEEDED。
# ============================================================================
set +e

WORK=/tmp/ffm-test
FIX=$WORK/fixed

echo "========================================================"
echo "1) 装工具（patchelf + qemu）"
echo "========================================================"
if ! which patchelf >/dev/null 2>&1; then
  echo "  装 patchelf…"
  apt-get install -y -qq patchelf 2>&1 | tail -2
fi
if ! which qemu-aarch64-static >/dev/null 2>&1; then
  echo "  装 qemu-user-static…"
  apt-get install -y -qq qemu-user-static 2>&1 | tail -2
fi
echo "  patchelf: $(patchelf --version 2>&1 | head -1)"
echo "  qemu    : $(which qemu-aarch64-static 2>/dev/null || echo '（没装上）')"

echo
echo "========================================================"
echo "2) 解包 + 准备文件（改成 jniLibs 能接受的名字）"
echo "========================================================"
BUNDLE="/mnt/d/代码/python/agent工作区/川叶视频模块/assets/ffmpeg-bundle"
rm -rf "$WORK"; mkdir -p "$WORK" "$FIX"
cd "$WORK" || exit 1
# ⚠️ 每次都重新解包 —— 不要依赖 /tmp 的残留（会被系统清理）
if ! tar xzf "$BUNDLE" 2>/dev/null || [ ! -f ffmpeg ]; then
  echo "  ❌ 解包失败: $BUNDLE"
  exit 1
fi
echo "  解出 $(ls -1 | wc -l) 个文件"

cp ffmpeg "$FIX/libffmpeg.so"
echo "  ffmpeg → libffmpeg.so"

for base in libavcodec libavdevice libavfilter libavformat libavutil libswresample libswscale; do
  src=$(ls ${base}.so.* 2>/dev/null | head -1)
  if [ -n "$src" ]; then
    cp "$src" "$FIX/${base}.so"
    echo "  $src → ${base}.so"
  fi
done

echo
echo "  结果："
ls -la "$FIX" | sed 's/^/    /'

echo
echo "========================================================"
echo "3) patchelf：去掉 NEEDED 里的版本号"
echo "========================================================"
cd "$FIX" || exit 1
for f in libffmpeg.so libavcodec.so libavdevice.so libavfilter.so \
         libavformat.so libavutil.so libswresample.so libswscale.so; do
  [ -f "$f" ] || continue
  changed=0
  for old in $(patchelf --print-needed "$f" 2>/dev/null | grep -E '^lib(av|sw)'); do
    new=$(echo "$old" | sed -E 's/\.so\.[0-9]+.*$/.so/')
    if [ "$old" != "$new" ]; then
      patchelf --replace-needed "$old" "$new" "$f" 2>/dev/null
      changed=$((changed + 1))
    fi
  done
  # RUNPATH 原来指向 /data/data/com.termux/... → 改成「自己所在目录」
  patchelf --set-rpath '$ORIGIN' "$f" 2>/dev/null
  printf "  %-24s 改了 %d 处 NEEDED，RPATH=\$ORIGIN\n" "$f" "$changed"
done

echo
echo "========================================================"
echo "4) 验证：改完之后它要什么库"
echo "========================================================"
for f in libffmpeg.so libavcodec.so; do
  echo "  --- $f ---"
  readelf -d "$f" 2>/dev/null | grep -E "NEEDED|RUNPATH|RPATH" | sed 's/^/      /'
done

echo
echo "========================================================"
echo "5) 权限"
echo "========================================================"
chmod 755 "$FIX"/*.so
ls -la "$FIX" | grep -E '\.so$' | awk '{printf "    %s  %s\n", $1, $9}'

echo
echo "========================================================"
echo "6) 🎯 qemu 试跑（真验证库依赖对不对）"
echo "========================================================"
if which qemu-aarch64-static >/dev/null 2>&1; then
  cd "$FIX" || exit 1
  echo "  --- qemu-aarch64-static ./libffmpeg.so -version ---"
  out=$(qemu-aarch64-static ./libffmpeg.so -version 2>&1)
  rc=$?
  echo "$out" | head -8 | sed 's/^/      /'
  echo "  --- 退出码: $rc ---"
  if echo "$out" | grep -qi "ffmpeg version"; then
    echo "  ✅✅ ffmpeg 能跑起来了！库依赖正确"
  else
    echo "  ⚠️ 还不能跑，看上面的报错"
  fi
else
  echo "  （没 qemu，跳过——但这步很重要）"
fi

echo
echo "✅ 改造完成"
