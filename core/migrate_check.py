# -*- coding: utf-8 -*-
"""
可迁移性体检 —— 动手打包之前，先告诉你「这条路走不通」
====================================================================
新手最惨的经历不是打包失败，是**打了三天才发现根本不行**。

这个模块扫一遍工程的 import，按能不能迁到 Android 分三档：

    fatal : 绝对不行（Android 上根本没有这个库，或者需要重写）
    warn  : 能装，但要额外编译 / 配置 / 改代码
    ok    : 没问题

注意：这份清单是**经验判断**，不是绝对真理。
不同版本、不同 recipe、不同写法都可能翻盘——它只负责**提前警告**，不替你做决定。
"""

import os
import re

# ============================================================
#  致命：Android 上不存在，或者基本不可能迁
# ============================================================
FATAL = {
    # ---- 桌面 GUI ----
    "tkinter": ("桌面 GUI 库", "Android 没有窗口系统。换成 kivy / toga"),
    "tkinter.simpledialog": ("桌面 GUI 库", "同上"),
    "tkinter.messagebox": ("桌面 GUI 库", "同上"),
    "tkinter.filedialog": ("桌面 GUI 库", "同上"),
    "tkinter.ttk": ("桌面 GUI 库", "同上"),
    "PyQt5": ("桌面 GUI 库", "要交叉编译 Qt，androiddeployqt 流程完全不同"),
    "PyQt6": ("桌面 GUI 库", "同上"),
    "PySide2": ("桌面 GUI 库", "同上"),
    "PySide6": ("桌面 GUI 库", "同上"),
    "wx": ("桌面 GUI 库", "没有 Android 后端"),

    # ---- Windows 专用 ----
    "win32api": ("Windows API", "只有 Windows 有"),
    "win32con": ("Windows API", "只有 Windows 有"),
    "win32gui": ("Windows API", "只有 Windows 有"),
    "win32com": ("Windows COM", "只有 Windows 有"),
    "win32process": ("Windows API", "只有 Windows 有"),
    "pywintypes": ("Windows 类型", "只有 Windows 有"),
    "winreg": ("Windows 注册表", "Android 没有注册表"),
    "msvcrt": ("MSVC 运行时", "只有 Windows 有"),
    "comtypes": ("Windows COM", "只有 Windows 有"),
    "clr": ("pythonnet", "要点亮 .NET 运行时，Android 上很麻烦"),

    # ---- 桌面自动化 ----
    "pyautogui": ("鼠标键盘自动化", "依赖真实桌面和屏幕"),
    "keyboard": ("全局键盘钩子", "Android 没有"),
    "mouse": ("全局鼠标钩子", "Android 没有"),
    "pynput": ("输入设备控制", "Android 没有"),
    "pygetwindow": ("窗口管理", "Android 没有窗口这一说"),
    "win10toast": ("Windows 通知", "只有 Windows 有"),

    # ---- 浏览器自动化 ----
    "selenium": ("浏览器自动化", "Android 上没有可驱动的桌面浏览器"),
    "playwright": ("浏览器自动化", "同上"),

    # ---- 其他确定不可行 ----
    "pywin32": ("Windows API 合集", "只有 Windows 有"),
    "winapps": ("Windows 应用控制", "只有 Windows 有"),
    "uiautomation": ("Windows UI 自动化", "只有 Windows 有"),
}

# ============================================================
#  警告：能跑，但要付出代价
# ============================================================
WARN = {
    "numpy": ("数值计算", "python-for-android 有 recipe，但交叉编译要 20 分钟以上"),
    "scipy": ("科学计算", "依赖难编译，recipe 不稳定"),
    "pandas": ("数据分析", "依赖 numpy + 一堆 C 扩展，编译很久"),
    "matplotlib": ("绘图", "需要后端支持，Android 上要用 kivy 的 canvas 重画"),
    "cv2": ("OpenCV", "有 recipe 但体积巨大（>100 MB），首次编译失败率高"),
    "opencv-python": ("OpenCV", "同 cv2"),
    "PIL": ("图像处理", "Pillow 有 recipe，基本可用，但要注意版本"),
    "Pillow": ("图像处理", "有 recipe，基本可用"),
    "requests": ("HTTP 请求", "能用，但要在 spec 里加 INTERNET 权限"),
    "urllib3": ("HTTP 底层库", "跟随 requests，能用"),
    "cryptography": ("加密", "有 recipe，编译较慢"),
    "lxml": ("XML 解析", "依赖 libxml2，编译麻烦"),
    "sqlalchemy": ("ORM", "纯 Python 部分能用，C 扩展部分不行"),
    "pydantic": ("数据校验", "v2 依赖 Rust 编译，可能失败"),
    "soundfile": ("音频读写", "依赖 libsndfile，要自己打包"),
    "pyaudio": ("录音", "依赖 portaudio，要自己编译"),
    "sounddevice": ("录音", "同上"),
    "serial": ("串口", "Android 没有传统串口设备"),
    "usb": ("USB 访问", "Android 走 USB Host API，pyusb 不适用"),
    "psutil": ("系统信息", "部分功能在 Android 上拿不到"),
    "GPUtil": ("显卡信息", "Android 没有可访问的显卡信息"),
    "wmi": ("Windows 管理规范", "只有 Windows 有"),
    "socketio": ("Socket.IO", "能用，但要处理好生命周期"),
    "aiohttp": ("异步 HTTP", "能用，注意事件循环"),
    "multiprocessing": ("多进程", "Android 上受限，建议用 threading"),
    "subprocess": ("子进程", "Android 上能调用的命令极少"),
}

