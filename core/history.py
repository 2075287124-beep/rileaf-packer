# -*- coding: utf-8 -*-
"""
打包记录 —— 每次打包存一条，方便回溯
====================================================================
存在 `~/.chuanye-packer/history.json`，最多保留 200 条。

每条长这样：

    {
      "time": "2026-11-28 15:40:12",
      "kind": "EXE" / "APK",
      "project": "D:\\code\\myapp",
      "ok": true,
      "mode": "单文件",
      "output": "D:\\code\\myapp\\EXE输出\\main.exe",
      "size_mb": 12.34,
      "icon": "icon.ico",
      "entry": "main.py",
      "note": ""            # 失败时的原因
    }

设计原则：**记录失败比记录成功更有用** ——
成功了你不需要查，失败了才想回忆「上次是怎么错的」。
"""

import json
import os
import time

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".chuanye-packer")
HISTORY_PATH = os.path.join(CONFIG_DIR, "history.json")
MAX_ENTRIES = 200


def load():
    """读历史，返回 list（出任何问题都返回空列表，绝不抛异常）"""
    try:
        with open(HISTORY_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save(entries):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(HISTORY_PATH, "w", encoding="utf-8") as f:
            json.dump(entries[:MAX_ENTRIES], f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def add(entry):
    """
    加一条记录。会自动补上时间。
    entry 里缺什么字段都行，界面上会显示成「—」。
    """
    entries = load()

    record = dict(entry)
    record.setdefault("time", time.strftime("%Y-%m-%d %H:%M:%S"))

    entries.insert(0, record)          # 最新的在最前面
    save(entries)
    return record


def clear():
    """清空历史"""
    return save([])


def stats():
    """给界面显示一句统计"""
    entries = load()
    if not entries:
        return "还没有打包记录"

    成功 = sum(1 for e in entries if e.get("ok"))
    失败 = len(entries) - 成功
    return "共 %d 次：成功 %d · 失败 %d" % (len(entries), 成功, 失败)


def summarize(entry):
    """把一条记录变成一行文字（给列表框用）"""
    时间 = entry.get("time", "—")
    类型 = entry.get("kind", "?")
    状态 = "✅" if entry.get("ok") else "❌"

    产物 = entry.get("output") or entry.get("note") or ""
    if 产物:
        产物 = os.path.basename(str(产物).rstrip("\\/")) or 产物

    模式 = entry.get("mode", "")
    大小 = entry.get("size_mb")
    尾巴 = []
    if 模式:
        尾巴.append(str(模式))
    if 大小:
        尾巴.append("%.1f MB" % float(大小))

    行 = "%s %s %-3s  %s" % (状态, 时间, 类型, 产物)
    if 尾巴:
        行 += "  （%s）" % " / ".join(尾巴)
    return 行
