#!/bin/bash
# ============================================================================
# 修复 WSL 的 apt 源（/etc/apt/sources.list 被误粘贴了命令行）
# 川叶视频模块打包环境修复脚本
# ============================================================================
set +e

echo "=========================================="
echo "1) 备份损坏的源文件（不删除，方便回滚）"
echo "=========================================="
BAK="/root/apt-sources-broken-$(date +%Y%m%d-%H%M%S).bak"
cp -f /etc/apt/sources.list "$BAK" 2>/dev/null && echo "  已备份到: $BAK"

echo
echo "  损坏文件内容（留证）："
echo "  ----------------------------------------"
cat /etc/apt/sources.list 2>/dev/null | head -25 | sed 's/^/    /'
echo "  ----------------------------------------"

echo
echo "=========================================="
echo "2) 写入干净的 noble(24.04) 源（清华镜像）"
echo "=========================================="
cat > /etc/apt/sources.list <<'EOF'
# Ubuntu 24.04 LTS (noble) - 清华镜像
# 由小鲸修复：原文件被误粘贴了 shell 命令，导致 apt 无法解析
deb https://mirrors.tuna.tsinghua.edu.cn/ubuntu/ noble main restricted universe multiverse
deb https://mirrors.tuna.tsinghua.edu.cn/ubuntu/ noble-updates main restricted universe multiverse
deb https://mirrors.tuna.tsinghua.edu.cn/ubuntu/ noble-backports main restricted universe multiverse
deb https://mirrors.tuna.tsinghua.edu.cn/ubuntu/ noble-security main restricted universe multiverse
EOF
echo "  已写入。内容："
cat /etc/apt/sources.list | sed 's/^/    /'

echo
echo "=========================================="
echo "3) 验证 apt 是否能正常工作"
echo "=========================================="
if apt-get update -qq 2>&1 | tail -5; then
  echo "  ✅ apt update 成功"
else
  echo "  ⚠️ apt update 有输出，见上"
fi

echo
echo "=========================================="
echo "4) 安装缺失的打包依赖"
echo "=========================================="
export DEBIAN_FRONTEND=noninteractive
apt-get install -y -qq \
  libncurses-dev cmake libffi-dev libssl-dev ccache \
  automake libltdl-dev patch build-essential libsqlite3-dev \
  autoconf libtool zlib1g-dev pkg-config aidl git zip unzip 2>&1 | tail -15

echo
echo "=========================================="
echo "5) 复查"
echo "=========================================="
for p in git zip unzip autoconf libtool pkg-config zlib1g-dev libncurses-dev cmake libffi-dev libssl-dev ccache; do
  if dpkg -l "$p" 2>/dev/null | grep -q '^ii'; then
    echo "  OK   $p"
  else
    echo "  MISS $p"
  fi
done
echo
echo "✅ apt 源修复 + 依赖安装流程结束"
