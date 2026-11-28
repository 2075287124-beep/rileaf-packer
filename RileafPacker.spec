# -*- mode: python ; coding: utf-8 -*-
"""
瑞莉芙打包 (Rileaf Packer) —— PyInstaller 打包配置
====================================================================
和 PyInstaller 自动生成的 spec 有三处不同：

  1. **把项目里那 20 个 _wsl_*.sh 一起塞进 exe**（放到 _scripts 目录），
     这样 exe 单独拷到别的电脑也能用，不需要旁边放一堆脚本。
     代码里的 `_find_script_dir()` 会优先去 sys._MEIPASS/_scripts 找。

  2. 显式声明 core.* 模块（正常情况下会被自动分析到，这里写一遍保险）。

  3. upx=False —— 没装 UPX，开着只会刷警告。

打包命令：
    python -m PyInstaller RileafPacker.spec --noconfirm --clean

产物：
    dist/RileafPacker.exe
"""

import glob

# _wsl_*.sh 全部打进 exe 的 _scripts 目录
脚本们 = [(f, "_scripts") for f in glob.glob("_wsl_*.sh")]

a = Analysis(
    ['川叶打包助手.py'],
    pathex=[],
    binaries=[],
    datas=脚本们,
    hiddenimports=[
        'core',
        'core.ai_client',
        'core.migrate_check',
        'core.history',
        'core.registry',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='RileafPacker',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,                  # 打包正式版：不显示黑窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
