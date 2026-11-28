#!/bin/bash
# ============================================================================
# 复现 B 站下载失败：'str' object has no attribute 'write'
# ============================================================================
set +e

echo "========================================================"
echo "1) yt-dlp 现状"
echo "========================================================"
if ! python3 -c "import yt_dlp" 2>/dev/null; then
  echo "  没装，正在装（清华镜像）…"
  pip3 install -q yt-dlp 2>&1 | tail -3
fi
python3 -c "import yt_dlp; print('  yt-dlp 版本:', yt_dlp.version.__version__)" 2>&1 | head -2
PY=$(python3 -c "import yt_dlp,os;print(os.path.dirname(yt_dlp.__file__))" 2>/dev/null)
echo "  源码目录: $PY"

echo
echo "========================================================"
echo "2) 试解析川叶那个链接（只解析不下载）"
echo "========================================================"
python3 - <<'PY'
import yt_dlp
url = "https://b23.tv/4jDyvAP"
opts = {"quiet": True, "no_warnings": True, "skip_download": True}
try:
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
        print("  ✅ 解析成功")
        print("  标题:", info.get("title"))
        print("  时长:", info.get("duration"), "秒")
        fmts = info.get("formats") or []
        print(f"  格式总数: {len(fmts)}")
        print("  --- 最后 10 个格式 ---")
        for f in fmts[-10:]:
            print(f"    id={str(f.get('format_id')):>8}  v={str(f.get('vcodec'))[:12]:<12} "
                  f"a={str(f.get('acodec'))[:12]:<12} ext={f.get('ext')}")
        # 看看有没有音视频合一的
        muxed = [f for f in fmts if f.get('vcodec') not in (None, 'none')
                 and f.get('acodec') not in (None, 'none')]
        print(f"  🎯 音视频已合流的格式数: {len(muxed)}")
except Exception as e:
    print("  ❌ 解析失败:", type(e).__name__, str(e)[:300])
PY

echo
echo "========================================================"
echo "3) 找那个报错的确切来源（grep yt-dlp 源码）"
echo "========================================================"
if [ -n "$PY" ]; then
  echo "--- A. YoutubeDL.py 里和 stdout/stderr 有关的 ---"
  grep -n "stdout\b\|stderr\b\|_out_files\|def _default_logger" "$PY/YoutubeDL.py" 2>/dev/null | head -20 | sed 's/^/    /'

  echo
  echo "--- B. 哪里会出现 .write( 调用（挑可疑的）---"
  grep -rn "\.write(" "$PY/YoutubeDL.py" "$PY/downloader/common.py" 2>/dev/null | head -15 | sed 's/^/    /'
fi

echo
echo "========================================================"
echo "4) 验证「sys.stdout 被换成 str」这个猜想"
echo "========================================================"
echo "  在正常 Linux 上 stdout 类型:"
python3 -c "import sys; print('    sys.stdout =', type(sys.stdout))"
echo "  模拟 stdout 变成 str 时，YoutubeDL 会怎样:"
python3 - <<'PY'
import sys, io
real = sys.stdout
try:
    sys.stdout = "这是一个字符串"      # 模拟 Android 上的异常状态
    import yt_dlp
    with yt_dlp.YoutubeDL({"quiet": False, "no_warnings": True}) as ydl:
        ydl.to_screen("hello")
except Exception as e:
    print(f"    → {type(e).__name__}: {e}")
finally:
    sys.stdout = real
PY

echo
echo "✅ 完成"
