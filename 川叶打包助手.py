#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rileaf 打包 (Rileaf Packer)
====================================================================
把「Python(Kivy) 工程 → Android APK」的全流程做成一个窗口：

  · 环境检测    —— 一眼看出缺什么
  · 一键修复    —— 自动补齐依赖（apt / pip / NDK 镜像）
  · 一键打包    —— 后台跑 buildozer，实时显示日志
  · 结果处理    —— 自动把 APK 复制回工作区

在 Windows 上运行（通过 WSL 调用 Linux 打包环境）。
保留这个文件就能复现整套流程，不用再手工敲命令。

用法：
    python 川叶打包助手.py   # 入口文件名暂未改，见 README
====================================================================
"""

import ctypes
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime

import tkinter as tk
import tkinter.simpledialog as simpledialog
from tkinter import ttk, messagebox, filedialog

# 本地核心模块（core/ 目录）
from core.ai_client import AIClient, AIError, COMMON_BASES
from core import migrate_check
from core import history as 打包记录

try:                        # wintypes 只有 Windows 上才有
    from ctypes import wintypes
except ImportError:         # pragma: no cover
    wintypes = None

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------
WSL_DISTRO = "Ubuntu"
WSL_BUILD_DIR = "/root/chuanye_build"
WSL_LOG = "/root/chuanye_build/build.log"

# ---------------------------------------------------------------------------
# 路径解析
#   注意：打包成 exe 后 __file__ 指向 PyInstaller 的临时解压目录，
#        必须用 sys.executable 才能拿到 exe 真正所在的位置。
# ---------------------------------------------------------------------------
def _detect_base_dir() -> str:
    """返回本程序（.py 或 .exe）真正所在的目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _find_script_dir(base: str) -> str:
    """定位 _wsl_*.sh 所在目录。

    三种情况都支持：
      1. 脚本被打进 exe 了 → 在 sys._MEIPASS/_scripts 里
      2. exe 放在 dist/，脚本在上一级
      3. 脚本和 exe（或 .py）同级
    """
    # ① 优先：打包时用 --add-data 塞进 exe 的那份
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        for 子目录 in ("_scripts", "."):
            候选 = os.path.join(meipass, 子目录)
            if os.path.exists(os.path.join(候选, "_wsl_check.sh")):
                return 候选

    # ② 从当前目录往上找 3 层
    d = base
    for _ in range(3):
        if os.path.exists(os.path.join(d, "_wsl_check.sh")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return base


def _find_video_project() -> str:
    """定位「川叶视频模块」工程目录。"""
    env = os.environ.get("CHUANYE_VIDEO_PROJECT")
    if env and os.path.isdir(env):
        return env
    d = HERE
    for _ in range(4):
        cand = os.path.join(d, "川叶视频模块")
        if os.path.isdir(cand):
            return cand
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    # 兜底：找不到就退回用户主目录（界面上会提示你点「📂 选择工程」）
    return os.path.expanduser("~")


BASE_DIR = _detect_base_dir()               # exe / 脚本自身所在目录
HERE = _find_script_dir(BASE_DIR)           # _wsl_*.sh 所在目录
HOST_BUILD_DIR = _find_video_project()      # 视频 App 工程目录
APK_OUT = os.path.join(HOST_BUILD_DIR, "APK输出")

# WSL 内可访问的脚本路径（/mnt/d/... 即 Windows 的 D:\...）
def wsl_path(win_path: str) -> str:
    """D:\\代码\\x  ->  /mnt/d/代码/x"""
    p = os.path.abspath(win_path)
    drive = p[0].lower()
    rest = p[2:].replace("\\", "/")
    return f"/mnt/{drive}{rest}"

SCRIPT_FILES = {
    "check":    "_wsl_check.sh",
    "setup":    "_wsl_setup.sh",
    "fix_apt":  "_wsl_fix_apt.sh",
    "get_ndk":  "_wsl_get_ndk.sh",
    "build":    "_wsl_build.sh",
    # 一键搭齐全部环境（apt/pip/SDK/NDK/Gradle/补丁），全走国内镜像
    "env":      "_wsl_env_all.sh",
}
SCRIPTS = {k: wsl_path(os.path.join(HERE, v)) for k, v in SCRIPT_FILES.items()}

BG = "#1e1e2e"
FG = "#cdd6f4"
ACCENT = "#89b4fa"
OK_C = "#a6e3a1"
BAD_C = "#f38ba8"
WARN_C = "#f9e2af"


# ---------------------------------------------------------------------------
# 通用工程支持：spec 模板 + 依赖推断 + 散装文件变工程
# ---------------------------------------------------------------------------
SPEC_TEMPLATE = """[app]
title = {title}
package.name = {pkg}
package.domain = com.chuanye
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,ttf,otf,json,txt,csv,wav,ogg,mp3
main.py = main.py
version = 0.1
version.code = 1
requirements = {reqs}
android.permissions = INTERNET,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE
android.arch = arm64-v8a
android.minapi = 21
android.api = 34
android.ndk = 25b
android.accept_sdk_license = True
android.skip_update = True
orientation = portrait
fullscreen = 0
log_level = 2

[buildozer]
pypi_url = https://pypi.tuna.tsinghua.edu.cn/simple/
log_level = 2
warn_on_root = 0
"""

# 第三方 import 名 → python-for-android 里的包名
# （python3 / kivy 是默认带的，不用写）
IMPORT_TO_P4A = {
    "requests": "requests",
    "bs4": "bs4",
    "urllib3": "urllib3",
    "certifi": "certifi",
    "charset_normalizer": "charset-normalizer",
    "idna": "idna",
    "yt_dlp": "yt-dlp",
    "youtube_dl": "youtube_dl",
    "PIL": "pillow",
    "numpy": "numpy",
    "cv2": "opencv",
    "flask": "flask",
    "websocket": "websocket-client",
    "OpenSSL": "pyopenssl",
    "cryptography": "cryptography",
    "lxml": "lxml",
    "pyjnius": "pyjnius",
    "android": "android",
    "plyer": "plyer",
    "qrcode": "qrcode",
    "pandas": "pandas",
    "matplotlib": "matplotlib",
    "pydub": "pydub",
    "mutagen": "mutagen",
}

# 标准库里常见的 —— 扫到就跳过，不用写进 requirements
STDLIB_HINT = {
    "os", "sys", "re", "json", "time", "math", "random", "threading",
    "subprocess", "shutil", "pathlib", "datetime", "urllib", "http",
    "socket", "hashlib", "base64", "io", "glob", "queue", "traceback",
    "typing", "collections", "functools", "itertools", "string", "csv",
    "sqlite3", "zipfile", "tarfile", "tempfile", "webbrowser", "tkinter",
    "ctypes", "platform", "uuid", "copy", "pickle", "logging", "abc",
    "dataclasses", "enum", "struct", "binascii", "html", "xml", "email",
    "ssl", "gzip", "zlib", "argparse", "textwrap", "unicodedata", "ast",
    "asyncio", "concurrent", "contextlib", "decimal", "fractions",
    "getpass", "inspect", "ipaddress", "mimetypes", "operator", "pprint",
    "secrets", "signal", "statistics", "termios", "types", "warnings",
}

# 本来就在 requirements 里的，import 到也不用重复写
ALWAYS_INCLUDED = {"kivy", "python3", "kivy_garden"}


def safe_pkg_name(title):
    """把工程名转成合法的 Android package.name（只能小写字母数字下划线）。"""
    s = re.sub(r"[^a-z0-9_]", "_", (title or "").lower())
    s = re.sub(r"_+", "_", s).strip("_")
    if not s or not re.search(r"[a-z]", s):
        s = "app" + datetime.now().strftime("%m%d%H%M")
    if s[0].isdigit():
        s = "app_" + s
    return s[:30]


def scan_requirements(project_dir):
    """扫工程里的 .py，猜 buildozer 的 requirements。

    只认 IMPORT_TO_P4A 里登记过的包，标准库和未知的统统跳过 ——
    宁可少写让打包先跑起来，也不要写错名字让 buildozer 直接报错。

    返回 (requirements 字符串, 没识别的 import 列表, 识别到的包列表)
    """
    found, unknown = set(), set()
    for root, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs
                   if d not in ("__pycache__", ".git", "备份", "build",
                                "dist", "APK输出", ".buildozer")]
        for fn in files:
            if not fn.endswith(".py"):
                continue
            try:
                with open(os.path.join(root, fn), encoding="utf-8",
                          errors="ignore") as f:
                    src = f.read()
            except Exception:
                continue
            pattern = (r"^\s*(?:from\s+([A-Za-z_][\w.]*)\s+import"
                       r"|import\s+([A-Za-z_][\w.]*))")
            for m in re.finditer(pattern, src, re.M):
                name = (m.group(1) or m.group(2)).split(".")[0]
                if name in STDLIB_HINT or name in ALWAYS_INCLUDED:
                    continue
                if name in IMPORT_TO_P4A:
                    found.add(IMPORT_TO_P4A[name])
                else:
                    unknown.add(name)
    reqs = ",".join(["python3", "kivy"] + sorted(found))
    return reqs, sorted(unknown), sorted(found)


def write_spec(proj, title, log=print):
    """在工程目录里生成 buildozer.spec。"""
    reqs, unknown, used = scan_requirements(proj)
    pkg = safe_pkg_name(title)
    path = os.path.join(proj, "buildozer.spec")
    with open(path, "w", encoding="utf-8") as f:
        f.write(SPEC_TEMPLATE.format(title=title, pkg=pkg, reqs=reqs))
    log(f"  已生成 buildozer.spec（package.name = {pkg}）", "ok")
    log(f"  依赖推断：{reqs}")
    if used:
        log(f"    识别到：{', '.join(used)}")
    if unknown:
        log(f"    ⚠️ 没认出来的 import：{', '.join(unknown[:8])}", "warn")
        log("       如果打包时报缺模块，把它们手工加进 spec 的 requirements 即可",
            "warn")
    return path


