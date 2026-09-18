# -*- coding: utf-8 -*-
"""算 Gradle wrapper 的 hash 目录名。

🔑 2026-09-18 破解过程（小鲸）：
   一开始按网上流传的 "MD5 → base36" 算，怎么都对不上
   （算出 10utluxaxniiv4wxiphsi49nj，实际是 h9bud5ffjflfoe91ghcb596uv）。
   后来反编译 gradle-wrapper.jar 里的 PathAssembler.class：
       javap -p -c PathAssembler.class
   字节码露出真相：
       28: bipush        32                        ← 基数是 32！
       30: invokevirtual BigInteger.toString:(I)   ← toString(32)
   所以是 **MD5 → base32**，不是 base36。
   （铁证：base36 的结果里出现了 'x'，而 base32 的字符集只到 'v'）

同时验证了另一条更省事的路子：
   把 gradle-wrapper.properties 的 distributionUrl 改成
       distributionUrl=file\\:/path/to/gradle-8.14.3-all.zip
   Gradle 会自己算 hash、自己解压、自己标记 .ok —— 完全不用我们操心目录名。

用法:
    python tools_gradle_hash.py
    python tools_gradle_hash.py <url> [<url> ...]
"""
import hashlib
import sys

# base32 字符集：0-9 然后 a-v（共 32 个）
DIGITS = "0123456789abcdefghijklmnopqrstuv"
BASE = 32

# 自检用的已知真值（2026-09-18 从真实环境取到）
KNOWN = {
    "https://services.gradle.org/distributions/gradle-8.14.3-all.zip":
        "h9bud5ffjflfoe91ghcb596uv",
    "file:/tmp/gradle-8.14.3-all.zip":
        "6nag11o4vmi6r2lnnki6r2k8tb",
}


def gradle_hash(url: str) -> str:
    """等价于 Java: new BigInteger(1, md5(url)).toString(32)"""
    n = int.from_bytes(hashlib.md5(url.encode("utf-8")).digest(), "big")
    if n == 0:
        return "0"
    out = ""
    while n:
        n, r = divmod(n, BASE)
        out = DIGITS[r] + out
    return out


def _selftest() -> bool:
    print("=" * 66)
    print("自检：跟真实环境里量到的目录名对比")
    print("=" * 66)
    ok = True
    for url, expect in KNOWN.items():
        got = gradle_hash(url)
        good = got == expect
        ok = ok and good
        print(f"  {'✅' if good else '❌'} {got}")
        print(f"      期望 {expect}")
        print(f"      输入 {url}")
    print()
    print("结论:", "✅ 算法正确" if ok else "❌ 算法不对")
    return ok


if __name__ == "__main__":
    urls = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not urls or "--selftest" in sys.argv:
        ok = _selftest()
        if not urls:
            sys.exit(0 if ok else 1)
        print()
    for u in urls:
        print(f"{gradle_hash(u)}   <-  {u}")
