# <img src="../../src/xsptune/gui/resources/xsptune.png" alt="" width="48" height="48" align="top"> XSPtune

[![Checks](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml/badge.svg)](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml)
[![Latest release](https://img.shields.io/github/v/release/orecchiante/xsptune)](https://github.com/orecchiante/xsptune/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](../../LICENSE)

自定义 Xiaomi Sound Pocket (MDZ-37-DB) 扬声器的提示音、Bluetooth 名称和均衡器。

[English](../../README.md) · **简体中文** · [हिन्दी](README.hi.md) · [Español](README.es.md) · [العربية](README.ar.md) · [Français](README.fr.md) · [বাংলা](README.bn.md) · [Português](README.pt.md) · [Русский](README.ru.md) · [Bahasa Indonesia](README.id.md)

![截图：XSPtune 的提示音页面，显示所有提示音的声音和级别，以及每个提示音的声音、级别和播放按钮。](../images/xsptune-tones-zh.png)

XSPtune 是一款适用于 Xiaomi Sound Pocket (MDZ-37-DB) 的桌面应用和命令行工具。它可以更改提示音（扬声器开机、连接或电量不足时播放的短音）、Bluetooth 名称和均衡器。这些设置保存在扬声器的闪存中，因此首次更改前，XSPtune 会创建完整备份、逐项核对写入，并可将所有内容恢复到备份时的值。

> [!WARNING]
> XSPtune 会写入扬声器的闪存。它会检查每一步，只更改提示音、名称和均衡器，但使用风险由你自行承担。请先阅读[安全与恢复](../safety.md)（英文）。XSPtune 与 Xiaomi 或 JieLi 无关联。

## 内容

- [功能](#功能)
- [系统要求](#系统要求)
- [安装](#安装)
- [使用方法](#使用方法)
- [声音集](#声音集)
- [语言](#语言)
- [你的数据](#你的数据)
- [其他扬声器](#其他扬声器)
- [工作原理](#工作原理)
- [支持](#支持)
- [参与贡献](#参与贡献)
- [致谢](#致谢)
- [许可证](#许可证)

## 功能

| 功能 | 参考扬声器上的状态 |
|---|---|
| 按 1.5 dB 步进降低单个或全部提示音 | ✅ 已验证（−12 和 −18 dB） |
| 用声音集替换提示音：可选 XSPtune 的四个声音集之一，也可使用自己的声音集 | ✅ 已验证（Soft 声音集；其他声音集采用相同步骤） |
| 更改 Bluetooth 名称 | ✅ 已验证 |
| 调整均衡器（整体级别和各频段） | ✅ 已验证 |
| 将上述任一项目恢复为首次备份中的值 | ✅ 已验证 |
| 在首次更改前备份完整的 1 MiB 闪存 | ✅ 已验证 |
| 提示音音量、默认音量和自动关机时间 | ❌ 不可用：扬声器固件会忽略这些设置 |

[文件格式](../formats.md)（英文）详细说明了各个项目。

## 系统要求

| 系统 | 状态 |
|---|---|
| macOS 12 或更高版本（Apple Silicon 或 Intel） | 已在 Apple Silicon 上连接扬声器测试 |
| Linux | 仅运行自动化测试 |
| Windows 10 或 11 | 实验性支持；仅运行自动化测试 |

你还需要一根 USB-C **数据线**（有些线只能充电）；备份和写入还需要：

- **macOS：**[libusb](https://libusb.info)（通过 [Homebrew](https://brew.sh) 安装：`brew install libusb`）以及 Apple 的命令行工具（`xcode-select --install`）。
- **Linux：**`libusb-1.0-0` 和 polkit（`pkexec`），或安装 [udev 规则](../platforms.md)（英文）。
- **Windows：**`libusb-1.0.dll` 和 WinUSB 驱动程序，可通过 [Zadig](https://zadig.akeo.ie) 安装。

制作自己的声音集还需要 `ffmpeg` 和 `lame`。在应用中，选择 **帮助 → 依赖项…** 可检查这些项目，并打开缺少项目的官方安装命令或页面。

## 安装

1. 从[最新版本](https://github.com/orecchiante/xsptune/releases/latest)下载适用于你系统的文件：
   - macOS：`XSPtune-X.Y.Z-macOS.zip`。解压后，将 **XSPtune.app** 移到“应用程序”文件夹。
   - Linux：`XSPtune-X.Y.Z-Linux.tar.gz`。解压后运行 `xsptune/xsptune-launcher.sh`。
   - Windows：`XSPtune-X.Y.Z-Windows.zip`。解压后打开 `XSPtune.exe`（`XSPtune.cmd` 是一个可以阅读的简单脚本，功能相同）。
2. 打开应用。首次启动时，终端窗口会说明将要安装的内容，并等待你按 Enter。随后它会安装 [uv](https://docs.astral.sh/uv/)（Astral 的 Python
   安装工具；如果尚未安装）和随下载文件提供的 XSPtune；uv 会从官方来源下载 Python 和 Qt。所有内容都安装在你的用户文件夹中，无需管理员权限。首次下载约 200 MB。之后启动时会直接打开
   XSPtune。

启动器内含 XSPtune（约 0.6 MB），但不包含任何第三方软件，因此 Python、Qt 和 libusb 会保持更新。启动器未经签名，所以系统首次会发出警告：

- **macOS：**先打开一次 XSPtune.app，然后选择“系统设置” → “隐私与安全性” → **仍要打开**。
- **Windows：**在 SmartScreen 提示中，选择 **更多信息** → **仍要运行**。

要卸载，请在应用中选择 **帮助 → 卸载 XSPtune…**。XSPtune 会关闭，终端窗口会卸载它并移除其快捷方式
（在 macOS 上，XSPtune.app 会移到“废纸篓”），然后询问是否删除备份；默认将备份保留在 `~/.xsptune` 中。
由于其他程序可能也在使用 uv，uv 会保留。[uv 文档](https://docs.astral.sh/uv/getting-started/installation/#uninstallation)（英文）介绍了如何卸载 uv。

<details>
<summary>从源代码安装</summary>

使用 Python 3.11 或更高版本（已在 3.11 和 3.15 上测试），并在克隆的仓库目录中运行：

```sh
uv tool install '.[gui]'
```

也可以使用 `pipx install '.[gui]'` 或 `pip install '.[gui]'`。`xsptune` 是命令行工具，`xsptune-gui` 是应用。

</details>

## 使用方法

### 应用

1. 使用 USB 数据线连接扬声器并将其开机。
2. 在 **首页** 中选择 **创建第一份备份**。XSPtune 会将它作为你的出厂参考。
3. 在 **提示音** 中更改提示音，在 **均衡器** 中调整均衡器，或在 **名称** 中更改 Bluetooth 名称。此时还不会向扬声器写入任何内容；▶ 可播放每个提示音，让你听到实际效果。
4. 选择 **审阅并写入…**，检查更改列表，然后写入。
5. 拔下数据线，等待约 10 秒，再按扬声器的电源按钮开机。

备份和写入需要管理员权限，但只有 XSPtune 的小型 USB 辅助程序会使用这些权限。在 macOS 上，终端窗口会要求输入密码，因此 XSPtune 不会接触你的密码；在 Linux 上由系统请求授权。应用、你的文件和它的日志仍属于你的用户账户。[管理员权限](../platforms.md#administrator-rights)（英文）介绍了详情。

![截图：XSPtune 的均衡器页面，频率响应曲线位于整体级别滑块和十个频段滑块上方。](../images/xsptune-equalizer-zh.png)

侧边栏中的 **帮助** 页面解答常见问题。

### 命令行

单独运行 `xsptune`，即可查看扬声器状态和下一步操作。

```sh
xsptune backup                  # 备份全部内容；首次备份是出厂参考
xsptune show                    # 当前提示音、Bluetooth 名称和均衡器
xsptune tones -12               # 所有提示音都比原始级别低 12 dB
xsptune name "厨房音箱"          # 新的 Bluetooth 名称
xsptune apply                   # 显示更改、请求确认、写入并验证
```

`backup` 和 `apply` 会将扬声器切换到维护模式（XSPtune 读写扬声器内存时使用的模式），并为 USB 辅助程序请求密码。不要使用 `sudo` 运行 `xsptune`。要撤销所有更改，请运行 `xsptune reset all`，然后运行 `xsptune apply`。

<details>
<summary>全部命令</summary>

| 命令 | 需要 | 说明 |
|---|---|---|
| *(不输入命令)* | — | 显示扬声器状态、备份和下一步操作 |
| `doctor` | — | 检查 Python、libusb、权限和连接，并说明如何解决问题 |
| `status` | 已连接扬声器 | 检测扬声器并显示固件信息 |
| `maintenance` | 正常模式 | 切换到 USB 加载器（`backup` 和 `apply` 会自动执行此操作） |
| `backup` | 已连接扬声器、密码 | 读取整个闪存；首次备份保存为 `original.bin` |
| `show [tones\|config\|eq] [--json]` | — | 显示当前值，包括尚未写入的更改 |
| `tones DB [--only NAME…]` | — | 设置相对于完整音量的级别（≤ 0，且为 1.5 的倍数） |
| `sounds SOUND [--only NAME…]` | — | 设置声音：`original` 或声音集（`xsptune sets list`）；保留音量级别 |
| `sets list\|guide\|folder` | — | 列出声音集、显示制作指南或显示声音集文件夹 |
| `sets design RECIPE` / `sets convert --name N TONE=FILE…` | lame, ffmpeg | 根据配方或音频文件制作声音集 |
| `sets import [PATH]` / `sets remove KEY` | — | 导入声音集（不指定路径时导入文件夹中的新项目）或移除声音集 |
| `name TEXT` | — | 设置新的 Bluetooth 名称（1–31 字节） |
| `eq {main,eq2,post} [--global DB] [--band N:DB]` | — | 设置均衡器值 |
| `reset {all,tones,name,eq}` | — | 恢复到出厂参考值 |
| `plan` | — | 列出待处理更改、将要写入的扇区和校验和状态 |
| `apply [--yes]` | 已连接扬声器、密码 | 显示计划、请求确认、写入并验证（`--yes` 跳过确认） |
| `discard` | — | 丢弃尚未写入的更改 |
| `gui` | 已安装图形界面 | 打开应用 |
| `language [CODE\|auto]` | — | 显示或设置语言 |
| `adopt-original FILE` | — | 将以前的完整备份用作出厂参考 |

</details>

## 声音集

声音集会替换扬声器的提示音。XSPtune 包含四个原创声音集（Soft、Classic、Crystal 和 Minimal），它们为此扬声器合成并经过校准，使每个提示音通过扬声器播放时听起来一样响。可在 **提示音** 中选择，或运行 `xsptune sounds soft`。

你也可以根据文字描述或自己的音频文件自行制作声音集，或使用 AI 代理制作。**提示音 → 套装 → 使用 AI 制作…** 会复制可直接使用的说明，`xsptune sets guide` 会显示完整指南（[自定义声音集](../custom-sets.md)，英文）。声音集保存在 `~/Documents/XSPtune/Sets` 中，XSPtune 会提示你导入在此找到的新声音集。使用声音集前，XSPtune 会检查每个提示音的大小和格式是否与它要替换的出厂文件完全一致。

来电和号码提示音使用另一种格式，目前还不能替换。

## 语言

XSPtune 会跟随系统语言，提供 English、中文（简体）、हिन्दी、Español、العربية、Français、বাংলা、Português、Русский 和 Bahasa Indonesia。

```sh
xsptune language fr      # 从现在开始使用法语
xsptune language auto    # 再次跟随系统语言
```

英文和西班牙文由维护者审核。其他翻译是在 AI 协助下起草的，欢迎母语者提出修改建议（参见[参与贡献](../../CONTRIBUTING.md)，英文）。

## 你的数据

备份和设置保存在 `~/.xsptune/` 中（可通过 `XSPTUNE_HOME` 指定其他文件夹）。备份包含制造商的固件，以及 Bluetooth 配对信息和 MAC 地址等个人数据。**请勿分享备份**，报告问题时也不要分享。

## 其他扬声器

Sound Pocket 使用 JieLi JL701N (BR28) 芯片，XSPtune 适用于该芯片，而非 Xiaomi 的特定功能。使用相同芯片和 SDK 布局的其他扬声器可能也能使用，但目前只在 Sound Pocket 上测试过。XSPtune 始终会先创建完整备份；如果无法识别内存布局或固件，则拒绝写入。[其他设备](../platforms.md#other-devices)（英文）中有详细说明。

## 工作原理

在正常模式下，扬声器通过 USB 串口提供 JieLi 配置协议；在维护模式下，它会开放 ROM 中的 USB 加载器。XSPtune 通过加载器读写闪存，因此每次写入都会立即验证。更改在已解密的内存副本上准备，随后重新计算校验和，并且只写入有差异的 4 KiB 扇区。[协议](../protocol.md)和[文件格式](../formats.md)（英文）介绍了各个步骤。

## 支持

- 常见问题：应用侧边栏中的 **帮助**。
- 提问和报告错误：[GitHub issues](https://github.com/orecchiante/xsptune/issues)。请说明你执行了什么操作、使用的系统以及 XSPtune 版本（显示在侧边栏底部），但不要附上备份。
- 安全问题：参阅[安全政策](../../SECURITY.md)（英文）。

## 参与贡献

欢迎提交翻译、Linux 和 Windows 测试结果，以及其他 JL701N 扬声器的使用报告。[参与贡献](../../CONTRIBUTING.md)（英文）介绍了如何运行测试，以及报告中不得附带的内容；[AGENTS.md](../../AGENTS.md)介绍了代码结构和安全规则。

## 致谢

- [kagaimiq/jl-uboot-tool](https://github.com/kagaimiq/jl-uboot-tool) 和 [kagaimiq/jielie](https://kagaimiq.github.io/jielie/)，提供了加载器协议和芯片文档。
- JieLi 公开发布的 JL701N SDK，提供了文件格式资料。

XSPtune 的声音集通过 `tools/tone_sets.py` 从头合成，不包含采样音频或出厂音频。扬声器出厂提示音从未包含在项目中。JieLi 加载器从 jl-uboot-tool 的固定提交下载，并通过 SHA-256 校验；它不会随 XSPtune 分发。

## 许可证

[MIT](../../LICENSE) © XSPtune contributors.

