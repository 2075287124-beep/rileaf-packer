#!/bin/bash
# 复制 APK 到工作区 + 验证关键内容
set +e

SRC=/root/chuanye_build/bin
# 目标目录可以用第 1 个参数指定（GUI 会传「当前工程\APK输出」）
DST="${1:-/mnt/d/代码/python/agent工作区/川叶视频模块/APK输出}"
APK=$(ls "$SRC"/*.apk 2>/dev/null | head -1)

echo "=========================================="
echo "1) APK 文件"
echo "=========================================="
ls -lh "$SRC"/*.apk 2>/dev/null | sed 's/^/  /'

echo
echo "=========================================="
echo "2) 复制到工作区"
echo "=========================================="
mkdir -p "$DST"
if [ -n "$APK" ]; then
  cp -f "$APK" "$DST/" && echo "  ✅ 已复制到: $DST"
  ls -lh "$DST/" | sed 's/^/  /'
else
  echo "  ❌ 没找到 APK"
  exit 1
fi

echo
echo "=========================================="
echo "3) 验证 APK 内容（关键！）"
echo "=========================================="
python3 - "$APK" <<'PYEOF'
import sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
names = z.namelist()
print(f"  APK 内文件总数: {len(names)}")

# 关键检查
checks = {
    "ffmpeg-bundle (内置ffmpeg，最初的目标!)": [
        n for n in names if "ffmpeg-bundle" in n or "ffmpeg_bundle" in n
    ],
    "assets 目录": [n for n in names if n.startswith("assets/")][:8],
    "Python 标准库": [n for n in names if "python3.14" in n or "stdlib" in n][:3],
    "Kivy": [n for n in names if "kivy" in n.lower()][:3],
    "yt-dlp": [n for n in names if "yt_dlp" in n or "yt-dlp" in n][:3],
    "requests": [n for n in names if "requests" in n][:3],
    "android.jar/classes": [n for n in names if n.endswith("classes.dex")],
    "FileProvider 配置": [n for n in names if "file_paths" in n or "xml" in n.lower()][:5],
}

for label, items in checks.items():
    if items:
        print(f"  ✅ {label}: {len(items)} 项")
        for it in items[:4]:
            print(f"       {it}")
    else:
        print(f"  ❌ {label}: 未找到")

# 特别强调 ffmpeg-bundle
ff = [n for n in names if "ffmpeg" in n.lower()]
print()
if ff:
    print("  🎯 ffmpeg 相关文件:")
    for n in ff[:10]:
        info = z.getinfo(n)
        print(f"       {n}  ({info.file_size/1024/1024:.2f} MB)")
else:
    print("  ⚠️ APK 里没有 ffmpeg —— 内置 ffmpeg 没打进去！")
PYEOF

echo
echo "=========================================="
echo "4) APK 基本信息"
echo "=========================================="
ls -lh "$APK" | awk '{print "  大小: " $5}' | sed 's/^/  /'
python3 -c "
import zipfile
z = zipfile.ZipFile('$APK')
print('  压缩包注释:', z.comment[:50] if z.comment else '(无)')
" 2>/dev/null
