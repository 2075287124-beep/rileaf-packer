# -*- coding: utf-8 -*-
"""模拟 frozen（打包成 exe）环境，验证路径解析是否正确。

不需要真的运行 exe —— 直接伪造 sys.frozen / sys.executable，
再加载 GUI 模块，检查它算出来的路径对不对。

用法: python _test_frozen.py
"""
import importlib.util
import os
import sys

HERE_REAL = os.path.dirname(os.path.abspath(__file__))

# ---- 伪造 PyInstaller 运行环境 -------------------------------------------
sys.frozen = True                                              # noqa: B010
sys.executable = os.path.join(HERE_REAL, "dist", "川叶打包助手.exe")
sys._MEIPASS = os.path.join(os.path.expanduser("~"), "AppData", "Local",
                            "Temp", "_MEI123456")   # noqa: SLF001

# ---- 加载 GUI 模块（顶层只定义常量和类，不会启动窗口）--------------------
spec = importlib.util.spec_from_file_location(
    "gui_mod", os.path.join(HERE_REAL, "川叶打包助手.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# ---- 期望值 ---------------------------------------------------------------
expect_base = os.path.join(HERE_REAL, "dist")
expect_here = HERE_REAL
expect_proj = os.path.join(os.path.dirname(HERE_REAL), "川叶视频模块")

# ---- 报告 -----------------------------------------------------------------
print("=" * 60)
print("模拟环境：exe 在 dist\\ 里（PyInstaller onefile）")
print("=" * 60)
print(f"  sys.frozen      : {getattr(sys, 'frozen', False)}")
print(f"  sys.executable  : {sys.executable}")
print()
print(f"  BASE_DIR        : {mod.BASE_DIR}")
print(f"  期望            : {expect_base}")
print(f"  HERE (脚本目录)  : {mod.HERE}")
print(f"  期望            : {expect_here}")
print(f"  HOST_BUILD_DIR  : {mod.HOST_BUILD_DIR}")
print(f"  期望            : {expect_proj}")
print(f"  APK_OUT         : {mod.APK_OUT}")
print()

checks = [
    ("BASE_DIR 指向 exe 所在目录", mod.BASE_DIR == expect_base),
    ("HERE 向上找到了 _wsl_*.sh", mod.HERE == expect_here),
    ("HOST_BUILD_DIR 指向川叶视频模块", mod.HOST_BUILD_DIR == expect_proj),
    ("HERE 下确实有 _wsl_check.sh",
     os.path.exists(os.path.join(mod.HERE, "_wsl_check.sh"))),
    ("HOST_BUILD_DIR 下确实有 main.py",
     os.path.exists(os.path.join(mod.HOST_BUILD_DIR, "main.py"))),
    ("HOST_BUILD_DIR 下确实有 buildozer.spec",
     os.path.exists(os.path.join(mod.HOST_BUILD_DIR, "buildozer.spec"))),
]

print("=" * 60)
print("检查项")
print("=" * 60)
all_ok = True
for label, ok in checks:
    print(f"  {'✅' if ok else '❌'} {label}")
    all_ok = all_ok and ok

print()
print("结论:", "✅ 全部通过 —— exe 能找到脚本和工程" if all_ok else "❌ 有失败项")
sys.exit(0 if all_ok else 1)