# ============================================================
#  明确安全
# ============================================================
SAFE_EXTRA = {
    "kivy": "Kivy 原生支持 Android（这也是本工具默认的 GUI 方案）",
    "kivymd": "Kivy 的 Material 皮肤，纯 Python",
    "plyer": "Kivy 官方跨平台抽象层，专门为移动端设计",
    "pyjnius": "python-for-android 自带，用来调 Java API",
    "jnius": "python-for-android 自带",
    "android": "python-for-android 提供的 Android 模块",
}

# ============================================================
#  打 Windows EXE 时的清单（和 Android 完全不同！）
# ============================================================
#  打 EXE 时，tkinter / PyQt / pywin32 全都是好东西 —— 它们在 Windows 上跑得最好。
#  真正不行的是「Android 专用」的那些模块，以及体积爆炸的深度学习框架。

FATAL_EXE = {
    "android": ("python-for-android 专用模块", "只在 Android 上有，桌面上不存在"),
    "jnius": ("Java 桥", "只在 Android 上有"),
    "pyjnius": ("Java 桥", "只在 Android 上有"),
}

WARN_EXE = {
    "tkinter": ("桌面 GUI", "打 EXE 完全没问题（这是它的主场）"),
    "PyQt5": ("桌面 GUI", "能用，但 PyInstaller 要补不少 --hidden-import"),
    "PyQt6": ("桌面 GUI", "同上"),
    "PySide2": ("桌面 GUI", "同上"),
    "PySide6": ("桌面 GUI", "同上"),
    "wx": ("桌面 GUI", "能打，但要加 --collect-data"),
    "matplotlib": ("绘图", "要加 --collect-data=matplotlib，否则运行时报找不到数据"),
    "pandas": ("数据分析", "体积会很大（100 MB+），启动也慢"),
    "numpy": ("数值计算", "没问题，只是会让 exe 变大"),
    "scipy": ("科学计算", "和 numpy 一样，体积大"),
    "pygame": ("游戏库", "能打，但要确保资源文件路径用 resource_path"),
    "torch": ("深度学习", "体积爆炸（2 GB+），几乎不可能打成单文件"),
    "tensorflow": ("深度学习", "同上"),
    "playwright": ("浏览器自动化", "依赖外部浏览器二进制，要额外打包"),
    "selenium": ("浏览器自动化", "依赖外部驱动，要把 chromedriver 一起带上"),
    "PIL": ("图像处理", "Pillow 打包很成熟，基本没问题"),
    "Pillow": ("图像处理", "同上"),
}

# 标准库里比较「安全」的常用模块（扫到就忽略，免得报告太吵）
STDLIB = {
    "os", "sys", "re", "json", "time", "math", "random", "datetime", "pathlib",
    "threading", "queue", "collections", "itertools", "functools", "typing",
    "dataclasses", "enum", "logging", "traceback", "io", "base64", "hashlib",
    "struct", "copy", "glob", "tempfile", "uuid", "shutil", "string", "textwrap",
    "urllib", "http", "email", "html", "xml", "csv", "sqlite3", "pickle",
    "unittest", "abc", "contextlib", "weakref", "gc", "platform", "locale",
    "statistics", "decimal", "fractions", "operator", "bisect", "heapq",
    "argparse", "configparser", "getpass", "secrets", "zipfile", "tarfile",
}

_IMPORT_RE = re.compile(r"^\s*(?:from\s+([A-Za-z_][\w.]*)|import\s+([A-Za-z_][\w.]*(?:\s*,\s*[A-Za-z_][\w.]*)*))")


def _skip_dir(name):
    return name in {
        ".buildozer", "build", "dist", "__pycache__", ".git", ".venv", "venv",
        "env", "node_modules", "备份", "历史脚本", "APK输出", ".idea", ".vscode",
    }


