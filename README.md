# 🐋 川叶打包助手 · Chuanye Packer

**把 Python (Kivy) 工程打包成 Android APK** —— Windows 上双击就能用，**全走国内镜像，不需要 VPN**。

<p align="center">
  <code>Python 3</code> · <code>tkinter</code> · <code>WSL2</code> · <code>buildozer</code> · <code>零第三方依赖</code>
</p>

---

## 😩 它解决什么问题

用 Python 写个安卓 App 不难，**打包成 APK 才是地狱**。

尤其在国内，你会依次撞上这些：

| 坑 | 症状 |
|---|---|
| `dl.google.com` 连不上 | NDK / SDK / platform-tools **一个都下不来**，卡在第一步 |
| NDK 有 500 MB | 手动找镜像、对版本号、解压到那个神秘的 `.buildozer` 目录 |
| Gradle 的目录名是 hash | `~/.gradle/wrapper/dists/gradle-8.14.3-all/???/` —— **猜不出来** |
| `aapt2 daemon startup failed` | 报一屏 Java 异常，真因是模板里写了 `-Xmx512m` |
| `BuildDependencyInstallError` | python-for-android 内部的 pip 版本串味了 |
| buildozer `IndexError` | 拿不到远端清单时 `sorted([])[-1]` 直接炸 |
| 国内 pip / apt 慢 | 不换镜像要下到天亮 |

这个工具把**上面全部**变成了自动化，并且**全部走国内镜像**。

> 它不是在 buildozer 之外另造轮子 —— 而是把「WSL + buildozer 这套地狱流程」
> 包成一个**双击就能用的窗口**，并且把国内特有的坑一个个填平。

---

## ✨ 特色

- 🖱️ **拖拽即用** —— 把文件夹或散装 `.py` 直接拖进窗口
  （用 Win32 `WM_DROPFILES` 实现，**纯 ctypes 零依赖**，打包成 exe 也不用带 tcl 库）
- 📦 **散装文件一键变工程** —— 拖进来几个 `.py`，它会自动：
  在旁边建「`<名字>_APK工程`」→ 复制文件 → **扫 import 推断 `requirements`**
  → 生成 `buildozer.spec` → 没有 `main.py` 就补一个
- 🇨🇳 **全走国内镜像** —— 清华(apt/pip) + 腾讯(Android SDK/NDK/Gradle) + 阿里(Maven)
- 🔁 **幂等** —— 「一键搭建环境」重复点多少遍都安全，装好的自动跳过
- 🩺 **两种体检模式** —— `--check` 只检查（**绝不改动任何东西**）/ `--force` 强制重装
- 🧰 **20+ 个真实踩坑全部自动补好** —— 见 [docs/踩坑记录.md](docs/踩坑记录.md)

---

## 🚀 快速开始

### 第 0 步：准备 WSL + Ubuntu（只需要做一次）

Windows 上以**管理员身份**打开 PowerShell：

```powershell
wsl --install -d Ubuntu
```

装完**重启一次**，然后打开 Ubuntu 设置用户名密码。

> ⚠️ 这一步没法自动化 —— 它需要管理员权限和重启，是微软的限制。
> 后面的所有事情都由本工具包办。

### 第 1 步：拿到工具

从 [Releases](../../releases) 下载 `川叶打包助手.exe`，双击。

### 第 2 步：一键搭建环境

点「**② 一键搭建环境**」。

首次会下载约 1 GB（Android SDK + NDK + Gradle），视网速 **十几分钟到半小时**。
全部走国内镜像，**不需要 VPN**。已经装好的会自动跳过。

想先看看缺什么，可以在命令行体检（只读，不改任何东西）：

```powershell
wsl -d Ubuntu -e bash "/mnt/d/<你的路径>/_wsl_env_all.sh" --check
```

### 第 3 步：选工程 → 打包

