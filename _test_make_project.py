# -*- coding: utf-8 -*-
"""验证「散装文件 → 自动建工程夹 → 生成 buildozer.spec」这条新链路。

不需要 WSL，也不需要打包，纯本地文件操作验证。
用法: python _test_make_project.py
"""
import importlib.util
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

# 加载 GUI 模块（顶层只定义常量和类，不会启动窗口）
spec = importlib.util.spec_from_file_location(
    "gui_mod", os.path.join(HERE, "川叶打包助手.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# 注意：不要用 tempfile.mkdtemp —— 它把目录权限设成「仅所有者」，
# 在本机沙箱下后续写入会被拒。用 os.makedirs 就没这问题。
tmp = os.path.join(HERE, "_test_tmp")
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp)
print("临时目录:", tmp)

# ---- 造几个「散装文件」----------------------------------------------------
files = {
    "我的小工具.py": (
        "import kivy\n"
        "import requests\n"
        "from bs4 import BeautifulSoup\n"
        "import json, os, re\n"
        "import yt_dlp\n"
        "from PIL import Image\n"
    ),
    "工具函数.py": "import time\nimport threading\n",
    "说明.txt": "hello world",
}
for name, body in files.items():
    with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
        f.write(body)

logs = []
proj = mod.make_project_from_files(
    [os.path.join(tmp, n) for n in files],
    log=lambda m, tag=None: logs.append(str(m)),
    ask_name=None,        # 不弹窗 → 用默认名（第一个文件的文件名）
    ask_entry=None)

print()
print("=" * 62)
print("处理日志")
print("=" * 62)
for line in logs:
    print("  " + line)

print()
print("=" * 62)
print("结果检查")
print("=" * 62)

checks = []
if proj:
    print("  工程目录 :", proj)
    print("  目录内容 :", sorted(os.listdir(proj)))
    print()
    checks.append(("建出了工程目录", os.path.isdir(proj)))
    checks.append(("名字是「<原名>_APK工程」",
                   os.path.basename(proj) == "我的小工具_APK工程"))
    checks.append(("三个文件都复制过去了",
                   all(os.path.exists(os.path.join(proj, n)) for n in files)))
    checks.append(("生成了 buildozer.spec",
                   os.path.exists(os.path.join(proj, "buildozer.spec"))))
    checks.append(("生成了 main.py 入口",
                   os.path.exists(os.path.join(proj, "main.py"))))

    sp = os.path.join(proj, "buildozer.spec")
    if os.path.exists(sp):
        with open(sp, encoding="utf-8") as f:
            txt = f.read()
        print("  ---- spec 关键行 ----")
        for line in txt.splitlines():
            if line.split("=")[0].strip() in (
                    "title", "package.name", "requirements",
                    "android.api", "version", "android.arch"):
                print("    " + line)
        print()
        checks.append(("推断出 requests", "requests" in txt))
        checks.append(("推断出 bs4", "bs4" in txt))
        checks.append(("推断出 yt-dlp", "yt-dlp" in txt))
        checks.append(("推断出 pillow (from PIL)", "pillow" in txt))
        req_line = [l for l in txt.splitlines()
                    if l.startswith("requirements")][0]
        pkgs = [p.strip() for p in req_line.split("=", 1)[1].split(",")]
        bad = [m for m in ("os", "json", "re", "time", "threading", "sys")
               if m in pkgs]
        checks.append((f"标准库没被误写成依赖（{req_line.split('=')[1].strip()}）",
                       not bad))
        pkg_line = [l for l in txt.splitlines() if l.startswith("package.name")][0]
        checks.append((f"package.name 是合法 ASCII（{pkg_line.split('=')[1].strip()}）",
                       all(ord(c) < 128 for c in pkg_line)))

    # 情况 1 也要测：只拖一个文件夹
    print("  ---- 再测「只拖一个文件夹」----")
    solo = os.path.join(tmp, "solo")
    os.makedirs(solo, exist_ok=True)
    with open(os.path.join(solo, "main.py"), "w", encoding="utf-8") as f:
        f.write("import kivy\nimport requests\n")
    p2 = mod.make_project_from_files([solo], log=lambda m, tag=None: None)
    checks.append(("单文件夹直接当工程用（不套娃）", p2 == solo))
    checks.append(("单文件夹也补上了 spec",
                   os.path.exists(os.path.join(solo, "buildozer.spec"))))
else:
    checks.append(("返回了工程目录", False))

print()
allok = True
for label, ok in checks:
    print(f"  {'✅' if ok else '❌'} {label}")
    allok = allok and ok

shutil.rmtree(tmp, ignore_errors=True)
print()
print("结论:", "✅ 全部通过" if allok else "❌ 有失败项")
sys.exit(0 if allok else 1)