def scan_imports(project_dir, max_files=300):
    """扫工程里的 import，返回 {顶层模块名: [出现过的文件...]}"""
    found = {}
    file_count = 0

    if not project_dir or not os.path.isdir(project_dir):
        return found, 0

    for root, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if not _skip_dir(d)]
        for fn in files:
            if not fn.endswith(".py"):
                continue
            file_count += 1
            if file_count > max_files:
                return found, file_count

            path = os.path.join(root, fn)
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        m = _IMPORT_RE.match(line)
                        if not m:
                            continue
                        chunk = m.group(1) or m.group(2) or ""
                        for part in chunk.split(","):
                            part = part.strip()
                            if not part:
                                continue
                            top = part.split(".")[0].split(" ")[0]
                            if not top or top.startswith("_"):
                                continue
                            found.setdefault(top, [])
                            rel = os.path.relpath(path, project_dir)
                            if rel not in found[top] and len(found[top]) < 5:
                                found[top].append(rel)
            except Exception:
                pass

    return found, file_count


def check(project_dir, target="android"):
    """
    体检。target 决定查哪张表：

        "android" —— 打 APK（tkinter / PyQt / pywin32 都是死路）
        "exe"     —— 打 Windows EXE（这些反而是好东西）

    返回：
        {
          "files": 扫描的 py 文件数,
          "fatal": [(模块, 说明, 建议, [文件...])],
          "warn":  [...],
          "ok":    [(模块, 说明)],
          "total": 第三方模块数,
          "target": 目标平台,
        }
    """
    imports, file_count = scan_imports(project_dir)

    打安卓 = (target != "exe")
    fatal, warn, ok = [], [], []

    for mod, files in sorted(imports.items()):
        if 打安卓:
            if mod in FATAL:
                why, fix = FATAL[mod]
                fatal.append((mod, why, fix, files))
                continue
            if mod in WARN:
                why, note = WARN[mod]
                warn.append((mod, why, note, files))
                continue
        else:
            if mod in FATAL_EXE:
                why, fix = FATAL_EXE[mod]
                fatal.append((mod, why, fix, files))
                continue
            if mod in WARN_EXE:
                why, note = WARN_EXE[mod]
                warn.append((mod, why, note, files))
                continue

        if mod in SAFE_EXTRA:
            ok.append((mod, SAFE_EXTRA[mod]))
        elif mod in STDLIB:
            continue
        else:
            ok.append((mod, "没在已知清单里，大概能装（自己确认一下）"))

    return {
        "files": file_count,
        "fatal": fatal,
        "warn": warn,
        "ok": ok,
        "total": len(fatal) + len(warn) + len(ok),
        "target": "android" if 打安卓 else "exe",
    }


def format_report(report):
    """把体检结果变成一段人能看懂的文字"""
    target = report.get("target", "android")
    平台名 = "Android" if target == "android" else "Windows"

    lines = []
    lines.append("=== 可迁移性体检（目标：%s）===" % 平台名)
    lines.append("扫描 %d 个 .py 文件，识别出 %d 个外部依赖"
                 % (report["files"], report["total"]))
    lines.append("")

    fatal = report["fatal"]
    warn = report["warn"]
    ok = report["ok"]

    if fatal:
        lines.append("🔴 致命 %d 个 —— %s 上基本没戏，必须改" % (len(fatal), 平台名))
        for mod, why, fix, files in fatal:
            lines.append("   %-18s %s" % (mod, why))
            lines.append("   %-18s → %s" % ("", fix))
            if files:
                lines.append("   %-18s 出现在：%s" % ("", "、".join(files[:3])))
            lines.append("")
    else:
        lines.append("🔴 致命：没有 ✅")
        lines.append("")

    if warn:
        lines.append("🟡 注意 %d 个 —— 能用，但要付出代价" % len(warn))
        for mod, why, note, files in warn:
            lines.append("   %-18s %s" % (mod, why))
            lines.append("   %-18s ⚠ %s" % ("", note))
            lines.append("")

    if ok:
        lines.append("🟢 没问题 %d 个" % len(ok))
        names = [m for m, _ in ok]
        lines.append("   " + "、".join(names[:15]) + ("…" if len(names) > 15 else ""))
        lines.append("")

    if not fatal and not warn:
        lines.append("结论：🎉 这个工程看起来可以放心迁 %s。" % 平台名)
    elif fatal:
        lines.append("结论：先解决 🔴 那几个，否则打包大概率白费功夫。")
    else:
        lines.append("结论：可以试，但 🟡 那几个要预留时间。")

    return "\n".join(lines)