def ensure_entry(proj, log=print, ask_entry=None):
    """确保工程里有入口文件（Kivy 认 main.py）。"""
    if os.path.exists(os.path.join(proj, "main.py")):
        return True
    pys = sorted(f for f in os.listdir(proj)
                 if f.endswith(".py") and os.path.isfile(os.path.join(proj, f)))
    if not pys:
        log("  ⚠️ 工程里一个 .py 都没有 —— Kivy 应用需要入口文件", "err")
        return False
    pick = pys[0]
    if len(pys) > 1 and ask_entry:
        pick = ask_entry(pys) or pys[0]
    if pick not in pys:
        pick = pys[0]
    shutil.copy2(os.path.join(proj, pick), os.path.join(proj, "main.py"))
    log(f"  没有 main.py，已把 {pick} 复制一份作为入口", "warn")
    return True


def make_project_from_files(paths, log=print, ask_name=None, ask_entry=None):
    """把拖进来的东西变成一个能打包的工程。

    · 只拖了一个文件夹   → 直接当工程用；缺 spec 就就地补一个
    · 拖了散装文件       → 在它们旁边建「<名字>_APK工程」，拷进去，补 spec

    返回新工程目录；失败返回 None。
    """
    paths = [os.path.abspath(p) for p in paths if os.path.exists(p)]
    if not paths:
        log("  拖进来的东西都不存在？", "err")
        return None
    files = [p for p in paths if os.path.isfile(p)]
    dirs = [p for p in paths if os.path.isdir(p)]

    # ── 情况 1：只拖了一个文件夹 ─────────────────────────────
    if len(paths) == 1 and dirs:
        d = dirs[0]
        log(f"  这是一个文件夹，直接当工程用")
        if os.path.exists(os.path.join(d, "buildozer.spec")):
            log("  里面已有 buildozer.spec，保留不动")
        else:
            write_spec(d, os.path.basename(d), log)
        return d if ensure_entry(d, log, ask_entry) else None

    # ── 情况 2：散装文件 → 建工程夹 ──────────────────────────
    first = files[0] if files else dirs[0]
    host = os.path.dirname(first)
    stem = os.path.splitext(os.path.basename(first))[0]
    name = (ask_name(stem) if ask_name else stem) or stem

    proj = os.path.join(host, f"{name}_APK工程")
    if os.path.exists(proj):
        log(f"  ⚠️ 目录已经存在了：{proj}", "warn")
        log("     换个名字，或者先把旧目录挪走再试", "warn")
        return None

    os.makedirs(proj)
    log(f"  新建工程目录：{proj}")

    for p in paths:
        dst = os.path.join(proj, os.path.basename(p))
        try:
            if os.path.isdir(p):
                shutil.copytree(p, dst)
            else:
                shutil.copy2(p, dst)
            log(f"    + {os.path.basename(p)}")
        except Exception as e:      # noqa: BLE001
            log(f"    ✗ {os.path.basename(p)} 复制失败：{e}", "err")

    if not os.path.exists(os.path.join(proj, "buildozer.spec")):
        write_spec(proj, name, log)
    return proj if ensure_entry(proj, log, ask_entry) else None


# ---------------------------------------------------------------------------
# 拖拽支持：Win32 的 WM_DROPFILES，纯 ctypes，零依赖
#   tkinter 自己不带拖放；常见的 tkinterdnd2 要额外装包 + 打包 tcl 库，
#   这里直接子类化窗口过程，打包成 exe 也不用特殊处理。
# ---------------------------------------------------------------------------
WM_DROPFILES = 0x0233
GWLP_WNDPROC = -4


class DropTarget:
    """让窗口能接收「把文件拖进来」。"""

    def __init__(self, widget, callback):
        self.callback = callback
        self.ok = False
        self.hwnd = 0
        self._old = None
        self._new = None        # ⚠️ 必须留引用，被 GC 掉会直接崩
        if sys.platform != "win32" or wintypes is None:
            return
        try:
            widget.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(widget.winfo_id())
            if not hwnd:
                hwnd = widget.winfo_id()
            self.hwnd = hwnd

            LRESULT = ctypes.c_ssize_t
            proc_type = ctypes.WINFUNCTYPE(
                LRESULT, wintypes.HWND, ctypes.c_uint,
                wintypes.WPARAM, wintypes.LPARAM)
            self._new = proc_type(self._wndproc)

            user32 = ctypes.windll.user32
            if hasattr(user32, "SetWindowLongPtrW"):
                set_long = user32.SetWindowLongPtrW
            else:                                   # 32 位系统
                set_long = user32.SetWindowLongW
            set_long.restype = LRESULT
            set_long.argtypes = [wintypes.HWND, ctypes.c_int, proc_type]
            user32.CallWindowProcW.restype = LRESULT
            user32.CallWindowProcW.argtypes = [
                LRESULT, wintypes.HWND, ctypes.c_uint,
                wintypes.WPARAM, wintypes.LPARAM]

            self._old = set_long(hwnd, GWLP_WNDPROC, self._new)
            ctypes.windll.shell32.DragAcceptFiles(hwnd, True)
            self.ok = True
        except Exception:                           # noqa: BLE001
            self.ok = False

    def _wndproc(self, hwnd, msg, wparam, lparam):
        if msg == WM_DROPFILES:
            try:
                paths = self._query(wparam)
                if paths:
                    self.callback(paths)
            except Exception:                       # noqa: BLE001
                pass
            finally:
                try:
                    ctypes.windll.shell32.DragFinish(wparam)
                except Exception:                   # noqa: BLE001
                    pass
            return 0
        return ctypes.windll.user32.CallWindowProcW(
            self._old, hwnd, msg, wparam, lparam)

    @staticmethod
    def _query(hdrop):
        shell32 = ctypes.windll.shell32
        n = shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
        out = []
        for i in range(n):
            buf = ctypes.create_unicode_buffer(2048)
            if shell32.DragQueryFileW(hdrop, i, buf, 2048):
                out.append(buf.value)
        return out

    def close(self):
        if self.ok and self._old and self.hwnd:
            try:
                user32 = ctypes.windll.user32
                if hasattr(user32, "SetWindowLongPtrW"):
                    user32.SetWindowLongPtrW(self.hwnd, GWLP_WNDPROC, self._old)
                else:
                    user32.SetWindowLongW(self.hwnd, GWLP_WNDPROC, self._old)
                ctypes.windll.shell32.DragAcceptFiles(self.hwnd, False)
            except Exception:                       # noqa: BLE001
                pass
            self.ok = False


# ---------------------------------------------------------------------------
# WSL 调用封装
# ---------------------------------------------------------------------------
def wsl_run(args, timeout=120, capture=True):
    """在 WSL 里执行命令。args 是列表（避免引号地狱）。"""
    cmd = ["wsl", "-d", WSL_DISTRO] + args
    env = dict(os.environ)
    env["WSL_UTF8"] = "1"
    try:
        p = subprocess.run(
            cmd, capture_output=capture, text=True, timeout=timeout,
            encoding="utf-8", errors="replace", env=env,
        )
        out = (p.stdout or "") + (p.stderr or "")
        return p.returncode, out
    except subprocess.TimeoutExpired:
        return -1, f"⏱ 超时（{timeout}s）"
    except FileNotFoundError:
        return -2, "❌ 找不到 wsl.exe —— 请确认已安装 WSL"
    except Exception as e:
        return -3, f"❌ {type(e).__name__}: {e}"


def wsl_bash(script_wsl_path, *args, timeout=1800):
    """执行 WSL 内的 bash 脚本（可带参数，脚本里用 $1 $2 取）。"""
    return wsl_run(["-e", "bash", script_wsl_path, *args], timeout=timeout)


