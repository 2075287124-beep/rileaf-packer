# -*- coding: utf-8 -*-
"""
打包器注册表 —— 多语言框架的基础
====================================================================
每个「语言 → 平台」组合是一个打包器（packer）。
主程序不关心具体怎么打包，只负责：

    1. 从语言下拉里选一个 packer
    2. 按 packer 的 env_checks 做体检
    3. 调 packer 的 build 干活
    4. 失败时把日志喂给 AI

加一种新语言 = 在 PACKERS 里加一条 + 实现它的 build。
不用改主界面。

状态说明：
    ready    : 能用
    wip      : 写得差不多了，但不保证
    planned  : 规划中，界面上显示但点不了
"""

# ============================================================
#  打包器清单
# ============================================================
PACKERS = [
    {
        "id": "python_android",
        "label": "Python (Kivy) → Android APK",
        "lang": "Python",
        "target": "APK",
        "status": "ready",
        "desc": "通过 WSL + buildozer + python-for-android 打出 APK。"
                "本工具的招牌功能，已填平 20+ 个国内特有的坑。",
        "env_note": "需要 WSL2 + Ubuntu",
    },
    {
        "id": "python_exe",
        "label": "Python → Windows EXE",
        "lang": "Python",
        "target": "EXE",
        "status": "planned",
        "desc": "计划用 PyInstaller 打包成本地 exe，同时出单文件版和目录版。"
                "（还没实现，界面会显示但点不了）",
        "env_note": "只要 Windows + Python",
    },
    {
        "id": "js_exe",
        "label": "JavaScript → Windows EXE",
        "lang": "JavaScript",
        "target": "EXE",
        "status": "planned",
        "desc": "Electron 或 Tauri 打包。Tauri 体积小但需要 Rust 工具链，"
                "Electron 简单但包大。",
        "env_note": "需要 Node.js（Tauri 还要 Rust）",
    },
    {
        "id": "js_android",
        "label": "JavaScript → Android APK",
        "lang": "JavaScript",
        "target": "APK",
        "status": "planned",
        "desc": "Capacitor 打包。本质是把网页塞进一个 WebView 壳里。",
        "env_note": "需要 Node.js + Android SDK",
    },
    {
        "id": "java_exe",
        "label": "Java → Windows EXE",
        "lang": "Java",
        "target": "EXE",
        "status": "planned",
        "desc": "jpackage 打自带运行时的安装包，用户不用另装 JDK。",
        "env_note": "需要 JDK 17+",
    },
    {
        "id": "java_apk",
        "label": "Java / Kotlin → Android APK",
        "lang": "Java",
        "target": "APK",
        "status": "planned",
        "desc": "Gradle 打包，走官方 Android 工具链。",
        "env_note": "需要 JDK + Android SDK",
    },
    {
        "id": "cs_exe",
        "label": "C# → Windows EXE",
        "lang": "C#",
        "target": "EXE",
        "status": "planned",
        "desc": "dotnet publish 自包含发布，用户不用装 .NET 运行时。",
        "env_note": "需要 .NET SDK 6+",
    },
    {
        "id": "cs_apk",
        "label": "C# → Android APK",
        "lang": "C#",
        "target": "APK",
        "status": "planned",
        "desc": "MAUI 或 Unity。两者都是重量级，工具链跟前面的完全不同。",
        "env_note": "需要 .NET SDK + MAUI workload 或 Unity",
    },
]


def all_packers():
    return list(PACKERS)


def get(packer_id):
    for p in PACKERS:
        if p["id"] == packer_id:
            return p
    return None


def ready_packers():
    return [p for p in PACKERS if p["status"] == "ready"]


def by_language():
    """按语言分组，给界面做二级菜单用"""
    out = {}
    for p in PACKERS:
        out.setdefault(p["lang"], []).append(p)
    return out


def label_of(packer_id):
    p = get(packer_id)
    return p["label"] if p else packer_id


def progress_summary():
    """给「关于」页面显示的支持程度"""
    ready = len([p for p in PACKERS if p["status"] == "ready"])
    wip = len([p for p in PACKERS if p["status"] == "wip"])
    total = len(PACKERS)
    return ready, wip, total
