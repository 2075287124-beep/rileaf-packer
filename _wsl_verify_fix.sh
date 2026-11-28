#!/bin/bash
# ============================================================================
# 验证修复方案：调用 yt-dlp 之前先把 sys.stdout/stderr 换成可写对象
# ============================================================================
set +e
python3 - <<'PY'
import sys
import io

def out(m):
    sys.__stderr__.write(m + "\n")      # 用原始 stderr，避免被污染

import yt_dlp
out(f"yt-dlp 版本: {yt_dlp.version.__version__}")

# ---------------------------------------------------------------- 场景 1
old_out, old_err = sys.stdout, sys.stderr
sys.stdout = "我是被换掉的 stdout"
sys.stderr = "我是被换掉的 stderr"
out("")
out("【场景 1】不修复，直接调用")
try:
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
        ydl.to_screen("test")
    out("  （居然没报错？）")
except Exception as e:
    out(f"  ❌ {type(e).__name__}: {e}")

# ---------------------------------------------------------------- 场景 2
sys.stdout = "我是被换掉的 stdout"
sys.stderr = "我是被换掉的 stderr"
out("")
out("【场景 2】调用前先修好 stdout/stderr")
fixed = []
for name in ("stdout", "stderr"):
    cur = getattr(sys, name, None)
    if cur is None or not hasattr(cur, "write"):
        setattr(sys, name, io.StringIO())
        fixed.append(name)
out(f"  已修复: {fixed}")
try:
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
        ydl.to_screen("test")
    out("  ✅ 没有再抛 write 错误")
except Exception as e:
    out(f"  ❌ 仍然失败: {type(e).__name__}: {e}")

# ---------------------------------------------------------------- 场景 3
sys.stdout, sys.stderr = old_out, old_err
out("")
out("【场景 3】连 logger 一起接管（让 yt-dlp 的日志进 App 日志区）")
class YdlLogger:
    def __init__(self, sink):
        self.sink = sink
    def debug(self, msg):
        if not msg.startswith("[debug] "):
            self.sink(msg)
    def info(self, msg):    self.sink(msg)
    def warning(self, msg): self.sink("[warn] " + msg)
    def error(self, msg):   self.sink("[err] " + msg)

collected = []
for name in ("stdout", "stderr"):
    if not hasattr(getattr(sys, name, None), "write"):
        setattr(sys, name, io.StringIO())
try:
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True,
                           "logger": YdlLogger(collected.append)}) as ydl:
        ydl.to_screen("这条会进 sink")
    out(f"  ✅ logger 生效，sink 收到 {len(collected)} 条")
    for c in collected[:3]:
        out(f"     · {c[:70]}")
except Exception as e:
    out(f"  ❌ {type(e).__name__}: {e}")
PY
echo
echo "✅ 验证完成"