# ---------------------------------------------------------------------------
# 主窗口
# ---------------------------------------------------------------------------
class PackerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Rileaf 打包 · Rileaf Packer")
        self.geometry("980x780")
        self.minsize(860, 640)
        self.configure(bg=BG)

        self.log_queue = queue.Queue()
        self.checks = {}          # 检查项 -> 状态标签
        self.busy = False

        # AI 助手：用户自己填的 API（BYOK），存在 ~/.chuanye-packer/ai.json
        self.ai = AIClient.load()
        self.ai_busy = False

        # 最近一次打包产物所在目录 ——「打开输出目录」优先用它
        self._last_out_dir = None

        # 当前工程 —— 可以随时切换（默认还是川叶视频模块）
        self.project_dir = HOST_BUILD_DIR
        self.apk_out = os.path.join(self.project_dir, "APK输出")

        self._build_ui()
        self._pump_log()

        # 拖拽（Windows 专用；失败了也不影响别的功能）
        self.drop = DropTarget(self, self.on_drop)

        self.log("川叶打包助手已启动 🐋")
        self.log(f"当前工程: {self.project_dir}")
        self.log(f"WSL 发行版: {WSL_DISTRO}")
        if self.drop.ok:
            self.log("✅ 已开启拖拽：把文件 / 文件夹直接拖进窗口就行", "ok")
        else:
            self.log("（拖拽不可用，用「📂 选择工程」按钮也一样）", "warn")
        self.log("提示：先点「检测环境」，缺什么会标红，再点「一键修复」")
        self.log("")

    # ---------------- UI ----------------
    def _build_ui(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass

        # 标题
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(head, text="🐋 川叶打包助手", bg=BG, fg=ACCENT,
                 font=("Microsoft YaHei", 17, "bold")).pack(side="left")
        tk.Label(head, text="Python(Kivy) → Android APK", bg=BG, fg="#6c7086",
                 font=("Microsoft YaHei", 10)).pack(side="left", padx=10)

        # ---- 当前工程（可切换 / 可拖拽）----
        pbox = tk.LabelFrame(self, text=" 当前工程 ", bg=BG, fg=FG,
                             font=("Microsoft YaHei", 10, "bold"),
                             bd=1, relief="groove")
        pbox.pack(fill="x", padx=14, pady=6)

        prow = tk.Frame(pbox, bg=BG)
        prow.pack(fill="x", padx=10, pady=(8, 2))

        pick_btn = tk.Button(prow, text="📂 选择工程", command=self.on_pick_project,
                             bg="#313244", fg=WARN_C, bd=0,
                             font=("Microsoft YaHei", 10, "bold"),
                             activebackground="#45475a", activeforeground=WARN_C,
                             padx=10, pady=4, cursor="hand2")
        pick_btn.pack(side="right", padx=(6, 0))

        self.lbl_proj = tk.Label(prow, text=self.project_dir, bg=BG, fg=ACCENT,
                                 font=("Consolas", 9), anchor="w", justify="left")
        self.lbl_proj.pack(side="left", fill="x", expand=True)

        self.lbl_drop = tk.Label(
            pbox,
            text="💡 也可以直接把东西拖进窗口：  文件夹 → 当工程用    "
                 "散装 .py 文件 → 自动在它旁边建「<名字>_APK工程」并补齐 spec",
            bg=BG, fg="#6c7086", font=("Microsoft YaHei", 8), anchor="w")
        self.lbl_drop.pack(fill="x", padx=10, pady=(0, 8))

        # ---- 环境检测区 ----
        env_box = tk.LabelFrame(self, text=" 环境检测 ", bg=BG, fg=FG,
                                font=("Microsoft YaHei", 10, "bold"),
                                bd=1, relief="groove")
        env_box.pack(fill="x", padx=14, pady=6)

        grid = tk.Frame(env_box, bg=BG)
        grid.pack(fill="x", padx=10, pady=8)

        items = [
            ("wsl",     "WSL 已安装"),
            ("distro",  "Ubuntu 发行版"),
            ("python",  "Python 3"),
            ("java",    "JDK 17"),
            ("buildozer", "buildozer"),
            ("cython",  "cython"),
            ("aptsrc",  "apt 源正常"),
            ("deps",    "编译依赖 (cmake/ssl等)"),
            ("pipsrc",  "pip 免锁 + 镜像"),
            ("sdk",     "Android SDK"),
            ("ndk",     "Android NDK"),
            ("project", "工程文件完整"),
        ]
        for i, (key, label) in enumerate(items):
            r, c = divmod(i, 3)
            cell = tk.Frame(grid, bg=BG)
            cell.grid(row=r, column=c, sticky="w", padx=6, pady=2)
            st = tk.Label(cell, text="○", bg=BG, fg="#6c7086",
                          font=("Consolas", 11, "bold"), width=2)
            st.pack(side="left")
            tk.Label(cell, text=label, bg=BG, fg=FG,
                     font=("Microsoft YaHei", 9)).pack(side="left")
            self.checks[key] = st

        # ---- 按钮区 ----
        btns = tk.Frame(self, bg=BG)
        btns.pack(fill="x", padx=14, pady=4)

        self.b_check = self._btn(btns, "① 检测环境", self.on_check, ACCENT)
        self.b_fix = self._btn(btns, "② 一键搭建环境", self.on_fix, WARN_C)
        self.b_ndk = self._btn(btns, "③ 准备 NDK", self.on_ndk, WARN_C)
        self.b_build = self._btn(btns, "④ 开始打包", self.on_build, OK_C)
        self.b_stop = self._btn(btns, "停止", self.on_stop, BAD_C)
        self.b_apk = self._btn(btns, "取回 APK", self.on_fetch_apk, ACCENT)
        self.b_open = self._btn(btns, "打开输出目录", self.on_open_out, "#cba6f7")
        self.b_exe = self._btn(btns, "⑤ 打 Windows EXE", self.on_build_exe, "#89dceb")

        # 第二行：打包记录
        btns2 = tk.Frame(self, bg=BG)
        btns2.pack(fill="x", padx=14, pady=(0, 4))
        self.b_hist = self._btn(btns2, "📜 打包记录", self.on_show_history, "#a6e3a1")
        self.b_req = self._btn(btns2, "📦 装依赖", self.on_install_deps, "#f9e2af")

        # ---- 日志区 ----
        # ---------------- AI 助手 ----------------
        ai_box = tk.LabelFrame(self, text=" 🤖 AI 助手（本地模型，不联网） ",
                               bg=BG, fg=FG,
                               font=("Microsoft YaHei", 10, "bold"),
                               bd=1, relief="groove")
        ai_box.pack(fill="x", padx=14, pady=(6, 0))

        ai_row = tk.Frame(ai_box, bg=BG)
        ai_row.pack(fill="x", padx=8, pady=(6, 8))

        self._btn(ai_row, "🩺 可迁移性体检", self.on_migrate_check, "#a6e3a1")
        self._btn(ai_row, "🔍 诊断打包错误", self.on_ai_diagnose, "#f9e2af")
        self._btn(ai_row, "📝 AI 写 spec", self.on_ai_spec, "#89dceb")
        self._btn(ai_row, "🧠 解释工程", self.on_ai_explain, "#cba6f7")
        self._btn(ai_row, "⚙️ API", self.on_ai_settings, "#a6adc8")

        log_box = tk.LabelFrame(self, text=" 日志 ", bg=BG, fg=FG,
                                font=("Microsoft YaHei", 10, "bold"),
                                bd=1, relief="groove")
        log_box.pack(fill="both", expand=True, padx=14, pady=(6, 12))

        self.log_text = tk.Text(log_box, bg="#11111b", fg=FG, bd=0,
                                font=("Consolas", 9), wrap="word",
                                insertbackground=FG)
        self.log_text.pack(side="left", fill="both", expand=True,
                           padx=(6, 0), pady=6)
        sb = tk.Scrollbar(log_box, command=self.log_text.yview)
        sb.pack(side="right", fill="y", pady=6)
        self.log_text.configure(yscrollcommand=sb.set)

        self.log_text.tag_configure("err", foreground=BAD_C)
        self.log_text.tag_configure("ok", foreground=OK_C)
        self.log_text.tag_configure("warn", foreground=WARN_C)

        # 状态栏
        self.status = tk.Label(self, text="就绪", bg=BG, fg="#6c7086",
                               font=("Microsoft YaHei", 9), anchor="w")
        self.status.pack(fill="x", padx=16, pady=(0, 8))

    def _btn(self, parent, text, cmd, color):
        b = tk.Button(parent, text=text, command=cmd,
                      bg="#313244", fg=color, bd=0,
                      font=("Microsoft YaHei", 10, "bold"),
                      activebackground="#45475a", activeforeground=color,
                      padx=12, pady=7, cursor="hand2")
        b.pack(side="left", padx=3, pady=2)
        return b

    # ---------------- AI 助手 ----------------
    def _ai_chat(self, prompt, system=None, max_tokens=900, timeout=300):
        """调一次 AI（走 core.ai_client，用户自己配的接口）"""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self.ai.chat(messages, max_tokens=max_tokens, timeout=timeout)

    @staticmethod
    def _ai_dedupe(text):
        """小模型偶尔会复读同一行，这里把重复折叠掉"""
        lines = text.splitlines()

        # 第一遍：连续重复（第 3 次起丢掉）
        stage1 = []
        repeat_run = 0
        last = None
        for line in lines:
            key = line.strip()
            if key and key == last:
                repeat_run += 1
                if repeat_run >= 2:
                    continue
            else:
                repeat_run = 0
                last = key
            stage1.append(line)

        # 第二遍：某个长行总共出现超过 6 次，后面的丢掉
        seen = {}
        stage2 = []
        for line in stage1:
            key = line.strip()
            if key and len(key) > 12:
                seen[key] = seen.get(key, 0) + 1
                if seen[key] > 6:
                    continue
            stage2.append(line)

        result = "\n".join(stage2)
        # 去掉的行太多就提示一下
        if len(stage2) < len(lines) * 0.85:
            result += "\n\n（原回答里有大量重复，已自动折叠）"
        return result

    def _ai_run(self, title, prompt, system=None, max_tokens=900):
        """后台跑 AI，结果打到日志里"""
        if self.ai_busy:
            messagebox.showinfo("等一下", "上一个 AI 任务还在跑")
            return

        self.ai_busy = True

        def worker():
            self.log("🤖 %s —— 本地模型正在想…" % title, "warn")
            self.set_status("🤖 AI 思考中…", WARN_C)
            try:
                out = self._ai_chat(prompt, system, max_tokens=max_tokens)
            except AIError as e:
                self.log("❌ AI 调用失败：%s" % e, "err")
                if not self.ai.available():
                    self.log("   点「⚙️ API」先把接口配好（服务地址 + Key + 模型名）", "warn")
                self.set_status("AI 失败", BAD_C)
                return
            except Exception as e:
                self.log("❌ AI 调用失败：%s" % e, "err")
                self.set_status("AI 失败", BAD_C)
                return
            finally:
                self.ai_busy = False

            if not out:
                self.log("⚠️ 模型没返回内容（上下文太长被截断？）", "warn")
                self.set_status("AI 空回答", WARN_C)
                return

            out = self._ai_dedupe(out)

            self.log("")
            self.log("┌─ %s ────────────────────" % title, "ok")
            for line in out.splitlines():
                self.log("│ " + line)
            self.log("└──────────────────────────────", "ok")
            self.log("")
            self.set_status("AI 完成", OK_C)

        threading.Thread(target=worker, daemon=True).start()

    def _proj_files(self, exts, limit=80):
        """扫工程里指定后缀的文件（返回相对路径）"""
        proj = self.project_dir
        if not proj or not os.path.isdir(proj):
            return []

        skip = {".buildozer", "build", "dist", "__pycache__", ".git",
                "备份", "历史脚本", "APK输出"}
        out = []
        for root, dirs, files in os.walk(proj):
            dirs[:] = [d for d in dirs if d not in skip]
            for f in files:
                if os.path.splitext(f)[1].lower() in exts:
                    out.append(os.path.relpath(os.path.join(root, f), proj))
                    if len(out) >= limit:
                        return out
        return out

    def on_ai_diagnose(self):
        try:
            content = self.log_text.get("end-500l", "end")
        except Exception:
            content = ""

        if not content or len(content.strip()) < 30:
            messagebox.showinfo("没有日志",
                                "日志框里还没内容。\n先点一次「一键打包」，失败后再来诊断。")
            return

        prompt = (
            "下面是一个「Python(Kivy) → Android APK」打包工具"
            "（WSL + buildozer + python-for-android）的运行日志。\n\n"
            "请你判断：\n"
            "1. 这次打包成功了吗？\n"
            "2. 如果失败，最根本的原因是什么（别只重复报错行的字面意思）？\n"
            "3. 具体怎么修？给能照着做的步骤。\n\n"
            "要求：中文，简洁。先说结论，再说修法。不要复述日志。\n\n"
            "===== 日志 =====\n" + content[-6000:]
        )

        self._ai_run(
            "诊断打包错误",
            prompt,
            system="你是 Android 打包排错专家，精通 buildozer、python-for-android、NDK、Gradle、Kivy。回答要一针见血。",
        )

    def on_ai_spec(self):
        proj = self.project_dir
        if not proj or not os.path.isdir(proj):
            messagebox.showwarning("没有工程", "先选一个工程")
            return

        py_files = self._proj_files({".py"}, limit=40)
        kv_files = self._proj_files({".kv"}, limit=20)

        if not py_files:
            messagebox.showinfo("空工程", "这个目录里没找到 .py 文件")
            return

        imports = set()
        stdlib = {
            "os", "sys", "re", "json", "time", "math", "random", "datetime",
            "threading", "queue", "collections", "itertools", "functools",
            "pathlib", "shutil", "subprocess", "ctypes", "io", "base64",
            "hashlib", "typing", "dataclasses", "enum", "logging", "traceback",
            "urllib", "socket", "struct", "copy", "glob", "tempfile", "uuid",
        }
        for rel in py_files[:20]:
            try:
                with open(os.path.join(proj, rel), "r",
                          encoding="utf-8", errors="replace") as f:
                    for line in f:
                        m = re.match(r"^\s*(?:from|import)\s+([A-Za-z_][\w.]*)", line)
                        if not m:
                            continue
                        top = m.group(1).split(".")[0]
                        if top and top not in stdlib:
                            imports.add(top)
            except Exception:
                pass

        existing = ""
        spec_path = os.path.join(proj, "buildozer.spec")
        if os.path.exists(spec_path):
            try:
                with open(spec_path, "r", encoding="utf-8", errors="replace") as f:
                    existing = f.read()[:2500]
            except Exception:
                pass

        prompt = (
            "我要给下面这个 Python(Kivy) 工程写 buildozer.spec。\n\n"
            "工程里的 .py 文件：\n" + "\n".join("  - " + p for p in py_files) + "\n\n"
            + ("工程里的 .kv 文件：\n" + "\n".join("  - " + p for p in kv_files) + "\n\n" if kv_files else "")
            + "扫描到的第三方 import：" + (", ".join(sorted(imports)) if imports else "（没有）") + "\n\n"
            + ("现有的 buildozer.spec：\n" + existing + "\n\n" if existing else "")
            + "请生成一份完整的 buildozer.spec，要求：\n"
            "1. requirements 里包含 kivy 和上面扫到的第三方包（不要塞标准库）\n"
            "2. android.api / ndk 用合理版本\n"
            "3. 每一项加中文注释说明是干什么的\n\n"
            "直接输出 spec 文本，用 ``` 包起来，别写太多解释。"
        )

        self._ai_run(
            "生成 buildozer.spec",
            prompt,
            system="你是 Python-for-Android 打包专家，写过大量 buildozer.spec。",
            max_tokens=1400,
        )

    def on_ai_explain(self):
        proj = self.project_dir
        if not proj or not os.path.isdir(proj):
            messagebox.showwarning("没有工程", "先选一个工程")
            return

        py_files = self._proj_files({".py"}, limit=25)
        if not py_files:
            messagebox.showinfo("空工程", "这个目录里没找到 .py 文件")
            return

        snippets = []
        for rel in py_files[:12]:
            try:
                with open(os.path.join(proj, rel), "r",
                          encoding="utf-8", errors="replace") as f:
                    snippets.append("### " + rel + "\n" + f.read(1200))
            except Exception:
                pass

        prompt = (
            "下面是一个准备打包成 Android APK 的 Python 工程。\n\n"
            "目录：" + proj + "\n\n"
            "文件清单：\n" + "\n".join("  - " + p for p in py_files) + "\n\n"
            "部分源码：\n\n" + "\n\n".join(snippets) + "\n\n"
            "请回答三件事：\n"
            "1. 这个工程是干什么的？（两句话）\n"
            "2. 打包成 Android 时最容易出问题的地方在哪？（具体到文件和原因）\n"
            "3. 有哪些会直接让 APK 跑起来就崩的坑？\n\n"
            "中文，简洁，按点回答。"
        )

        self._ai_run(
            "解释这个工程",
            prompt,
            system="你是 Android 打包与 Python 代码审查专家。",
            max_tokens=1200,
        )

    def on_ai_settings(self):
        dlg = tk.Toplevel(self)
        dlg.title("AI 接口设置（用你自己的 Key）")
        dlg.configure(bg=BG)
        dlg.geometry("580x430")
        dlg.transient(self)
        dlg.grab_set()

        tk.Label(dlg, text="服务地址 Base URL（OpenAI 兼容，一般以 /v1 结尾）",
                 bg=BG, fg=FG, font=("Microsoft YaHei", 9)).pack(anchor="w", padx=18, pady=(16, 3))
        e_base = tk.Entry(dlg, bg="#313244", fg=FG, bd=0,
                          insertbackground=FG, font=("Consolas", 10))
        e_base.pack(fill="x", padx=18, ipady=5)
        e_base.insert(0, self.ai.base_url)

        # 常用地址快捷填充（不预设任何 Key）
        quick = tk.Frame(dlg, bg=BG)
        quick.pack(fill="x", padx=18, pady=(6, 0))
        tk.Label(quick, text="常用：", bg=BG, fg="#6c7086",
                 font=("Microsoft YaHei", 8)).pack(side="left")
        for name, url in COMMON_BASES:
            b = tk.Button(quick, text=name, bg="#313244", fg="#a6adc8", bd=0,
                          font=("Microsoft YaHei", 8), padx=6, pady=2,
                          cursor="hand2",
                          command=lambda u=url: (e_base.delete(0, "end"), e_base.insert(0, u)))
            b.pack(side="left", padx=2)

        tk.Label(dlg, text="API Key",
                 bg=BG, fg=FG, font=("Microsoft YaHei", 9)).pack(anchor="w", padx=18, pady=(14, 3))
        e_key = tk.Entry(dlg, bg="#313244", fg=FG, bd=0, show="•",
                         insertbackground=FG, font=("Consolas", 10))
        e_key.pack(fill="x", padx=18, ipady=5)
        e_key.insert(0, self.ai.api_key)

        tk.Label(dlg, text="模型名（点右边按钮可以从服务端拉列表）",
                 bg=BG, fg=FG, font=("Microsoft YaHei", 9)).pack(anchor="w", padx=18, pady=(14, 3))
        mrow = tk.Frame(dlg, bg=BG)
        mrow.pack(fill="x", padx=18)
        e_model = tk.Entry(mrow, bg="#313244", fg=FG, bd=0,
                           insertbackground=FG, font=("Consolas", 10))
        e_model.pack(side="left", fill="x", expand=True, ipady=5)
        e_model.insert(0, self.ai.model)

        msg = tk.Label(dlg, text="", bg=BG, fg=OK_C,
                       font=("Microsoft YaHei", 9), justify="left", wraplength=520)
        msg.pack(anchor="w", padx=18, pady=(12, 0))

        tk.Label(dlg, text="Key 只存在本机 ~/.chuanye-packer/ai.json，不会上传、不会进 git",
                 bg=BG, fg="#6c7086", font=("Microsoft YaHei", 8)).pack(anchor="w", padx=18, pady=(10, 0))

        def build_client():
            return AIClient(base_url=e_base.get().strip(),
                            api_key=e_key.get().strip(),
                            model=e_model.get().strip())

        def do_test():
            c = build_client()
            msg.configure(text="测试中…", fg=WARN_C)
            dlg.update_idletasks()
            ok, text = c.test()
            msg.configure(text=("✅ " if ok else "❌ ") + text,
                          fg=OK_C if ok else BAD_C)

        def do_fetch_models():
            c = build_client()
            msg.configure(text="拉取模型列表…", fg=WARN_C)
            dlg.update_idletasks()
            try:
                names = AIClient.list_models(c.base_url, c.api_key, timeout=20)
            except Exception as e:
                msg.configure(text="❌ 拉取失败：" + str(e)[:90], fg=BAD_C)
                return
            if not names:
                msg.configure(text="⚠️ 服务端没返回模型", fg=WARN_C)
                return
            msg.configure(text="找到 %d 个模型，选一个：" % len(names), fg=OK_C)

            pick = tk.Toplevel(dlg)
            pick.title("选择模型")
            pick.configure(bg=BG)
            pick.geometry("420x320")
            pick.transient(dlg)

            lb = tk.Listbox(pick, bg="#181825", fg=FG, bd=0,
                            font=("Consolas", 10), selectbackground="#45475a")
            lb.pack(fill="both", expand=True, padx=10, pady=10)
            for n in names:
                lb.insert("end", n)
            if c.model in names:
                lb.selection_set(names.index(c.model))

            def use_it():
                sel = lb.curselection()
                if sel:
                    e_model.delete(0, "end")
                    e_model.insert(0, names[sel[0]])
                pick.destroy()

            self._btn(pick, "就用这个", use_it, "#a6e3a1")

        def do_save():
            self.ai = build_client()
            ok = self.ai.save()
            if ok:
                self.log("AI 接口已保存：%s" % self.ai.describe(), "ok")
            else:
                self.log("⚠️ AI 配置保存失败（写不进 ~/.chuanye-packer/）", "warn")
            dlg.destroy()

        row = tk.Frame(dlg, bg=BG)
        row.pack(fill="x", padx=18, pady=16)
        self._btn(row, "测试连接", do_test, "#a6e3a1")
        self._btn(row, "拉取模型列表", do_fetch_models, "#89dceb")
        self._btn(row, "保存", do_save, "#89b4fa")
        self._btn(row, "取消", dlg.destroy, "#f38ba8")

    # ---------------- 可迁移性体检 ----------------
    def on_migrate_check(self):
        proj = self.project_dir
        if not proj or not os.path.isdir(proj):
            messagebox.showwarning("没有工程", "先选一个工程")
            return

        # 让用户选目标（两个目标的致命清单完全不同）
        选安卓 = messagebox.askyesnocancel(
            "体检目标",
            "要体检哪个目标？\n\n"
            "「是」= Android APK（tkinter 这类会标红）\n"
            "「否」= Windows EXE（tkinter 完全没问题）\n"
            "「取消」= 两个都看")
        if 选安卓 is None:
            目标列表 = [("android", "Android APK"), ("exe", "Windows EXE")]
        elif 选安卓:
            目标列表 = [("android", "Android APK")]
        else:
            目标列表 = [("exe", "Windows EXE")]

        self.set_status("🩺 正在体检…", WARN_C)

        for target, 平台名 in 目标列表:
            try:
                rep = migrate_check.check(proj, target)
                text = migrate_check.format_report(rep)
            except Exception as e:
                self.log("❌ %s 体检失败：%s" % (平台名, e), "err")
                continue

            self.log("")
            for line in text.splitlines():
                if line.startswith("🔴"):
                    self.log(line, "err")
                elif line.startswith("🟡"):
                    self.log(line, "warn")
                elif line.startswith("🟢") or line.startswith("结论"):
                    self.log(line, "ok")
                else:
                    self.log(line)
            self.log("")

            fatal_n = len(rep["fatal"])
            if fatal_n:
                self.set_status("体检完成：%d 个致命问题" % fatal_n, BAD_C)
            else:
                self.set_status("体检完成", OK_C)

    # ---------------- 打包前自动体检 ----------------
    def _preflight(self, target):
        """
        打包前自动跑一遍可迁移性体检。
        target = "android" / "exe"
        返回 True 表示「可以继续打包」。
        """
        proj = self.project_dir
        if not proj or not os.path.isdir(proj):
            return True

        平台名 = "Android" if target == "android" else "Windows"

        try:
            rep = migrate_check.check(proj, target)
        except Exception as e:
            self.log("（打包前体检自己出错了，跳过：%s）" % e, "warn")
            return True

        fatal = rep["fatal"]
        warn = rep["warn"]

        if not fatal:
            if warn:
                self.log("🩺 打包前体检：无致命问题 ✅（%d 个要注意的）" % len(warn), "ok")
            else:
                self.log("🩺 打包前体检：完全通过 ✅", "ok")
            return True

        self.log("🩺 打包前体检：发现 %d 个致命问题" % len(fatal), "err")
        for mod, why, fix, files in fatal[:6]:
            self.log("   %s — %s" % (mod, why), "err")
            self.log("     → %s" % fix, "warn")
        if len(fatal) > 6:
            self.log("   … 还有 %d 个" % (len(fatal) - 6), "err")

        详情 = "\n".join("· %s — %s" % (m, f) for m, w, f, _ in fatal[:6])
        return messagebox.askyesno(
            "体检没通过",
            "这个工程有 %d 个依赖迁不到 %s：\n\n%s\n\n"
            "打出来大概率跑不起来。\n\n还是要打吗？"
            % (len(fatal), 平台名, 详情))

    # ---------------- 打包成 Windows EXE（PyInstaller，不走 WSL） ----------------
    def _find_entry_file(self, proj):
        """找入口：优先 main.py，其次目录里唯一的 .py"""
        p = os.path.join(proj, "main.py")
        if os.path.exists(p):
            return p

        pys = []
        try:
            for f in os.listdir(proj):
                if not f.endswith(".py") or f.startswith("_"):
                    continue
                if os.path.isfile(os.path.join(proj, f)):
                    pys.append(f)
        except Exception:
            return None

        if len(pys) == 1:
            return os.path.join(proj, pys[0])
        return None

    def _has_pyinstaller(self):
        try:
            import PyInstaller  # noqa: F401
            return True
        except ImportError:
            return False

    def on_build_exe(self):
        proj = self.project_dir
        if not proj or not os.path.isdir(proj):
            messagebox.showwarning("没有工程", "先选一个工程")
            return
        if self.busy:
            messagebox.showinfo("忙", "有任务在跑，等它结束")
            return

        entry = self._find_entry_file(proj)
        if not entry:
            messagebox.showinfo(
                "找不到入口",
                "打 EXE 需要一个明确的入口文件：\n\n"
                "  · main.py（推荐）\n"
                "  · 或者目录里只有一个 .py\n\n"
                "这个目录里有多个 .py，请指定其中一个改名叫 main.py。")
            return

        if not self._has_pyinstaller():
            ans = messagebox.askyesno(
                "缺 PyInstaller",
                "打 Windows EXE 需要 PyInstaller，现在还没装。\n\n"
                "要我自动装吗？（会执行 pip install pyinstaller）")
            if ans:
                self._pip_install_pyinstaller()
            return

        # ---- 打包前自动体检 ----
        if not self._preflight("exe"):
            self.log("已取消打包", "warn")
            self.set_status("已取消", WARN_C)
            return

        # ---- 选模式 ----
        模式 = messagebox.askyesnocancel(
            "打包模式",
            "单文件版：只出一个 exe，方便发给别人\n"
            "          代价是每次启动要先解压（慢 1~3 秒）\n\n"
            "目录版：出一个文件夹，启动快\n"
            "        代价是整个文件夹要一起发出去\n\n"
            "「是」= 单文件版    「否」= 目录版    「取消」= 不打了")
        if 模式 is None:
            self.log("已取消打包", "warn")
            return
        单文件 = 模式

        # ---- 自动找图标 ----
        图标 = None
        for 候选 in ("icon.ico", "app.ico", "favicon.ico"):
            _p = os.path.join(proj, 候选)
            if os.path.exists(_p):
                图标 = _p
                break

        # ---- 自动判断要不要藏黑窗口 ----
        界面库 = {"tkinter", "kivy", "kivymd", "PyQt5", "PyQt6", "PySide2", "PySide6", "wx"}
        try:
            _imports, _ = migrate_check.scan_imports(proj)
            有界面 = any(m in 界面库 for m in _imports)
        except Exception:
            有界面 = False

        # ---- 要不要带额外的文件 / 文件夹 ----
        额外 = []
        if messagebox.askyesno(
                "带额外文件吗？",
                "很多程序光有代码跑不起来，还要带：\n"
                "  · 图片 / 音频 / 配置文件（.png .wav .json .ini…）\n"
                "  · 数据文件夹（比如 resources/、assets/）\n\n"
                "要一起打进去吗？\n\n"
                "「是」= 接下来让你选文件和文件夹\n"
                "「否」= 只打代码，直接开始"):
            try:
                文件们 = filedialog.askopenfilenames(
                    title="选要一起打包的文件（可多选，直接取消就跳过）",
                    initialdir=proj)
                额外.extend(文件们 or [])

                目录 = filedialog.askdirectory(
                    title="再选一个要整个打进去的文件夹（取消就跳过）",
                    initialdir=proj)
                if 目录 and os.path.normpath(目录) != os.path.normpath(proj):
                    额外.append(目录)
            except Exception as e:
                self.log("（选文件出错了，跳过：%s）" % e, "warn")

            if 额外:
                self.log("📎 会一起打包 %d 项：" % len(额外), "ok")
                for p in 额外:
                    self.log("   %s" % p)

        self.busy = True
        self.b_exe.configure(state="disabled")
        self.set_status("📦 正在打包 EXE…", WARN_C)

        def worker():
            out_dir = os.path.join(proj, "EXE输出")
            work_dir = os.path.join(proj, "_exe_build")
            try:
                os.makedirs(out_dir, exist_ok=True)
                os.makedirs(work_dir, exist_ok=True)
            except Exception as e:
                self.log("❌ 建输出目录失败：%s" % e, "err")
                self.busy = False
                self.after(0, lambda: self.b_exe.configure(state="normal"))
                return

            cmd = [
                sys.executable, "-m", "PyInstaller",
                "--noconfirm", "--clean",
                "--distpath", out_dir,
                "--workpath", work_dir,
                "--specpath", work_dir,
            ]
            cmd.append("--onefile" if 单文件 else "--onedir")
            if 有界面:
                cmd.append("--windowed")
            if 图标:
                cmd += ["--icon", 图标]

            # 额外文件 / 文件夹 → --add-data "源;目标"
            # Windows 用 ; 分隔，其他平台用 :
            for 项 in 额外:
                try:
                    if os.path.isdir(项):
                        目标目录 = os.path.basename(os.path.normpath(项))
                    else:
                        目标目录 = "."
                    cmd += ["--add-data", "%s%s%s" % (项, os.pathsep, 目标目录)]
                except Exception:
                    pass

            cmd.append(entry)

            self.log("")
            self.log("📦 开始打包 Windows EXE", "ok")
            self.log("   入口：%s" % entry)
            self.log("   输出：%s" % out_dir)
            self.log("   模式：%s" % ("单文件" if 单文件 else "目录版"))
            self.log("   控制台：%s" % ("隐藏" if 有界面 else "保留"))
            self.log("   图标：%s" % (os.path.basename(图标) if 图标 else "默认"))
            if 额外:
                self.log("   附加：%d 项" % len(额外))
            self.log("")

            code = -1
            try:
                flags = 0x08000000 if os.name == "nt" else 0
                proc = subprocess.Popen(
                    cmd, cwd=proj,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                    creationflags=flags,
                )
                for line in proc.stdout:
                    line = line.rstrip()
                    if line:
                        self.log("  " + line)
                proc.wait()
                code = proc.returncode
            except Exception as e:
                self.log("❌ 打包出错：%s" % e, "err")
            finally:
                self.busy = False
                self.after(0, lambda: self.b_exe.configure(state="normal"))

            if code == 0:
                # 找产物：单文件直接在 out_dir 下；目录版在 out_dir\<程序名>\ 里面
                候选 = []
                try:
                    for f in os.listdir(out_dir):
                        完整 = os.path.join(out_dir, f)
                        if os.path.isfile(完整) and f.lower().endswith(".exe"):
                            候选.append(完整)
                        elif os.path.isdir(完整):
                            for sub in os.listdir(完整):
                                sub完整 = os.path.join(完整, sub)
                                if sub.lower().endswith(".exe") and os.path.isfile(sub完整):
                                    候选.append(sub完整)
                except Exception:
                    pass

                self.log("")
                if 候选:
                    # 取最大的那个（通常就是主程序）
                    full = max(候选, key=lambda p: os.path.getsize(p))
                    try:
                        大小 = "%.1f MB" % (os.path.getsize(full) / (1024 * 1024))
                    except Exception:
                        大小 = "?"

                    self.log("=" * 54, "ok")
                    self.log("  ✅ 打包成功", "ok")
                    self.log("=" * 54, "ok")
                    self.log("  程序：%s" % os.path.basename(full), "ok")
                    self.log("  位置：%s" % os.path.dirname(full), "ok")
                    self.log("  大小：%s" % 大小, "ok")
                    self.log("  模式：%s" % ("单文件（发给别人就发这一个）"
                                            if 单文件 else "目录版（整个文件夹一起发）"), "ok")
                    if 图标:
                        self.log("  图标：%s" % os.path.basename(图标), "ok")
                    self.log("=" * 54, "ok")
                    self.log("  💡 点「打开输出目录」可以直接跳到这个文件夹", "ok")

                    # 记住这次产物的目录，方便「打开输出目录」
                    self._last_out_dir = os.path.dirname(full)

                    # 记一笔打包历史
                    try:
                        import time as _time
                        self._add_history({
                            "kind": "EXE",
                            "project": proj,
                            "ok": True,
                            "mode": "单文件" if 单文件 else "目录版",
                            "output": full,
                            "size_mb": round(os.path.getsize(full) / (1024 * 1024), 2),
                            "icon": os.path.basename(图标) if 图标 else "",
                            "entry": os.path.basename(entry),
                        })
                    except Exception:
                        pass

                    self.set_status("EXE 完成", OK_C)
                else:
                    self.log("⚠️ 命令成功了，但 EXE输出 里没找到 exe", "warn")
                    self.set_status("EXE 异常", WARN_C)
            else:
                self.log("❌ 打包失败（退出码 %s）" % code, "err")
                self.log("   可以把日志喂给「🔍 诊断打包错误」让 AI 看看", "warn")
                self.set_status("EXE 打包失败", BAD_C)

        threading.Thread(target=worker, daemon=True).start()

    def _pip_install_pyinstaller(self):
        self.log("📦 正在安装 PyInstaller（可能要一两分钟）…", "warn")
        self.set_status("安装 PyInstaller…", WARN_C)

        def worker():
            try:
                flags = 0x08000000 if os.name == "nt" else 0
                proc = subprocess.Popen(
                    [sys.executable, "-m", "pip", "install", "pyinstaller"],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                    creationflags=flags,
                )
                for line in proc.stdout:
                    line = line.rstrip()
                    if line:
                        self.log("  " + line)
                proc.wait()
                if proc.returncode == 0:
                    self.log("✅ PyInstaller 装好了，再点一次「⑤ 打 Windows EXE」", "ok")
                    self.set_status("PyInstaller 就绪", OK_C)
                else:
                    self.log("❌ 安装失败，可以手动跑：pip install pyinstaller", "err")
                    self.set_status("安装失败", BAD_C)
            except Exception as e:
                self.log("❌ 安装出错：%s" % e, "err")
                self.set_status("安装失败", BAD_C)

        threading.Thread(target=worker, daemon=True).start()

    # ---------------- 打包记录 ----------------
    def _add_history(self, entry):
        """记一笔打包历史（出什么问题都不影响打包本身）"""
        try:
            打包记录.add(entry)
        except Exception:
            pass

    def on_show_history(self):
        dlg = tk.Toplevel(self)
        dlg.title("📜 打包记录")
        dlg.configure(bg=BG)
        dlg.geometry("820x500")
        dlg.transient(self)

        tk.Label(dlg, text=打包记录.stats(), bg=BG, fg="#a6adc8",
                 font=("Microsoft YaHei", 10)).pack(pady=(10, 4))

        框 = tk.Frame(dlg, bg=BG)
        框.pack(fill="both", expand=True, padx=12, pady=6)

        lb = tk.Listbox(框, bg="#181825", fg=FG, bd=0,
                        font=("Consolas", 9), selectbackground="#45475a",
                        activestyle="none")
        sb = tk.Scrollbar(框, command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        entries = 打包记录.load()
        if entries:
            for e in entries:
                try:
                    lb.insert("end", 打包记录.summarize(e))
                except Exception:
                    lb.insert("end", str(e)[:120])
        else:
            lb.insert("end", "（还没有打包记录）")

        def 双击(event=None):
            sel = lb.curselection()
            if not sel or not entries:
                return
            e = entries[sel[0]]
            路径 = e.get("output")
            if not 路径:
                messagebox.showinfo("没有产物", "这条记录里没有产物路径（可能是失败的）")
                return
            目录 = 路径 if os.path.isdir(路径) else os.path.dirname(路径)
            try:
                os.startfile(目录)
            except Exception as ex:
                messagebox.showerror("打不开", str(ex))

        lb.bind("<Double-Button-1>", 双击)

        row = tk.Frame(dlg, bg=BG)
        row.pack(fill="x", padx=12, pady=(4, 10))
        tk.Label(row, text="双击一条 → 打开它所在的文件夹",
                 bg=BG, fg="#6c7086",
                 font=("Microsoft YaHei", 8)).pack(side="left", padx=(0, 16))

        def 清空():
            if messagebox.askyesno("确认", "清空所有打包记录？（只删记录，不删文件）"):
                打包记录.clear()
                dlg.destroy()
                self.on_show_history()

        self._btn(row, "清空记录", 清空, "#f38ba8")
        self._btn(row, "关闭", dlg.destroy, "#a6adc8")

    # ---------------- 装依赖 ----------------
    def on_install_deps(self):
        proj = self.project_dir
        if not proj or not os.path.isdir(proj):
            messagebox.showwarning("没有工程", "先选一个工程")
            return
        if self.busy:
            messagebox.showinfo("忙", "有任务在跑，等它结束")
            return

        req = os.path.join(proj, "requirements.txt")

        # 优先用 requirements.txt
        if os.path.exists(req):
            try:
                with open(req, "r", encoding="utf-8", errors="replace") as f:
                    行们 = [l.strip() for l in f
                            if l.strip() and not l.strip().startswith("#")]
            except Exception as e:
                messagebox.showerror("读不了 requirements.txt", str(e))
                return

            if not 行们:
                messagebox.showinfo("空的", "requirements.txt 里没有内容")
                return

            列表 = "\n".join("  " + l for l in 行们[:20])
            更多 = "" if len(行们) <= 20 else "\n  …（还有 %d 项）" % (len(行们) - 20)
            if not messagebox.askyesno(
                    "装依赖",
                    "找到 requirements.txt，共 %d 项：\n\n%s%s\n\n"
                    "要用 pip 装上吗？" % (len(行们), 列表, 更多)):
                return

            self._pip_install(["-r", req], "requirements.txt")
            return

        # 没有 requirements.txt：从 import 推断
        try:
            imports, _ = migrate_check.scan_imports(proj)
        except Exception:
            imports = {}

        第三方 = sorted(m for m in imports if m not in migrate_check.STDLIB)

        if not 第三方:
            messagebox.showinfo("没有依赖",
                                "这个工程看起来只用标准库，不用装任何东西。")
            return

        列表 = "\n".join("  " + m for m in 第三方[:20])
        更多 = "" if len(第三方) <= 20 else "\n  …（还有 %d 个）" % (len(第三方) - 20)
        if not messagebox.askyesno(
                "装依赖",
                "没有 requirements.txt。\n\n"
                "从 import 扫出 %d 个第三方包：\n\n%s%s\n\n"
                "要逐个 pip install 吗？（已装过的会自动跳过）"
                % (len(第三方), 列表, 更多)):
            return

        self._pip_install(list(第三方), None)

    def _pip_install(self, 目标, 描述):
        """后台跑 pip install。目标：包名列表，或者 ["-r", 路径]"""
        命令行 = [sys.executable, "-m", "pip", "install"]
        if 描述:
            命令行 += list(目标)          # ["-r", req_path]
        else:
            命令行 += list(目标)

        self.log("")
        self.log("📦 开始装依赖：%s" % (描述 or " ".join(目标)), "ok")
        self.set_status("装依赖中…", WARN_C)

        def worker():
            code = -1
            try:
                flags = 0x08000000 if os.name == "nt" else 0
                proc = subprocess.Popen(
                    命令行,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                    creationflags=flags,
                )
                for line in proc.stdout:
                    line = line.rstrip()
                    if line:
                        self.log("  " + line)
                proc.wait()
                code = proc.returncode
            except Exception as e:
                self.log("❌ 装依赖出错：%s" % e, "err")
            finally:
                if code == 0:
                    self.log("✅ 依赖装好了", "ok")
                    self.set_status("依赖就绪", OK_C)
                elif code > 0:
                    self.log("❌ 有些包装不上（pip 退出码 %s）" % code, "err")
                    self.log("   常见的：包名写错 / 没有预编译 wheel / 需要 C 编译器", "warn")
                    self.set_status("依赖安装失败", BAD_C)

        threading.Thread(target=worker, daemon=True).start()

    # ---------------- 日志 ----------------
    def log(self, msg, tag=None):
        self.log_queue.put((msg, tag))

    def _pump_log(self):
        try:
            while True:
                msg, tag = self.log_queue.get_nowait()
                ts = datetime.now().strftime("%H:%M:%S")
                self.log_text.insert("end", f"[{ts}] {msg}\n", tag)
                self.log_text.see("end")
        except queue.Empty:
            pass
        self.after(120, self._pump_log)

    def set_status(self, text, color="#6c7086"):
        self.status.configure(text=text, fg=color)

    def _set_check(self, key, state):
        """state: ok / bad / warn / run"""
        lbl = self.checks.get(key)
        if not lbl:
            return
        sym, col = {
            "ok":   ("✓", OK_C),
            "bad":  ("✗", BAD_C),
            "warn": ("!", WARN_C),
            "run":  ("…", ACCENT),
            "":     ("○", "#6c7086"),
        }.get(state, ("○", "#6c7086"))
        lbl.configure(text=sym, fg=col)

    def _busy(self, on, what=""):
        self.busy = on
        state = "disabled" if on else "normal"
        for b in (self.b_check, self.b_fix, self.b_ndk, self.b_build,
                  self.b_apk, self.b_open):
            b.configure(state=state)
        self.b_stop.configure(state="normal" if on else "disabled")
        self.set_status(what, ACCENT if on else "#6c7086")

    def _bg(self, fn, *a, **kw):
        threading.Thread(target=fn, args=a, kwargs=kw, daemon=True).start()

    # =================== 工程切换 / 拖拽 ===================
    def _set_project(self, path, note=""):
        """切换当前工程。"""
        self.project_dir = path
        self.apk_out = os.path.join(path, "APK输出")
        self.lbl_proj.configure(text=path)
        self.log(f"📁 当前工程 → {path} {note}", "ok")

    def on_pick_project(self):
        d = filedialog.askdirectory(
            title="选择要打包的工程目录",
            initialdir=os.path.dirname(self.project_dir) or "D:\\")
        if d:
            self._set_project(os.path.abspath(d), "（手动选择）")

    def on_drop(self, paths):
        """文件被拖进来了 —— 这个回调在主线程，可以安全碰控件。"""
        self.log("")
        self.log(f"📥 拖入 {len(paths)} 项：")
        for p in paths[:6]:
            self.log("   " + p)
        if len(paths) > 6:
            self.log(f"   …还有 {len(paths) - 6} 项")
        self._bg(self._do_drop, paths)

    def _do_drop(self, paths):
        self._busy(True, "处理拖入的内容…")
        try:
            proj = make_project_from_files(
                paths, log=self.log,
                ask_name=self._ask_name, ask_entry=self._ask_entry)
            if proj:
                self.after(0, self._set_project, proj, "（拖入）")
                self.log("")
                self.log("下一步：「② 一键修复」把工程同步进 WSL →「④ 开始打包」", "ok")
            else:
                self.log("  处理中止，没有产出工程", "warn")
        except Exception as e:              # noqa: BLE001
            self.log(f"❌ 处理失败：{type(e).__name__}: {e}", "err")
        self.log("")
        self._busy(False)

    def _ask_on_main(self, fn):
        """后台线程里请求主线程弹窗并等结果（tkinter 不能跨线程开窗）。"""
        box, done = {}, threading.Event()

        def wrapper():
            try:
                box["v"] = fn()
            except Exception:               # noqa: BLE001
                box["v"] = None
            finally:
                done.set()

        self.after(0, wrapper)
        done.wait()
        return box.get("v")

    def _ask_name(self, default):
        return self._ask_on_main(lambda: simpledialog.askstring(
            "新建工程",
            "给这个工程起个名字：\n（会在同一目录建一个「<名字>_APK工程」文件夹）",
            initialvalue=default, parent=self))

    def _ask_entry(self, candidates):
        return self._ask_on_main(lambda: simpledialog.askstring(
            "选入口文件",
            "工程里没有 main.py。\n请输入用哪个 .py 当入口（可选项：\n"
            + "、".join(candidates) + "）",
            initialvalue=candidates[0], parent=self))

    # =================== ① 检测环境 ===================
    def on_check(self):
        self._bg(self._do_check)

    def _do_check(self):
        self._busy(True, "检测中…")
        self.log("──────── 开始环境检测 ────────")
        for k in self.checks:
            self.after(0, self._set_check, k, "run")

        # 1) WSL 是否可用
        rc, out = wsl_run(["-l", "-q"], timeout=30)
        if rc != 0 or WSL_DISTRO.lower() not in (out or "").lower():
            self.after(0, self._set_check, "wsl", "bad")
            self.log(f"❌ WSL 不可用或没有 {WSL_DISTRO} 发行版", "err")
            self.log(out.strip()[:300], "err")
            self._busy(False, "WSL 不可用")
            return
        self.after(0, self._set_check, "wsl", "ok")
        self.after(0, self._set_check, "distro", "ok")
        self.log("✓ WSL + Ubuntu 正常")

        # 2) 基础工具
        probe = (
            "echo PY=$(python3 -c 'import sys;print(\"%d.%d\"%sys.version_info[:2])' 2>/dev/null || echo NO);"
            "echo JAVA=$(java -version 2>&1 | head -1 | grep -oE '[0-9]+' | head -1 || echo NO);"
            "echo BZ=$(buildozer --version 2>/dev/null | grep -oE '[0-9.]+' || echo NO);"
            "echo CY=$(cython --version 2>&1 | grep -oE '[0-9.]+' | head -1 || echo NO)"
        )
        rc, out = wsl_run(["-e", "bash", "-c", probe], timeout=90)
        vals = dict(re.findall(r"^([A-Z]+)=(.*)$", out or "", re.M))
        self.log(f"   Python={vals.get('PY')}  JDK={vals.get('JAVA')}  "
                 f"buildozer={vals.get('BZ')}  cython={vals.get('CY')}")

        self.after(0, self._set_check, "python",
                   "ok" if vals.get("PY", "NO") != "NO" else "bad")
        self.after(0, self._set_check, "java",
                   "ok" if vals.get("JAVA") == "17" else
                   ("warn" if vals.get("JAVA") != "NO" else "bad"))
        self.after(0, self._set_check, "buildozer",
                   "ok" if vals.get("BZ", "NO") != "NO" else "bad")
        self.after(0, self._set_check, "cython",
                   "ok" if vals.get("CY", "NO") != "NO" else "bad")

        # 3) apt 源 / 依赖 / pip
        probe2 = (
            "apt-get update -qq >/dev/null 2>&1 && echo APT=ok || echo APT=bad;"
            "M=0; for p in cmake libssl-dev libffi-dev libncurses-dev ccache; do "
            "dpkg -l $p 2>/dev/null | grep -q '^ii' || M=$((M+1)); done; echo DEPS=$M;"
            "grep -q 'break-system-packages' /root/.config/pip/pip.conf 2>/dev/null "
            "&& echo PIP=ok || echo PIP=bad"
        )
        rc, out = wsl_run(["-e", "bash", "-c", probe2], timeout=180)
        v2 = dict(re.findall(r"^([A-Z]+)=(.*)$", out or "", re.M))
        apt_ok = v2.get("APT") == "ok"
        self.after(0, self._set_check, "aptsrc", "ok" if apt_ok else "bad")
        self.log(("✓" if apt_ok else "✗") + " apt 源 " +
                 ("正常" if apt_ok else "异常（需要修复）"),
                 None if apt_ok else "err")
        try:
            miss = int(v2.get("DEPS", "99"))
        except Exception:
            miss = 99
        self.after(0, self._set_check, "deps", "ok" if miss == 0 else "bad")
        self.log(("✓ 编译依赖齐全" if miss == 0 else f"✗ 缺 {miss} 个编译依赖"),
                 None if miss == 0 else "err")
        pip_ok = v2.get("PIP") == "ok"
        self.after(0, self._set_check, "pipsrc", "ok" if pip_ok else "bad")
        self.log(("✓" if pip_ok else "✗") + " pip 配置 " +
                 ("正常" if pip_ok else "缺 break-system-packages"), None if pip_ok else "err")

        # 4) SDK / NDK
        probe3 = (
            "P=/root/.buildozer/android/platform;"
            "[ -d $P/android-sdk ] && echo SDK=ok || echo SDK=no;"
            "ls -d $P/android-ndk-r* 2>/dev/null | head -1 | grep -q ndk "
            "&& echo NDK=ok || echo NDK=no"
        )
        rc, out = wsl_run(["-e", "bash", "-c", probe3], timeout=60)
        v3 = dict(re.findall(r"^([A-Z]+)=(.*)$", out or "", re.M))
        sdk_ok = v3.get("SDK") == "ok"
        ndk_ok = v3.get("NDK") == "ok"
        self.after(0, self._set_check, "sdk", "ok" if sdk_ok else "warn")
        self.after(0, self._set_check, "ndk", "ok" if ndk_ok else "warn")
        self.log(("✓ Android SDK 已就绪" if sdk_ok else "! Android SDK 未下载（打包时会自动下）"),
                 None if sdk_ok else "warn")
        self.log(("✓ Android NDK 已就绪" if ndk_ok
                  else "! Android NDK 未就绪（dl.google.com 国内不通，请点「③ 准备 NDK」）"),
                 None if ndk_ok else "warn")

        # 5) 工程文件（必需：入口 + 打包配置）
        need = ["main.py", "buildozer.spec"]
        miss_files = [f for f in need
                      if not os.path.exists(os.path.join(self.project_dir, f))]
        self.after(0, self._set_check, "project", "ok" if not miss_files else "bad")
        if miss_files:
            self.log(f"✗ 工程缺文件: {miss_files}", "err")
        else:
            extra = [f for f in ("assets/ffmpeg-bundle", "res/xml/file_paths.xml")
                     if os.path.exists(os.path.join(self.project_dir,
                                                    f.replace("/", os.sep)))]
            self.log("✓ 工程文件完整" + (f"（另含 {', '.join(extra)}）" if extra else ""))

        self.log("──────── 检测结束 ────────")
        self.log("")
        self._busy(False)

    # =================== ② 一键搭建环境 ===================
    def on_fix(self):
        if not messagebox.askyesno(
                "一键搭建环境",
                "会自动检查并补齐打包需要的全部环境：\n\n"
                "  1. apt 源 → 清华镜像 + 编译依赖 + JDK 17\n"
                "  2. pip 源 → 清华镜像 + buildozer / cython\n"
                "  3. Android SDK（platform-34 / build-tools 35 / platform-tools）\n"
                "  4. Android NDK r25b（约 500 MB）\n"
                "  5. Gradle 8.14.3（约 215 MB）\n"
                "  6. 打补丁（buildozer 兜底 · gradle 内存 · Maven 镜像）\n\n"
                "全部走国内镜像，不需要 VPN。\n"
                "第一次可能要下 1 GB 左右、花十几分钟到半小时。\n"
                "已经装好的会自动跳过 —— 重复点也安全。\n\n开始吗？"):
            return
        self._bg(self._do_fix)

    def _do_fix(self):
        self._busy(True, "搭建环境中…（首次要下载几百 MB，别关窗口）")
        self.log("──────── ② 一键搭建环境 ────────")
        self.log("镜像：清华(apt/pip) + 腾讯(Android SDK / NDK / Gradle)")
        self.log("")

        rc, out = wsl_bash(SCRIPTS["env"], timeout=7200)
        for line in (out or "").splitlines():
            s = line.rstrip()
            t = s.strip()
            if not t or set(t) <= {"="}:
                continue                      # 跳过空行和纯分隔线
            tag = None
            if t.startswith("❌"):
                tag = "err"
            elif t.startswith("✅"):
                tag = "ok"
            elif t.startswith("⚠️"):
                tag = "warn"
            self.log(s, tag)

        self.log("")
        if rc == 0:
            self.log("✅ 环境搭建脚本跑完", "ok")
        else:
            self.log(f"⚠️ 脚本退出码 {rc}，请看上面标 ❌ 的地方", "warn")
            self.log("   网络问题可以直接再点一次，下好的不会重下", "warn")

        # ---- 把工程同步进 WSL ----
        self.log("")
        self.log("[同步工程到 WSL]")
        self.log(f"   源工程: {self.project_dir}")
        rc2, out2 = wsl_bash(SCRIPTS["setup"], wsl_path(self.project_dir), timeout=900)
        for line in (out2 or "").splitlines():
            s = line.strip()
            if (s.startswith("✅") or s.startswith("❌") or s.startswith("⚠️")
                    or s.startswith("源工程") or s.startswith("MISS")):
                self.log("   " + s)
        if rc2 == 0:
            self.log("   ✅ 工程已同步", "ok")
        else:
            self.log(f"   ⚠️ 同步脚本退出码 {rc2}", "warn")

        self.log("")
        self.log("下一步：点「④ 开始打包」🐋", "ok")
        self.log("")
        self._busy(False, "环境搭建完成")

    # =================== ③ 准备 NDK ===================
    def on_ndk(self):
        self._bg(self._do_ndk)

    def _do_ndk(self):
        self._busy(True, "下载 NDK…")
        self.log("──────── 准备 Android NDK ────────")
        self.log("原因：buildozer 硬编码从 dl.google.com 下载，国内不通。")
        self.log("改用国内镜像（约 600MB，视网速 5-20 分钟）…")
        rc, out = wsl_bash(SCRIPTS["get_ndk"], timeout=3600)
        for line in (out or "").splitlines():
            if re.search(r"(✅|❌|尝试:|下载完成|已就位|大小|失败|目录大小)", line):
                self.log("   " + line, "ok" if "✅" in line else None)
        if rc == 0:
            self.log("   ✅ NDK 就绪", "ok")
        else:
            self.log(f"   ❌ NDK 下载失败（退出码 {rc}）", "err")
            self.log("   可稍后重试，或手动下载放到 /root/.buildozer/android/platform/")
        self.log("")
        self._busy(False, "NDK 处理完成")

    # =================== ④ 开始打包 ===================
    def on_build(self):
        # 打包前自动体检（Android 目标）
        if not self._preflight("android"):
            self.log("已取消打包", "warn")
            self.set_status("已取消", WARN_C)
            return

        if not messagebox.askyesno(
                "开始打包",
                "将启动 buildozer 打包（后台运行）。\n\n"
                "首次构建需要下载组件 + 交叉编译，可能要 1~2 小时。\n"
                "日志会实时显示在这里。\n\n开始吗？"):
            return
        self._bg(self._do_build)

    def _do_build(self):
        self._busy(True, "打包中…")
        self.log("──────── 启动打包 ────────")

        # 先清日志
        wsl_run(["-e", "bash", "-c", f"rm -f {WSL_LOG}"], timeout=30)

        # 后台启动 buildozer（脱离会话，防止我这边断开导致中断）
        start_cmd = (f"cd {WSL_BUILD_DIR} && "
                     f"setsid nohup buildozer android debug > {WSL_LOG} 2>&1 < /dev/null & "
                     f"sleep 6 && pgrep -af 'buildozer android debug' | head -2")
        rc, out = wsl_run(["-e", "bash", "-c", start_cmd], timeout=120)
        if "buildozer" not in (out or ""):
            self.log("❌ 启动失败：", "err")
            self.log((out or "")[:400], "err")
            self._busy(False, "启动失败")
            return
        self.log("✅ buildozer 已在后台运行", "ok")
        self.log(f"   日志: {WSL_LOG}")
        self.log("")

        # 实时跟踪日志
        seen = 0
        last = time.time()
        idle = 0
        while True:
            time.sleep(4)
            rc, out = wsl_run(
                ["-e", "bash", "-c", f"tail -c 200000 {WSL_LOG} 2>/dev/null | wc -l"],
                timeout=30)
            try:
                total = int((out or "0").strip() or 0)
            except Exception:
                total = 0

            if total > seen:
                rc2, chunk = wsl_run(
                    ["-e", "bash", "-c",
                     f"tail -n +{seen + 1} {WSL_LOG} 2>/dev/null | head -200"],
                    timeout=30)
                for line in (chunk or "").splitlines():
                    if not line.strip():
                        continue
                    tag = None
                    if re.search(r"(?i)\b(error|failed|traceback|exception)\b", line):
                        tag = "err"
                    elif re.search(r"(?i)(✅|success|buildozer.*succeeded|APK.*built)", line):
                        tag = "ok"
                    self.log(line[:300], tag)
                seen = total
                idle = 0
                last = time.time()
            else:
                idle += 4
                if idle >= 60:
                    self.log("   … 仍在构建（无新输出）")
                    idle = 0

            # 进程是否还活着
            rc3, alive = wsl_run(
                ["-e", "bash", "-c",
                 "pgrep -f 'buildozer android debug' >/dev/null && echo ALIVE || echo DEAD"],
                timeout=30)
            apk_rc, apk_out = wsl_run(
                ["-e", "bash", "-c", f"ls {WSL_BUILD_DIR}/bin/*.apk 2>/dev/null | head -3"],
                timeout=30)
            has_apk = ".apk" in (apk_out or "")

            if has_apk:
                self.log("")
                self.log("🎉 打包成功！发现 APK：", "ok")
                第一个 = ""
                for a in (apk_out or "").splitlines():
                    a = a.strip()
                    if a:
                        self.log("   " + a, "ok")
                        if not 第一个:
                            第一个 = a
                self.log("   点「取回 APK」复制到工作区", "ok")

                # 记一笔历史
                self._add_history({
                    "kind": "APK",
                    "project": self.project_dir,
                    "ok": True,
                    "mode": "buildozer debug",
                    "output": 第一个,
                })

                self.after(0, self._fetch_apk_silent)
                break

            if "DEAD" in (alive or "") and not has_apk:
                self.log("")
                self.log("❌ buildozer 已退出，但没有生成 APK", "err")
                self.log("   请把上面的错误日志发给小鲸分析", "warn")

                self._add_history({
                    "kind": "APK",
                    "project": self.project_dir,
                    "ok": False,
                    "mode": "buildozer debug",
                    "note": "buildozer 退出但没生成 APK",
                })
                break

        self.log("")
        self._busy(False, "打包流程结束")

    def on_stop(self):
        if not messagebox.askyesno("停止", "确定终止正在进行的构建吗？"):
            return
        self._bg(self._do_stop)

    def _do_stop(self):
        self.log("正在终止构建…", "warn")
        rc, out = wsl_run(["-e", "bash", "-c",
                           "pkill -f 'buildozer android debug'; sleep 1; "
                           "pgrep -f 'buildozer android debug' >/dev/null && echo STILL || echo KILLED"],
                          timeout=60)
        self.log("   " + ("已终止" if "KILLED" in (out or "") else "仍有残留进程"), "warn")
        self._busy(False, "已停止")

    # =================== 取回 APK ===================
    def on_fetch_apk(self):
        self._bg(self._fetch_apk_silent)

    def _fetch_apk_silent(self):
        self.log("──────── 取回 APK ────────")
        rc, out = wsl_run(["-e", "bash", "-c",
                           f"ls -1 {WSL_BUILD_DIR}/bin/*.apk 2>/dev/null"],
                          timeout=60)
        apks = [l.strip() for l in (out or "").splitlines() if l.strip().endswith(".apk")]
        if not apks:
            self.log("   ⚠️ 没找到 APK，请先完成打包", "warn")
            return
        os.makedirs(self.apk_out, exist_ok=True)
        for src in apks:
            name = os.path.basename(src)
            dst = os.path.join(self.apk_out, name)
            self.log(f"   复制 {name} …")
            rc, _ = wsl_run(["-e", "bash", "-c",
                             f"cp -f '{src}' '{wsl_path(dst)}'"], timeout=600)
            if os.path.exists(dst):
                mb = os.path.getsize(dst) / 1024 / 1024
                self.log(f"   ✅ {dst}  ({mb:.1f} MB)", "ok")
            else:
                self.log(f"   ❌ 复制失败: {name}", "err")
        self.log(f"   输出目录: {self.apk_out}", "ok")
        self.log("")

        # 记住 APK 输出目录，方便「打开输出目录」直接跳过去
        self._last_out_dir = self.apk_out

    def on_open_out(self):
        # 优先打开「最近一次打包产物」所在的目录（EXE 和 APK 输出位置不一样）
        目标 = getattr(self, "_last_out_dir", None)
        if not 目标 or not os.path.isdir(目标):
            目标 = self.apk_out

        try:
            os.makedirs(目标, exist_ok=True)
        except Exception:
            pass

        try:
            os.startfile(目标)      # Windows
        except Exception:           # noqa: BLE001
            self.log(f"请手动打开: {目标}")


# ---------------------------------------------------------------------------
def selftest():
    """自检：把解析出来的路径写进 _selftest.txt。

    打包成 --windowed 的 exe 后看不到控制台，所以结果同时写文件。

    用法:
        python 川叶打包助手.py   # 入口文件名暂未改，见 README --selftest
        dist\\川叶打包助手.exe --selftest
    """
    lines = [
        f"frozen (是否 exe)  : {getattr(sys, 'frozen', False)}",
        f"BASE_DIR (自身所在) : {BASE_DIR}",
        f"HERE  (脚本所在)    : {HERE}",
        f"HOST_BUILD_DIR     : {HOST_BUILD_DIR}",
        f"APK_OUT            : {APK_OUT}",
        "",
        "① 工程文件检查:",
    ]
    for rel in ["main.py", "buildozer.spec", "assets/ffmpeg-bundle",
                "res/xml/file_paths.xml"]:
        p = os.path.join(HOST_BUILD_DIR, rel.replace("/", os.sep))
        ok = os.path.exists(p)
        size = f"{os.path.getsize(p) / 1024 / 1024:.2f} MB" if ok and os.path.isfile(p) else ""
        lines.append(f"   {'OK  ' if ok else 'MISS'} {rel}  {size}")

    lines += ["", "② WSL 脚本检查:"]
    for k, fn in SCRIPT_FILES.items():
        win = os.path.join(HERE, fn)
        lines.append(f"   {'OK  ' if os.path.exists(win) else 'MISS'} {win}")

    lines += [
        "",
        f"③ APK 输出目录存在 : {os.path.isdir(APK_OUT)}",
        f"④ WSL 发行版       : {WSL_DISTRO}",
        f"⑤ WSL 工程目录     : {WSL_BUILD_DIR}",
    ]

    text = "\n".join(lines)
    out = os.path.join(BASE_DIR, "_selftest.txt")
    try:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception as e:      # noqa: BLE001
        out = f"(写入失败: {e})"
    print(text)
    print(f"\n已写入: {out}")


def main():
    if sys.platform != "win32":
        print("⚠️ 本工具设计在 Windows 上运行（通过 WSL 打包）")
        print("   在 Linux/macOS 上请直接使用 buildozer")
        return
    app = PackerApp()
    app.mainloop()


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
        sys.exit(0)
    main()