- 点「**📂 选择工程**」，或者直接把工程文件夹**拖进窗口**
- 点「**④ 开始打包**」，日志会实时滚动
- 打包成功后点「**取回 APK**」，APK 会复制到 `<工程>\APK输出\`

---

## 🖥️ 界面上的按钮

| 按钮 | 作用 |
|---|---|
| 📂 选择工程 | 切换要打包的工程目录（也可以直接拖进来） |
| ① 检测环境 | 12 项体检，一眼看出缺什么（✓ 正常 / ✗ 致命 / ! 警告） |
| ② 一键搭建环境 | 六步装齐：apt → pip → SDK → NDK → Gradle → 补丁 |
| ③ 准备 NDK | 只补 NDK（约 500 MB） |
| ④ 开始打包 | 后台跑 buildozer，日志实时显示 + 自动抓错误高亮 |
| 停止 | 终止构建 |
| 取回 APK | 从 WSL 复制 APK 回 Windows |
| 打开输出目录 | 打开 `<工程>\APK输出\` |

---

## 🤖 AI 助手（本地模型，不联网）

打包报错经常一眼看不懂。这里接了**本地大模型**，帮你把日志翻译成人话。

**完全本地运行** —— 所有请求都发到 `127.0.0.1`，代码里没有任何外部 API。

### 先决条件

需要一个 OpenAI 兼容接口的本地模型服务，例如
[llama.cpp](https://github.com/ggml-org/llama.cpp) 的 `llama-server`：

```bash
llama-server.exe -m <模型.gguf> -ngl 99 -c 8192 --port 1234 --host 127.0.0.1
```

启动后点「⚙️ 模型」→「测试连接」确认能通。

### 四个按钮

| 按钮 | 做什么 |
|---|---|
| **🔍 诊断打包错误** | 把日志最后 500 行喂给模型，问三件事：成功了吗？**根本原因**是什么？怎么修？ |
| **📝 AI 写 spec** | 扫工程里的 `.py` / `.kv`，提取第三方 import（自动剔除标准库），让模型生成 `buildozer.spec` |
| **🧠 解释这个工程** | 读源码，回答：这工程干什么的？打包最容易出问题的地方？哪些坑会让 APK 一跑就崩？ |
| **⚙️ 模型** | 改服务地址 / 模型名，带「测试连接」 |

### 小贴士

- **8B 够快但会偶尔复读，14B 以上质量明显更好** —— 工具里已做重复折叠，复读不会刷屏
- AI 调用走后台线程，**不会卡住界面**
- 模型服务没起来会明确提示，不会崩
- 传过去的日志是**压缩后的**（只取最后 500 行），不会把几万行全塞进去

### 为什么不接云端 API

- **不用花钱**，也不用配 key
- **日志里可能有你的路径和工程信息**，留在本地更放心
- 断网也能用

---

## 🔧 它是怎么工作的

```
┌──────────────────────────────────────────┐
│  tkinter GUI（Windows 侧）                │  ← 界面、日志、状态灯、拖拽
├──────────────────────────────────────────┤
│  subprocess 桥接： wsl -d Ubuntu -e bash  │  ← 传列表不拼字符串，绕开引号地狱
├──────────────────────────────────────────┤
│  _wsl_*.sh 脚本 + buildozer（WSL 侧）      │  ← 真正干活的地方
└──────────────────────────────────────────┘
```

GUI **自己不打包**，它只是把 WSL 里那套命令行流程包成一个窗口，
并且负责：找到工程 → 同步进 WSL → 盯日志 → 判断成功 → 取回 APK。

### `_wsl_env_all.sh` 干了什么（六步）

| # | 做什么 | 走哪个镜像 |
|---|---|---|
| 1 | apt 源 + 编译依赖 + JDK 17 | 清华（按 `VERSION_CODENAME` **动态生成**，不写死版本） |
| 2 | pip 源 + `buildozer` / `cython` | 清华 |
| 3 | Android SDK（`platform-34` / `build-tools 35` / `platform-tools` / `cmdline-tools`） | **腾讯** |
| 4 | Android NDK r25b | 腾讯 |
| 5 | Gradle 8.14.3（含**按算法算好 hash 目录名**放对位置） | 腾讯 / 阿里 |
| 6 | 补丁：buildozer 兜底 · gradle 内存 · Maven 阿里镜像 · p4a | — |

```bash
bash _wsl_env_all.sh --check    # 只体检，绝不改动
bash _wsl_env_all.sh            # 缺啥装啥（幂等）
bash _wsl_env_all.sh --force    # 已装的也重装
```

---

## 🔑 关于 Gradle 那个 hash（技术细节）

Gradle wrapper 会把发行版放在 `~/.gradle/wrapper/dists/<版本>/<hash>/`，
而这个 `<hash>` **网上流传的算法是错的**：

```java
// ❌ 网上说的：MD5 → base36  —— 算出来对不上
// ✅ 真相（反编译 gradle-wrapper.jar 得到）：
MessageDigest md = MessageDigest.getInstance("MD5");
md.update(url.getBytes());
return new BigInteger(1, md.digest()).toString(32);   // ← 是 32，不是 36！
```

字节码证据：

```
$ javap -p -c PathAssembler.class
   28: bipush        32                        ← 基数是 32
   30: invokevirtual BigInteger.toString:(I)   ← toString(32)
