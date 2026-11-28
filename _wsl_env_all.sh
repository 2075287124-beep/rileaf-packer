#!/bin/bash
# ============================================================================
#  川叶打包助手 · 一键搭建 Android 打包环境
# ============================================================================
#  目标：从一台干净的 WSL Ubuntu，变成能打包 APK 的环境 —— 全程不用 VPN。
#
#  用法：
#      bash _wsl_env_all.sh            # 体检 + 缺啥装啥（重复跑也安全）
#      bash _wsl_env_all.sh --check    # 只体检，绝不改动任何东西
#      bash _wsl_env_all.sh --force    # 已存在的组件也重装
#
#  六步：
#      1. apt 源→清华（按发行版代号动态生成） + 系统编译依赖 + JDK17
#      2. pip 源→清华 + 免锁，装 buildozer / cython
#      3. Android SDK 组件（platform-34 / build-tools 35 / platform-tools
#         / cmdline-tools）—— 直接从腾讯镜像下 zip，绕开连不上的 sdkmanager
#      4. Android NDK r25b
#      5. Gradle 8.14.3 —— 下载后按 Gradle 自己的算法(MD5→base32)放对位置
#      6. 打补丁：buildozer 兜底 / gradle 内存 4G / Maven 阿里镜像 / p4a
#
#  设计原则：
#      · 幂等   —— 重复跑多少遍都安全，装好的会跳过
#      · 不猜   —— 所有镜像 URL 与文件名都实测过（2026-09-18）
#      · 留证   —— 改任何文件之前先备份
#      · 不依赖 VPN —— 全走国内镜像
# ============================================================================

set +e

MODE="${1:-install}"
FORCE=0
CHECK_ONLY=0
case "$MODE" in
  --check) CHECK_ONLY=1 ;;
  --force) FORCE=1 ;;
esac

# ------------------------------------------------------------------ 镜像地址
# 全部实测可用（2026-09-18）
MIRROR_UBUNTU="https://mirrors.tuna.tsinghua.edu.cn/ubuntu"
MIRROR_PYPI="https://pypi.tuna.tsinghua.edu.cn/simple/"
# 腾讯这个仓库是 dl.google.com/android/repository 的完整镜像，文件名一模一样
MIRROR_ANDROID="https://mirrors.cloud.tencent.com/AndroidSDK"
MIRROR_GRADLE=(
  "https://mirrors.cloud.tencent.com/gradle"
  "https://mirrors.aliyun.com/macports/distfiles/gradle"
  "https://services.gradle.org/distributions"
)
FALLBACK_GOOGLE="https://dl.google.com/android/repository"

# ------------------------------------------------------------------ 版本
SDK_ROOT="/root/.buildozer/android/platform"
SDK_DIR="$SDK_ROOT/android-sdk"
DL_CACHE="/root/.chuanye_dl"

SDK_CLT_ZIP="commandlinetools-linux-11076708_latest.zip"
SDK_PLATFORM_ZIP="platform-34-ext7_r03.zip"
SDK_PLATFORM_NAME="android-34"
SDK_BT_ZIP="build-tools_r35_linux.zip"
SDK_BT_NAME="35.0.0"
SDK_PT_ZIP="platform-tools_r34.0.5-linux.zip"

NDK_ZIP="android-ndk-r25b-linux.zip"
NDK_NAME="android-ndk-r25b"

GRADLE_VER="8.14.3"
GRADLE_ZIP="gradle-${GRADLE_VER}-all.zip"
# ⚠️ 这个 URL 是 hash 目录名的输入，不能随便改！
GRADLE_URL="https://services.gradle.org/distributions/${GRADLE_ZIP}"

# ------------------------------------------------------------------ 输出
ok()   { echo "  ✅ $*"; }
warn() { echo "  ⚠️  $*"; }
info() { echo "     $*"; }
FAILED=0
fail() { FAILED=$((FAILED + 1)); echo "  ❌ $*"; }

step() {
  echo
  echo "=========================================="
  echo "$*"
  echo "=========================================="
}

