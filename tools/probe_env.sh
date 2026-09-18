#!/bin/bash
# ============================================================================
# 只读探测：列出当前打包环境的完整状态
#   —— 给「一键环境搭建」脚本当蓝本，不改动任何东西
# ============================================================================
set +e

echo "===== 1) 系统 ====="
cat /etc/os-release 2>/dev/null | grep -E '^(NAME|VERSION_ID|VERSION_CODENAME)=' | sed 's/^/  /'
echo "  架构: $(uname -m)"
echo "  磁盘可用: $(df -h / | tail -1 | awk '{print $4}')"
echo "  CPU核心: $(nproc)"

echo
echo "===== 2) apt 源 ====="
grep -vE '^\s*(#|$)' /etc/apt/sources.list 2>/dev/null | head -6 | sed 's/^/  /'
ls /etc/apt/sources.list.d/ 2>/dev/null | sed 's/^/  .d: /'

echo
echo "===== 3) 系统依赖 ====="
for p in git zip unzip autoconf automake libtool pkg-config zlib1g-dev \
         libncurses-dev cmake libffi-dev libssl-dev ccache build-essential \
         libsqlite3-dev aidl openjdk-17-jdk libltdl-dev patch python3-pip \
         python3-venv libc6-dev; do
  if dpkg -l "$p" 2>/dev/null | grep -q '^ii'; then
    echo "  OK   $p"
  else
    echo "  MISS $p"
  fi
done

echo
echo "===== 4) Python / pip ====="
echo "  $(python3 -V 2>&1)"
echo "  $(pip3 --version 2>&1 | head -1)"
for p in buildozer cython; do
  v=$(pip3 show "$p" 2>/dev/null | grep -i '^Version' | cut -d' ' -f2)
  echo "  $p = ${v:-MISS}"
done
echo "  --- /root/.config/pip/pip.conf ---"
cat /root/.config/pip/pip.conf 2>/dev/null | sed 's/^/    /'

echo
echo "===== 5) Java ====="
java -version 2>&1 | head -2 | sed 's/^/  /'
echo "  JAVA_HOME=${JAVA_HOME:-（未设置）}"

echo
echo "===== 6) Android SDK / NDK ====="
P=/root/.buildozer/android/platform
echo "  目录: $P"
if [ -d "$P/android-sdk" ]; then
  echo "  SDK: ✅"
  echo "    platforms    : $(ls "$P/android-sdk/platforms" 2>/dev/null | tr '\n' ' ')"
  echo "    build-tools  : $(ls "$P/android-sdk/build-tools" 2>/dev/null | tr '\n' ' ')"
  echo "    cmdline-tools: $(ls "$P/android-sdk/cmdline-tools" 2>/dev/null | tr '\n' ' ')"
  echo "    platform-tools: $(ls -d "$P/android-sdk/platform-tools" 2>/dev/null | wc -l)"
else
  echo "  SDK: ❌ 没有"
fi
echo "  NDK: $(ls -d "$P"/android-ndk-r* 2>/dev/null | tr '\n' ' ')"
echo "  总大小: $(du -sh "$P" 2>/dev/null | awk '{print $1}')"

echo
echo "===== 7) Gradle ====="
echo "  wrapper dists:"
ls ~/.gradle/wrapper/dists/ 2>/dev/null | sed 's/^/    /'
echo "  ~/.gradle/gradle.properties:"
cat ~/.gradle/gradle.properties 2>/dev/null | sed 's/^/    /'

echo
echo "===== 8) buildozer 全局配置 ====="
cat ~/.buildozer/global.conf 2>/dev/null | sed 's/^/  /' || echo "  （无）"

echo
echo "===== 9) p4a 补丁痕迹 ====="
P4A=/usr/local/lib/python3.12/dist-packages/pythonforandroid
echo "  位置: $P4A"
if [ -d "$P4A" ]; then
  echo "  --- build.py 里的 PYTHONPATH 补丁 ---"
  grep -n "PYTHONPATH" "$P4A/build.py" 2>/dev/null | head -4 | sed 's/^/    /'
  echo "  --- gradle.properties 模板的内存设置 ---"
  find "$P4A/bootstraps" -name 'gradle.properties' 2>/dev/null | while read -r f; do
    echo "    $f"
    grep -E 'jvmargs|workers' "$f" 2>/dev/null | sed 's/^/      /'
  done
fi

echo
echo "===== 10) 工程副本 ====="
ls -la /root/chuanye_build 2>/dev/null | head -14 | sed 's/^/  /'

echo
echo "===== 11) 已构建的 APK ====="
ls -lh /root/chuanye_build/bin/*.apk 2>/dev/null | sed 's/^/  /' || echo "  （无）"

echo
echo "✅ 探测完毕（以上全是只读，没有改任何东西）"