```

铁证：按 base36 算出来的结果里会出现字母 `x`，而 base32 的字符集（`0-9a-v`）**根本到不了** `v` 之后。

```
输入  https://services.gradle.org/distributions/gradle-8.14.3-all.zip
结果  h9bud5ffjflfoe91ghcb596uv      ✅ 与真实目录名完全吻合
```

工具在 [`tools/gradle_hash.py`](tools/gradle_hash.py)，带自检：

```bash
python tools/gradle_hash.py            # 跑自检
python tools/gradle_hash.py <url>      # 算任意 URL
```

> 💡 还验证了另一条更省事的路子：把 `distributionUrl` 改成
> `distributionUrl=file\:/path/to/gradle-8.14.3-all.zip`，
> Gradle 会**自己**算 hash、自己解压、自己打 `.ok` 标记 —— 目录名都不用管。

---

## 📦 国内镜像实测结论

> **腾讯 `https://mirrors.cloud.tencent.com/AndroidSDK/` 是
> `dl.google.com/android/repository/` 的完整镜像，文件名一模一样。**

| 资源 | 实测可用 |
|---|---|
| apt | 清华 / 阿里 / 中科大 ✅ |
| PyPI | 清华 / 阿里 ✅ |
| commandlinetools | **腾讯 ✅** + 官方 |
| NDK r25b | **腾讯 ✅** + 官方 |
| Gradle | 腾讯 / 阿里 / 官方 ✅ |
| SDK 组件 zip | **腾讯 ✅** + 官方 |
| Maven | 阿里 `public` + `google` ✅ |

⚠️ 实测踩掉的坑（供后来人参考）：

- **华为镜像的 Android 仓库是旧的**（只有 build-tools r20 以下），别用
- 清华、阿里的 Android 仓库**没有**新组件（404）
- **`platform-34` 的真实文件名是 `platform-34-ext7_r03.zip`**，不是 `platform-34_r03.zip`
  —— 必须从官方 `repository2-3.xml` 解析，不能靠猜
- 目录索引返回 404 **不代表**镜像不可用（Nexus 仓库不公开列表，但按文件名能直接下）

复跑验证：[`tools/test_mirrors.sh`](tools/test_mirrors.sh)

---

## ❓ 常见问题

**Q：一定要装 WSL 吗？**
A：目前是。Windows 上跑 buildozer 最现实的路就是 WSL2。
（也可以装在原生 Linux 上 —— 那些 `_wsl_*.sh` 脚本本身不依赖 WSL，直接 `bash` 跑就行。）

**Q：为什么第一次要下 1 GB？**
A：Android SDK + NDK + Gradle 本身就 1.4 GB 以上。这个绕不过去，
除非把环境预打包进 exe（那 exe 就 1.5 GB 了，更糟）。

**Q：打包一次要多久？**
A：首次 1~2 小时（要交叉编译 CPython 和所有依赖）；
之后增量构建通常几分钟。

**Q：支持哪些 Python 库？**
A：取决于 [python-for-android](https://github.com/kivy/python-for-android) 有没有对应的 recipe。
纯 Python 库基本都行；带 C 扩展的要看有没有现成 recipe。
本工具会**自动扫 import 帮你推断 `requirements`**，认不出的会提示你手工加。

**Q：`assets/` 里的文件没打进 APK？**
A：buildozer 的 `source.include_exts` 是**扩展名白名单**，不在列表里的后缀会被静默丢弃。
⚠️ 有个例外很有用：**没有扩展名的文件会绕过这个检查**（因为过滤逻辑写的是 `if ext:`）。
本工具生成的 spec 已经把常用后缀都列上了。

---

## 🙏 致谢

- [python-for-android](https://github.com/kivy/python-for-android) —— 真正干活的
- [buildozer](https://github.com/kivy/buildozer) —— 自动化打包流程
- [Kivy](https://kivy.org/) —— Python 写安卓界面的基石
- 清华 / 腾讯 / 阿里 —— 没有这些镜像，国内根本玩不转

---

## 📄 License

[MIT](LICENSE) © 2026 川叶 (Chuanye)
