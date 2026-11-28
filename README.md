# 🐋 瑞莉芙打包 · Rileaf Packer

> **给刚学编程的人用的「一键打包」工具。**
> Python 代码 → Android APK / Windows EXE，**双击就能用，不用记命令**。

<p align="center">
  <code>Python 3</code> · <code>tkinter</code> · <code>WSL2</code> · <code>buildozer</code> · <code>PyInstaller</code> · <code>零第三方依赖</code>
</p>

<p align="center">
  <img src="docs/img/main-window.png" width="760" alt="瑞莉芙打包主界面">
</p>

---

## ⭐ 先看这个：你下载的 exe，是它自己打出来的

**你从 [Releases](../../releases) 下载的 `RileafPacker.exe`，
就是用这个工具打包自己生成的。**

不是「我们额外做了个 exe 发给你」——
是**用同一套流程**、同一排按钮，把自己的源码打成了一个能独立运行的程序。

> 这就是它能做到的事。**效果如何，你双击打开就知道。**

所以你可以把它当成一个**活样本**：

- 它自己就是「带资源文件 + 自动藏控制台 + 单文件模式」的实际产物
- 打完 15.19 MB，双击能跑，**不需要装 Python**
- 连那 20 个 WSL 打包脚本都塞在它肚子里

<p align="center">
  <img src="docs/img/features.png" width="860" alt="打包记录 / AI 设置 / 打包成功日志">
</p>

---

## 💭 为什么要做这个

我刚开始学 Python 的时候，写了个小工具想发给朋友用。

结果卡在「**打包**」这一步 —— **整整三天三夜**。

不是代码写不出来，是这些东西：

```
Error: dl.google.com 连不上
ERROR: Could not find a version that satisfies...
aapt2 daemon startup failed
ModuleNotFoundError: No module named 'xxx'
```

每一条都看得懂每个字母，**但就是不知道该改哪个文件**。

> 后来才发现，**打包本身不难，难的是那些没人告诉你的坑**。

所以有了这个工具。**我希望新学编程的人，不要因为打包把兴趣磨没了。**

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

## 🎯 现在能做三种打包

| 目标 | 用什么 | 需要装什么 |
|---|---|---|
| **Python → Android APK** | WSL + buildozer | 一次性装 WSL（工具会带你） |
| **Python → Windows EXE** | PyInstaller | **什么都不用**，点一下就行 |
| **（规划中）JS / Java / C#** | 各家工具链 | 见[路线图](#-支持的语言路线图) |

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

> **只想打 Windows EXE？** 直接跳到「第 1 步」，**不用装 WSL**。
> WSL 只有打 Android APK 才需要。

### 第 0 步：准备 WSL + Ubuntu（只在打 APK 时需要，且只做一次）

Windows 上以**管理员身份**打开 PowerShell：

```powershell
wsl --install -d Ubuntu
```

装完**重启一次**，然后打开 Ubuntu 设置用户名密码。

> ⚠️ 这一步没法自动化 —— 它需要管理员权限和重启，是微软的限制。
> 后面的所有事情都由本工具包办。

### 第 1 步：拿到工具

从 [Releases](../../releases) 下载 `RileafPacker.exe`，双击。

> Windows 可能提示「已保护你的电脑」→ 点「**更多信息**」→「**仍要运行**」。
> 这是没有代码签名的正常现象，不是病毒。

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
| 打开输出目录 | 打开**最近一次产物**所在的文件夹（APK / EXE 都对） |
| **⑤ 打 Windows EXE** | PyInstaller 打包，不需要 WSL |
| **📜 打包记录** | 历史列表，双击一条跳到它所在的文件夹 |
| **📦 装依赖** | 从 requirements.txt 或 import 推断，一键 pip install |

第二行按钮：

```
🩺 可迁移性体检    🔍 诊断打包错误    📝 AI 写 spec    🧠 解释工程    ⚙️ API
```

---

## 🩺 可迁移性体检（打包之前先看一眼）

新手最惨的经历不是打包失败，是**打了三天才发现根本不行**。

点「🩺 可迁移性体检」，它会扫一遍工程里所有 `import`，把依赖分成三档：