# 装一个「解压即用」的 SDK 组件
#   $1=zip 文件名  $2=目标目录  $3=显示名
install_zip_component() {
  local zipname="$1" dest="$2" label="$3"

  if [ -e "$dest" ] && [ "$FORCE" != "1" ]; then
    ok "$label 已存在"
    return 0
  fi
  if [ "$CHECK_ONLY" = "1" ]; then
    warn "$label 未安装"
    return 1
  fi

  mkdir -p "$DL_CACHE"
  local zf="$DL_CACHE/$zipname"
  if [ ! -s "$zf" ]; then
    info "下载 $zipname …"
    local got=0
    for base in "$MIRROR_ANDROID" "$FALLBACK_GOOGLE"; do
      info "  试 $base"
      if curl -L --fail --retry 2 --retry-delay 2 --connect-timeout 20 \
              -C - -o "$zf" "$base/$zipname" 2>/dev/null && [ -s "$zf" ]; then
        got=1; break
      fi
    done
    [ "$got" != "1" ] && { fail "$label 下载失败"; return 1; }
    info "  已下载 $(du -h "$zf" 2>/dev/null | awk '{print $1}')"
  else
    info "使用已下载的 $zipname"
  fi

  info "解压 …"
  local ex="$DL_CACHE/ex_$$"
  rm -rf "$ex"; mkdir -p "$ex"
  if ! unzip -q -o "$zf" -d "$ex" 2>/dev/null; then
    fail "$label 解压失败（zip 可能损坏）"
    rm -rf "$ex"; return 1
  fi

  mkdir -p "$(dirname "$dest")"
  rm -rf "$dest"
  # zip 里的顶层目录名各家不一样（android-34 / cmdline-tools / …），自动认
  local top count
  top=$(ls -1 "$ex" 2>/dev/null | head -1)
  count=$(ls -1 "$ex" 2>/dev/null | wc -l)
  if [ "$count" = "1" ] && [ -d "$ex/$top" ]; then
    mv "$ex/$top" "$dest"
  else
    mkdir -p "$dest" && mv "$ex"/* "$dest"/ 2>/dev/null
  fi
  rm -rf "$ex"

  if [ -e "$dest" ]; then
    ok "$label 安装完成 → $dest"
    return 0
  fi
  fail "$label 安装后找不到 $dest"
  return 1
}

# ============================================================== 1) 系统依赖
stage_apt() {
  step "1/6  系统依赖（apt）"

  local codename=""
  codename=$(. /etc/os-release 2>/dev/null && echo "$VERSION_CODENAME")
  [ -z "$codename" ] && codename=$(lsb_release -cs 2>/dev/null)
  if [ -n "$codename" ]; then
    ok "发行版代号: $codename  （$(uname -m), $(nproc) 核）"
  else
    warn "认不出发行版代号，跳过 apt 源配置"
  fi

  local pkgs="git zip unzip autoconf automake libtool pkg-config zlib1g-dev \
libncurses-dev cmake libffi-dev libssl-dev ccache build-essential \
libsqlite3-dev aidl openjdk-17-jdk libltdl-dev patch python3-pip python3-venv"

  local missing=() p
  for p in $pkgs; do
    dpkg -l "$p" 2>/dev/null | grep -q '^ii' || missing+=("$p")
  done
  if [ ${#missing[@]} -eq 0 ]; then
    ok "系统依赖齐全（$(echo $pkgs | wc -w) 个）"
  else
    warn "缺 ${#missing[@]} 个: ${missing[*]}"
  fi

  # 还得有 java / buildozer 之外的东西：确认 java 版本
  if command -v java >/dev/null 2>&1; then
    local jv
    jv=$(java -version 2>&1 | head -1 | grep -oE '"[0-9]+' | tr -d '"')
    if [ "$jv" = "17" ]; then
      ok "JDK 17"
    else
      warn "JDK 版本是 $jv（buildozer 需要 17）"
    fi
  else
    warn "没有 java"
  fi

  [ "$CHECK_ONLY" = "1" ] && return

  # ---- 配 apt 源（清华）----
  if [ -n "$codename" ]; then
    local stamp; stamp=$(date +%Y%m%d-%H%M%S)
    if [ -f /etc/apt/sources.list ]; then
      if grep -q "$MIRROR_UBUNTU" /etc/apt/sources.list 2>/dev/null; then
        ok "apt 源已是清华镜像（sources.list）"
      else
        cp -f /etc/apt/sources.list "/root/apt-sources.$stamp.bak" 2>/dev/null \
          && info "已备份 → /root/apt-sources.$stamp.bak"
        cat > /etc/apt/sources.list <<EOF
# 川叶打包助手写入 · $stamp · 清华镜像
deb $MIRROR_UBUNTU/ $codename main restricted universe multiverse
deb $MIRROR_UBUNTU/ $codename-updates main restricted universe multiverse
deb $MIRROR_UBUNTU/ $codename-backports main restricted universe multiverse
deb $MIRROR_UBUNTU/ $codename-security main restricted universe multiverse
EOF
        ok "已写入清华 apt 源（$codename）"
      fi
    fi
    # Ubuntu 24.04+ 用的是 deb822 格式
    if [ -f /etc/apt/sources.list.d/ubuntu.sources ]; then
      if grep -q "$MIRROR_UBUNTU" /etc/apt/sources.list.d/ubuntu.sources 2>/dev/null; then
        ok "apt 源已是清华镜像（ubuntu.sources）"
      else
        cp -f /etc/apt/sources.list.d/ubuntu.sources \
              "/root/ubuntu.sources.$stamp.bak" 2>/dev/null
        cat > /etc/apt/sources.list.d/ubuntu.sources <<EOF
Types: deb
URIs: $MIRROR_UBUNTU
Suites: $codename $codename-updates $codename-backports $codename-security
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
EOF
        ok "已写入清华 apt 源（deb822）"
      fi
    fi
  fi

  info "apt-get update …"
  apt-get update -qq >/dev/null 2>&1
  info "安装软件包（几分钟，请耐心）…"
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq $pkgs 2>&1 | tail -4

  local still=()
  for p in $pkgs; do
    dpkg -l "$p" 2>/dev/null | grep -q '^ii' || still+=("$p")
  done
  if [ ${#still[@]} -eq 0 ]; then
    ok "系统依赖全部就绪"
  else
    fail "还有 ${#still[@]} 个装不上: ${still[*]}"
  fi
}

# ============================================================== 2) Python 工具
stage_pip() {
  step "2/6  Python 打包工具（pip）"

  local conf=/root/.config/pip/pip.conf
  if grep -q "$MIRROR_PYPI" "$conf" 2>/dev/null \
     && grep -q "break-system-packages" "$conf" 2>/dev/null; then
    ok "pip 已配置清华镜像 + 免锁"
  else
    warn "pip 未配置（缺镜像或免锁）"
    if [ "$CHECK_ONLY" != "1" ]; then
      mkdir -p /root/.config/pip
      [ -f "$conf" ] && cp -f "$conf" "$conf.$(date +%Y%m%d-%H%M%S).bak"
      cat > "$conf" <<EOF
[global]
break-system-packages = true
timeout = 120
index-url = $MIRROR_PYPI
trusted-host = pypi.tuna.tsinghua.edu.cn
EOF
      ok "已写入 pip 配置"
    fi
  fi

  local need=() p
  for p in buildozer cython; do
    pip3 show "$p" >/dev/null 2>&1 || need+=("$p")
  done
  if [ ${#need[@]} -eq 0 ]; then
    ok "buildozer $(pip3 show buildozer 2>/dev/null | awk '/^Version/{print $2}')"
    ok "cython    $(pip3 show cython 2>/dev/null | awk '/^Version/{print $2}')"
  else
    warn "缺 pip 包: ${need[*]}"
    if [ "$CHECK_ONLY" != "1" ]; then
      info "pip install（走清华镜像）…"
      pip3 install -q buildozer cython 2>&1 | tail -4
      local still=()
      for p in buildozer cython; do
        pip3 show "$p" >/dev/null 2>&1 || still+=("$p")
      done
      if [ ${#still[@]} -eq 0 ]; then
        ok "pip 包安装完成"
      else
        fail "还有装不上的: ${still[*]}"
      fi
    fi
  fi
}

# ============================================================== 3) Android SDK
stage_sdk() {
  step "3/6  Android SDK 组件（走腾讯镜像，不用 VPN）"

  mkdir -p "$SDK_DIR" 2>/dev/null

  install_zip_component "$SDK_CLT_ZIP" \
      "$SDK_DIR/cmdline-tools/latest" "SDK 命令行工具"
  install_zip_component "$SDK_PLATFORM_ZIP" \
      "$SDK_DIR/platforms/$SDK_PLATFORM_NAME" "Android Platform $SDK_PLATFORM_NAME"
  install_zip_component "$SDK_BT_ZIP" \
      "$SDK_DIR/build-tools/$SDK_BT_NAME" "Build-Tools $SDK_BT_NAME"
  install_zip_component "$SDK_PT_ZIP" \
      "$SDK_DIR/platform-tools" "Platform-Tools"

  # ---- 接受 SDK 许可（buildozer 会检查）----
  local lic="$SDK_DIR/licenses/android-sdk-license"
  if [ -f "$lic" ]; then
    ok "SDK 许可已接受"
  elif [ "$CHECK_ONLY" = "1" ]; then
    warn "SDK 许可未接受"
  else
    mkdir -p "$SDK_DIR/licenses"
    printf '\n24333f8a63b6825ea9c5514f83c2829b004d1fee\n8933bad161af4178b1185d1a37fbf41ea5269c55\nd56f5187479451eabf01fb78af6dfcb131a6481e\n' \
        > "$lic"
    printf '\n84831b9409646a918e30573bab4c9c91346d8abd\n' \
        > "$SDK_DIR/licenses/android-sdk-preview-license"
    ok "已接受 SDK 许可"
  fi

  # ---- 顺手清理老版本的 sdk-tools（会和 commandlinetools 打架）----
  if [ -d "$SDK_DIR/tools" ] && [ ! -d "$SDK_DIR/tools.old-sdktools" ]; then
    if [ "$CHECK_ONLY" != "1" ]; then
      mv "$SDK_DIR/tools" "$SDK_DIR/tools.old-sdktools" 2>/dev/null \
        && ok "旧的 sdk-tools 已改名（避免和 commandlinetools 冲突）"
    fi
  fi
}

# ============================================================== 4) NDK
stage_ndk() {
  step "4/6  Android NDK $NDK_VER"

  local dest="$SDK_ROOT/$NDK_NAME"
  local clang="$dest/toolchains/llvm/prebuilt/linux-x86_64/bin/clang"

  if [ -d "$dest" ] && [ "$FORCE" != "1" ]; then
    ok "NDK 已存在（$(du -sh "$dest" 2>/dev/null | awk '{print $1}')）"
    # ---- 顺带校验 clang（2026-09-18 踩过：符号链接被解成 8 字节空壳）----
    if "$clang" --version >/dev/null 2>&1; then
      ok "NDK 的 clang 可用（$("$clang" --version 2>&1 | head -1 | cut -c1-44)）"
    else
      fail "NDK 的 clang 不可用 —— 符号链接八成被解坏了"
      info "  症状：构建时报 Couldn't find executable for CC"
      if [ "$CHECK_ONLY" = "1" ]; then
        info "  修复：重跑本脚本（不带 --check），会自动重新解压 NDK"
      elif [ -s "$DL_CACHE/$NDK_ZIP" ]; then
        info "  正在重新解压 NDK 修复（本地已有 zip）…"
        ( cd "$SDK_ROOT" && rm -rf "$NDK_NAME" && unzip -q -o "$DL_CACHE/$NDK_ZIP" )
        if "$clang" --version >/dev/null 2>&1; then
          ok "  重建后 clang 可用了"
        else
          fail "  重建后仍不可用 —— 建议删掉 NDK 目录后重跑（会重新下载）"
        fi
      else
        info "  没找到缓存的 NDK zip，删掉 $dest 后重跑本脚本即可"
      fi
    fi
    return
  fi
  if [ "$CHECK_ONLY" = "1" ]; then
    warn "NDK 未安装（约 500MB）"
    return
  fi

  mkdir -p "$SDK_ROOT" "$DL_CACHE"
  local zf="$DL_CACHE/$NDK_ZIP"
  if [ ! -s "$zf" ]; then
    info "下载 NDK r25b（约 500MB，视网速 5-20 分钟）…"
    local got=0
    for base in "$MIRROR_ANDROID" "$FALLBACK_GOOGLE"; do
      info "  试 $base"
      if curl -L --fail --retry 3 --retry-delay 3 --connect-timeout 20 \
              -C - -o "$zf" "$base/$NDK_ZIP" 2>/dev/null && [ -s "$zf" ]; then
        got=1; break
      fi
    done
    [ "$got" != "1" ] && { fail "NDK 下载失败"; return; }
  else
    info "使用已下载的 $NDK_ZIP（$(du -h "$zf" | awk '{print $1}')）"
  fi

  local sz; sz=$(stat -c%s "$zf" 2>/dev/null || echo 0)
  if [ "$sz" -lt 100000000 ]; then
    fail "NDK 包不完整（只有 $((sz / 1024 / 1024)) MB），删掉重试"
    rm -f "$zf"
    return
  fi

  info "解压 …"
  cd "$SDK_ROOT" || return
  unzip -q -o "$zf" 2>/dev/null
  if [ -d "$SDK_ROOT/$NDK_NAME" ]; then
    ok "NDK 就位 → $dest（$(du -sh "$dest" 2>/dev/null | awk '{print $1}')）"
  else
    fail "解压后找不到 $NDK_NAME"
  fi
}

# ============================================================== 5) Gradle
stage_gradle() {
  step "5/6  Gradle $GRADLE_VER"

  # 目录名 = Java: new BigInteger(1, md5(url)).toString(32)
  # 2026-09-18 反编译 gradle-wrapper.jar 的 PathAssembler 得到 —— 是 base32 不是 base36！
  local hash
  hash=$(python3 -c "
import hashlib
D = '0123456789abcdefghijklmnopqrstuv'
n = int.from_bytes(hashlib.md5('$GRADLE_URL'.encode()).digest(), 'big')
s = ''
while n:
    n, r = divmod(n, 32)
    s = D[r] + s
print(s)" 2>/dev/null)

  if [ -z "$hash" ]; then
    fail "算不出 Gradle 目录名（python3 不可用？）"
    return
  fi
  ok "目录名 MD5→base32 = $hash"

  local base="$HOME/.gradle/wrapper/dists/gradle-${GRADLE_VER}-all"
  local dist="$base/$hash"
  if [ -f "$dist/$GRADLE_ZIP" ] && [ -f "$dist/${GRADLE_ZIP}.ok" ] && [ "$FORCE" != "1" ]; then
    ok "Gradle 已就位（$(du -sh "$base" 2>/dev/null | awk '{print $1}')）"
    return
  fi
  if [ "$CHECK_ONLY" = "1" ]; then
    warn "Gradle 未就位（约 215MB）"
    return
  fi

  mkdir -p "$dist" "$DL_CACHE"
  local zf="$DL_CACHE/$GRADLE_ZIP"
  if [ ! -s "$zf" ]; then
    info "下载 Gradle（约 215MB）…"
    local got=0
    for base_url in "${MIRROR_GRADLE[@]}"; do
      info "  试 $base_url"
      if curl -L --fail --retry 3 --retry-delay 3 --connect-timeout 20 \
              -C - -o "$zf" "$base_url/$GRADLE_ZIP" 2>/dev/null && [ -s "$zf" ]; then
        got=1; break
      fi
    done
    [ "$got" != "1" ] && { fail "Gradle 下载失败"; return; }
  else
    info "使用已下载的 $GRADLE_ZIP（$(du -h "$zf" | awk '{print $1}')）"
  fi

  info "校验 zip 完整性 …"
  if ! unzip -t "$zf" >/dev/null 2>&1; then
    fail "Gradle zip 损坏，删掉重跑本脚本"
    rm -f "$zf"
    return
  fi

  cp -f "$zf" "$dist/$GRADLE_ZIP"
  # 这个 .ok 标记文件是关键 —— 有它 Gradle 就认为已经下载好了
  : > "$dist/${GRADLE_ZIP}.ok"
  ok "Gradle 已就位 → $dist"
}

# ============================================================== 6) 打补丁
stage_patches() {
  step "6/6  打补丁（这些是踩过的坑，不补就打包失败）"

  # ---- 6.1 gradle 内存（默认 512m 会让 aapt2 daemon 崩）----
  mkdir -p "$HOME/.gradle" 2>/dev/null
  local gp="$HOME/.gradle/gradle.properties"
  if grep -q "Xmx4096m" "$gp" 2>/dev/null; then
    ok "gradle 内存配置（4G）"
  elif [ "$CHECK_ONLY" = "1" ]; then
    warn "gradle 内存未配置"
  else
    [ -f "$gp" ] && cp -f "$gp" "$gp.$(date +%Y%m%d-%H%M%S).bak"
    cat >> "$gp" <<'EOF'

# 川叶打包助手：aapt2 daemon 内存不够会启动失败（默认 512m 太小）
org.gradle.jvmargs=-Xmx4096m -XX:MaxMetaspaceSize=1024m -Dfile.encoding=UTF-8
org.gradle.daemon=true
org.gradle.workers.max=4
android.useAndroidX=true
android.enableJetifier=true
EOF
    ok "已配置 gradle 内存 4G"
  fi

  # ---- 6.2 Maven 阿里镜像（拉依赖快很多）----
  local init="$HOME/.gradle/init.gradle"
  if grep -q "aliyun" "$init" 2>/dev/null; then
    ok "Maven 阿里镜像"
  elif [ "$CHECK_ONLY" = "1" ]; then
    warn "Maven 阿里镜像未配置（拉 gradle 依赖会很慢）"
  else
    cat > "$init" <<'EOF'
// 川叶打包助手：Maven 仓库指向阿里镜像（国内快很多），保留官方源兜底
allprojects {
    buildscript {
        repositories {
            maven { url 'https://maven.aliyun.com/repository/google' }
            maven { url 'https://maven.aliyun.com/repository/public' }
            google()
            mavenCentral()
        }
    }
    repositories {
        maven { url 'https://maven.aliyun.com/repository/google' }
        maven { url 'https://maven.aliyun.com/repository/public' }
        google()
        mavenCentral()
    }
}
EOF
    ok "已配置 Maven 阿里镜像"
  fi

  # ---- 6.3 buildozer 补丁：build-tools 兜底 ----
  local ao=""
  ao=$(python3 -c "import buildozer.targets.android as m; print(m.__file__)" 2>/dev/null)
  if [ -z "$ao" ] || [ ! -f "$ao" ]; then
    warn "找不到 buildozer/targets/android.py（buildozer 没装好？）"
  elif grep -q "installed_v_build_tools or" "$ao" 2>/dev/null; then
    ok "buildozer 已打补丁（build-tools 兜底）"
  elif [ "$CHECK_ONLY" = "1" ]; then
    warn "buildozer 补丁未打"
  else
    cp -f "$ao" "$ao.$(date +%Y%m%d-%H%M%S).bak"
    python3 - "$ao" <<'PYEOF'
import sys
p = sys.argv[1]
src = open(p, encoding="utf-8").read()
OLD = "        latest_v_build_tools = sorted(available_v_build_tools)[-1]"
NEW = """        if available_v_build_tools:
            latest_v_build_tools = sorted(available_v_build_tools)[-1]
        else:
            # 川叶打包助手补丁：sdkmanager 拿不到远端清单时，
            # 原代码 sorted([])[-1] 会抛 IndexError → 改用本地已装版本
            latest_v_build_tools = installed_v_build_tools or '34.0.0'"""
if "installed_v_build_tools or" in src:
    print("     已经打过了")
elif OLD in src:
    open(p, "w", encoding="utf-8").write(src.replace(OLD, NEW, 1))
    print("     ✅ 补丁已写入")
else:
    print("     ⚠️ 没找到目标行（buildozer 版本不同），跳过")
PYEOF
    grep -q "installed_v_build_tools or" "$ao" 2>/dev/null \
      && ok "buildozer 补丁已生效" || warn "buildozer 补丁没打上"
  fi

  # ---- 6.4 p4a 补丁：pip 模块混用（需要 p4a 已被下载）----
  # ⚠️ 注意：p4a 不在全局目录，而在「每个工程自己的 .buildozer/」里，
  #    所以要把找得到的**每一份**都打上补丁
  local pbs
  pbs=$(find /root -maxdepth 8 -path '*pythonforandroid/build.py' 2>/dev/null)
  if [ -z "$pbs" ]; then
    warn "python-for-android 还没下载"
    info "  它是第一次打包时由 buildozer 自动下载的"
    info "  下完之后再跑一次本脚本，就能自动打上 p4a 补丁"
  else
    local total n_ok n_todo pb
    total=$(echo "$pbs" | wc -l)
    n_ok=0; n_todo=0
    for pb in $pbs; do
      if grep -q "PYTHONPATH= pip install" "$pb" 2>/dev/null; then
        n_ok=$((n_ok + 1))
        continue
      fi
      if [ "$CHECK_ONLY" = "1" ]; then
        n_todo=$((n_todo + 1))
        continue
      fi
      cp -f "$pb" "$pb.$(date +%Y%m%d-%H%M%S).bak"
      python3 - "$pb" <<'PYEOF'
import re, sys
p = sys.argv[1]
src = open(p, encoding="utf-8").read()
if "PYTHONPATH= pip install" in src:
    print("        已经打过了")
else:
    new, n = re.subn(
        r"(source venv/bin/activate && )pip install -U pip",
        r"\1PYTHONPATH= pip install -U pip  # 川叶打包助手补丁：清空 PYTHONPATH",
        src, count=1)
    if n:
        open(p, "w", encoding="utf-8").write(new)
        print("        ✅ 补丁已写入")
    else:
        print("        ⚠️ 没找到目标行（p4a 版本不同），跳过")
PYEOF
      if grep -q "PYTHONPATH= pip install" "$pb" 2>/dev/null; then
        n_ok=$((n_ok + 1))
      else
        n_todo=$((n_todo + 1))
      fi
    done
    if [ "$n_todo" = "0" ]; then
      ok "p4a 补丁已生效（$n_ok 份）"
    elif [ "$CHECK_ONLY" = "1" ]; then
      warn "p4a 补丁未打（$n_todo/$total 份）"
    else
      fail "p4a 补丁还有 $n_todo/$total 份没打上"
    fi
  fi

  # ---- 6.5 p4a 的 gradle 内存模板（同样每个工程一份）----
  local gtps
  gtps=$(find /root -maxdepth 9 -name 'gradle.properties' \
         -path '*pythonforandroid/bootstraps*' 2>/dev/null)
  if [ -z "$gtps" ]; then
    info "（p4a 还没下载，gradle 模板补丁等下次）"
  else
    local bad=0 g n_fixed=0
    for g in $gtps; do
      # 只看「未注释」的那行 —— 注释里提到 512m 是历史说明，不算数
      if grep -qE '^[[:space:]]*org\.gradle\.jvmargs=.*Xmx512m' "$g" 2>/dev/null; then
        bad=$((bad + 1))
        if [ "$CHECK_ONLY" != "1" ]; then
          cp -f "$g" "$g.$(date +%Y%m%d-%H%M%S).bak"
          sed -i 's/^\([[:space:]]*\)org\.gradle\.jvmargs=.*/\1org.gradle.jvmargs=-Xmx4096m -XX:MaxMetaspaceSize=1024m -Dfile.encoding=UTF-8/' "$g"
          n_fixed=$((n_fixed + 1))
        fi
      fi
    done
    if [ "$bad" = "0" ]; then
      ok "p4a gradle 模板内存（$(echo "$gtps" | wc -l) 份都正常）"
    elif [ "$CHECK_ONLY" = "1" ]; then
      warn "p4a gradle 模板还是 512m（$bad 份）"
    else
      ok "p4a gradle 模板内存已改 4G（$n_fixed 份）"
    fi
  fi
}

