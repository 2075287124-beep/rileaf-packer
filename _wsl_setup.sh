#!/bin/bash
# ============================================================================
# 川叶打包助手 —— WSL 打包环境准备
#
# 用途：补齐 buildozer 打包所需的系统依赖，并把工程复制到 WSL 本地
# 用法：
#   wsl -d Ubuntu -e bash "/mnt/d/.../_wsl_setup.sh"                      # 用默认工程
#   wsl -d Ubuntu -e bash "/mnt/d/.../_wsl_setup.sh" "/mnt/d/.../我的工程"   # 指定工程
# ============================================================================
set -e
set -o pipefail

echo "=========================================="
echo "1) 补齐系统编译依赖"
echo "=========================================="
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq

# 缺失的 5 个 + 打包常用的几个，一起装上（已装的会跳过）
apt-get install -y -qq \
  libncurses-dev \
  cmake \
  libffi-dev \
  libssl-dev \
  ccache \
  automake \
  libltdl-dev \
  patch \
  build-essential \
  libsqlite3-dev \
  pkg-config \
  aidl \
  autoconf \
  libtool \
  zlib1g-dev \
  openjdk-17-jdk

echo
echo "=========================================="
echo "2) 复查依赖"
echo "=========================================="
for p in git zip unzip autoconf libtool pkg-config zlib1g-dev libncurses-dev cmake libffi-dev libssl-dev ccache; do
  if dpkg -l "$p" 2>/dev/null | grep -q '^ii'; then
    echo "  OK   $p"
  else
    echo "  MISS $p"
  fi
done

echo
echo "=========================================="
echo "3) 复制工程到 WSL 本地（比 /mnt/d 快很多）"
echo "=========================================="

# ── 工程目录：可以用第 1 个参数指定（Windows 侧切换工程时传入）──────────
SRC="${1:-/mnt/d/代码/python/agent工作区/川叶视频模块}"
DST="/root/chuanye_build"

if [ ! -d "$SRC" ]; then
  echo "  ❌ 工程目录不存在: $SRC"
  exit 1
fi
echo "  源工程: $SRC"

# 打包前的自检提醒
[ -f "$SRC/main.py" ]        || echo "  ⚠️ 警告：工程里没有 main.py（Kivy 应用入口）"
[ -f "$SRC/buildozer.spec" ] || echo "  ⚠️ 警告：工程里没有 buildozer.spec（打包配置）"

# ─────────────────────────────────────────────────────────────────────
# 🔴 关键：绝对不要 rm -rf 整个 $DST！
#    $DST/.buildozer 里装着 python-for-android 【和全部编译缓存】，
#    删掉它 = 下一次构建要从头编译 CPython 和所有依赖（1~2 小时），
#    而且我们给 p4a 打的补丁（PYTHONPATH / gradle 内存）也一起没了。
#    （2026-09-18 踩过这个坑）
# ─────────────────────────────────────────────────────────────────────
mkdir -p "$DST"
if [ -d "$DST/.buildozer" ]; then
  echo "  ℹ️  保留已有的 .buildozer（p4a + 编译缓存，重建要 1~2 小时）"
  # 只清掉工程文件，留下 .buildozer
  find "$DST" -mindepth 1 -maxdepth 1 ! -name '.buildozer' -exec rm -rf {} + 2>/dev/null
else
  echo "  ℹ️  首次构建（还没有 .buildozer）"
  # 连隐藏文件一起清（但不删目录本身）
  find "$DST" -mindepth 1 -maxdepth 1 -exec rm -rf {} + 2>/dev/null
fi
mkdir -p "$DST"

# 整个工程复制过去，排除不需要的（备份 / 产物 / 缓存）
#   —— 以前是硬编码复制 4 个文件，现在改成通用复制，任何工程都能打
cd "$SRC"
tar cf - \
  --exclude='./APK输出' \
  --exclude='./备份' \
  --exclude='./build' \
  --exclude='./dist' \
  --exclude='./bin' \
  --exclude='./__pycache__' \
  --exclude='./.buildozer' \
  --exclude='./.git' \
  --exclude='*.apk' \
  --exclude='*.zip' \
  . | (cd "$DST" && tar xf -)

echo
echo "--- 复制结果（前 20 项）---"
ls -la "$DST" | head -20
echo
echo "--- 大小 ---"
du -sh "$DST"
echo
echo "--- 关键文件确认 ---"
for f in main.py buildozer.spec; do
  if [ -f "$DST/$f" ]; then echo "  ✅ $f"; else echo "  ❌ $f 缺失"; fi
done

echo
echo "=========================================="
echo "4) 环境就绪情况"
echo "=========================================="
echo "  buildozer: $(buildozer --version 2>/dev/null || echo '未安装')"
echo "  python3  : $(python3 -V 2>&1)"
echo "  java     : $(java -version 2>&1 | head -1)"
echo "  磁盘可用 : $(df -h / | tail -1 | awk '{print $4}')"

echo
echo "✅ 环境准备完成，可以开始打包"
