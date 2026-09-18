#!/bin/bash
# WSL 环境体检脚本（只读，不安装任何东西）
echo "=== /root/kivy_build 内容 ==="
ls -la /root/kivy_build/ 2>/dev/null | head -25
echo
echo "--- 大小 ---"
du -sh /root/kivy_build 2>/dev/null
echo
echo "--- 里面有没有工程文件 ---"
find /root/kivy_build -maxdepth 2 \( -name 'buildozer.spec' -o -name 'main.py' \) 2>/dev/null
echo
echo "--- 有没有已构建的 APK ---"
find /root/kivy_build -name '*.apk' 2>/dev/null | head
echo
echo "=== 系统依赖检查（打包必需）==="
for p in git zip unzip autoconf libtool pkg-config zlib1g-dev libncurses-dev cmake libffi-dev libssl-dev ccache openjdk-17-jdk; do
  if dpkg -l "$p" 2>/dev/null | grep -q '^ii'; then
    echo "  OK   $p"
  else
    echo "  MISS $p"
  fi
done
echo
echo "=== pip 包检查 ==="
for p in buildozer cython; do
  if pip3 show "$p" >/dev/null 2>&1; then
    echo "  OK   $p ($(pip3 show "$p" 2>/dev/null | grep -i '^Version' | cut -d' ' -f2))"
  else
    echo "  MISS $p"
  fi
done