| 标记 | 含义 | 例子 |
|---|---|---|
| 🔴 **致命** | 这个目标上根本没这东西 | Android：`tkinter`、`pywin32`、`selenium` |
| 🟡 **注意** | 能装，但要编译 / 配置 / 改代码 | `numpy`、`cv2`、`pandas` |
| 🟢 **没问题** | 放心用 | `kivy`、`plyer`、纯 Python 逻辑 |

每个 🔴 都会带上**替代方案**（比如 `tkinter` → `kivy`）和**出现在哪个文件里**。

### ⭐ 关键：同一个工程，目标不同，结论完全相反

体检会问你要测 **Android APK** 还是 **Windows EXE** —— 因为两张清单**根本不是一回事**：

| 依赖 | 打 APK | 打 EXE |
|---|---|---|
| `tkinter` | 🔴 致命（Android 没有窗口系统） | 🟢 **完全没问题** |
| `pywin32` | 🔴 致命 | 🟢 没问题 |
| `android` / `jnius` | 🟢 原生支持 | 🔴 致命（桌面上没这东西） |
| `torch` / `tensorflow` | 🔴 体积不现实 | 🟡 能打，但单文件版会爆 |

**所以别拿 Android 的结论去判断 EXE**（反过来也一样）。

### 打包前会自动跑一次

点「④ 开始打包」或「⑤ 打 Windows EXE」时，**会先自动体检**：
- 没有致命问题 → 直接开始打包
- 有致命问题 → 弹窗告诉你哪几个、怎么改，**让你决定要不要硬上**

> ⚠️ 这份清单是经验判断，不是绝对真理。不同版本、不同 recipe 都可能翻盘。
> 它只负责**提前警告**，不替你做决定。

---

## 📦 打 Windows EXE（不需要 WSL）

点「**⑤ 打 Windows EXE**」，走的是 PyInstaller，**纯 Windows 本地**，不碰 WSL。

### 它会自动做的事

| 步骤 | 说明 |
|---|---|
| 找入口 | `main.py` 优先；否则目录里唯一的 `.py` |
| 体检 | 先跑一次（EXE 目标） |
| 选模式 | 弹窗问你**单文件版**还是**目录版** |
| 找图标 | 自动找 `icon.ico` / `app.ico` / `favicon.ico` |
| 判断黑窗口 | 用了 GUI 库（tkinter/kivy/PyQt…）就**自动隐藏**控制台 |

### 两种模式怎么选

| | 单文件版 `--onefile` | 目录版 `--onedir` |
|---|---|---|
| 产物 | **一个 exe** | **一个文件夹** |
| 体积 | 大（要自带解压器） | 小一点 |
| **启动速度** | **慢 1~3 秒**（每次都要解压） | **快** |
| 发给别人 | ✅ 发一个文件就行 | ❌ 整个文件夹要一起发 |

**建议**：自己用 → 目录版；发给别人 → 单文件版。

### 产物位置

```
<工程>\EXE输出\
├── main.exe              ← 单文件版
└── main\                 ← 目录版
    └── main.exe
```

打完之后点「**打开输出目录**」就跳到产物所在的文件夹（会记住是哪个）。

### 📎 带资源文件（图片 / 配置 / 数据）

很多程序光有代码跑不起来，还要带资源。打包时会问你「**带额外文件吗？**」：

选完之后 PyInstaller 会把它们塞进 exe —— **但你的代码里必须用正确的方式找它们**：

```python
import os
import sys

def resource_path(rel):
    """打包前后都能找到资源文件的写法"""
    base = sys._MEIPASS if hasattr(sys, "_MEIPASS") \
           else os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, rel)

# 用法
图片 = resource_path("assets/icon.png")
配置 = resource_path("config.json")
```

> ⚠️ **千万别用相对路径** `open("assets/icon.png")` ——
> 打包后工作目录变了，会直接 `FileNotFoundError`。
> **这是新手最常见的一个坑**（本工具自己的 `resource_path()` 就是干这个的）。

---

## 📜 打包记录

每次打包（成功或失败）都会自动记一条，存在 `~/.chuanye-packer/history.json`。

点「**📜 打包记录**」看历史列表：

```
✅ 2026-11-28 15:47  EXE  main.exe   （单文件 / 12.3 MB）
❌ 2026-11-28 15:40  APK  buildozer 退出但没生成 APK
```