# ============================================================== 主流程
echo "=========================================="
echo "  🐋 川叶打包助手 · 一键搭建 Android 环境"
echo "=========================================="
if [ "$CHECK_ONLY" = "1" ]; then
  echo "  模式：只体检（绝不改动任何东西）"
elif [ "$FORCE" = "1" ]; then
  echo "  模式：强制重装"
else
  echo "  模式：缺啥装啥（重复跑也安全）"
fi
echo "  时间：$(date '+%Y-%m-%d %H:%M:%S')"
echo "  镜像：清华(apt/pip) + 腾讯(Android SDK/NDK/Gradle)"

stage_apt
stage_pip
stage_sdk
stage_ndk
stage_gradle
stage_patches

step "汇总"
echo "  磁盘占用：$(df -h / | tail -1 | awk '{print $4}') 可用"
if [ -d "$SDK_ROOT" ]; then
  echo "  Android 目录：$(du -sh "$SDK_ROOT" 2>/dev/null | awk '{print $1}')"
fi
if [ "$FAILED" = "0" ]; then
  if [ "$CHECK_ONLY" = "1" ]; then
    echo "  ✅ 体检完成（上面带 ⚠️ 的就是缺的）"
  else
    echo "  ✅ 环境就绪，可以开始打包了！"
  fi
else
  echo "  ⚠️  有 $FAILED 项失败，请看上面标 ❌ 的地方"
  echo "      网络问题可以重跑本脚本，已下好的不会重下"
fi
echo