- **双击一条** → 直接跳到它所在的文件夹
- 记**失败**比记成功更有用：成功了你不需要查，失败了才想回忆「上次是怎么错的」
- 最多保留 200 条

---

## 📦 装依赖

新手最容易卡在「`ModuleNotFoundError`」上。点「**📦 装依赖**」：

**有 `requirements.txt`** → 直接 `pip install -r`

**没有** → 从代码里的 `import` 扫出第三方包（自动剔除标准库），列给你确认后逐个装

```
从 import 扫出 4 个第三方包：

  requests
  pillow
  kivy
  numpy

要逐个 pip install 吗？
```

整个过程在后台跑，日志实时显示，**不会卡住界面**。

---

## 🤖 AI 助手（用你自己的 API Key）

打包报错经常一眼看不懂。这里接了 **AI 排错**，把日志翻译成人话。

**BYOK（Bring Your Own Key）** —— 工具本身**不内置任何人的 Key**，也就不可能被刷爆。

### 怎么配

点「⚙️ API」：

| 填什么 | 说明 |
|---|---|
| **服务地址** | 任何 OpenAI 兼容接口，一般以 `/v1` 结尾 |
| **API Key** | 你自己的 |
| **模型名** | 点「拉取模型列表」直接从服务端选 |

**常用地址可以一键填**：DeepSeek / 通义千问 / OpenAI / 本地 llama.cpp。

> 🔒 Key 只存在本机 `~/.chuanye-packer/ai.json`，**不会上传、不会进 git、不随软件分发**。

### 四个按钮

| 按钮 | 做什么 |
|---|---|
| **🔍 诊断打包错误** | 把日志最后 500 行喂给 AI，问三件事：成功了吗？**根本原因**是什么？怎么修？ |
| **📝 AI 写 spec** | 扫工程里的 `.py` / `.kv`，提取第三方 import（自动剔除标准库），让 AI 生成 `buildozer.spec` |
| **🧠 解释工程** | 读源码，回答：这工程干什么的？打包最容易出问题的地方？哪些坑会让 APK 一跑就崩？ |
| **⚙️ API** | 配置接口（见上） |

### 小贴士

- AI 调用走**后台线程**，不会卡住界面
- 没配接口时 AI 按钮会明确提示，**不影响正常打包**
- 传过去的日志是**压缩后的**（只取最后 500 行），不会把几万行全塞进去
- 用本地模型（如 llama.cpp + 14B 以上）也能跑，质量差点但免费

---

## 🌍 支持的语言（路线图）

工具正在从「Python 专用」扩展成「多语言打包向导」。

| 语言 | → Windows EXE | → Android APK |
|---|---|---|
| **Python** | ✅ PyInstaller | ✅ buildozer |
| JavaScript | 📋 计划（Electron / Tauri） | 📋 计划（Capacitor） |
| Java | 📋 计划（jpackage） | 📋 计划（Gradle） |
| C# | 📋 计划（dotnet publish） | 📋 计划（MAUI） |

架构是**插件式**的（`core/registry.py` 里每个「语言 → 平台」是一条记录），
加新语言不用改主界面。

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

## 👥 关于作者

| 角色 | 谁 |
|---|---|
| **产品经理 / 提需求 / 抓虫** | 小川叶 |
| **写代码的** | 小鲸（AI 助手） |

小川叶是个刚学 Python 的人，被「打包」这件事卡过**三天三夜**，于是提了这个需求。

小鲸负责把它做出来 —— 2130 行主程序、5 个核心模块、20 个 WSL 脚本，
还有 README 里那些「20+ 个真实踩坑」的填平工作。

> 这是一个 **人和 AI 一起做出来**的项目。
> 她负责「这玩意儿不好用」，我负责「那就改」。
>
> 如果你用着哪里别扭，欢迎提 Issue —— **我们俩都会看**。

---

## 🙏 致谢

- [python-for-android](https://github.com/kivy/python-for-android) —— 真正干活的
- [buildozer](https://github.com/kivy/buildozer) —— 自动化打包流程
- [Kivy](https://kivy.org/) —— Python 写安卓界面的基石
- 清华 / 腾讯 / 阿里 —— 没有这些镜像，国内根本玩不转

---

## 📄 License

[MIT](LICENSE) © 2026 小川叶 & 小鲸
