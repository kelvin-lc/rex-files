<p align="center">
  <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/banner.svg" alt="rex-files：为 Rex 终端打造的实时文件树侧栏" width="100%">
</p>

<p align="center">
  <a href="https://github.com/kelvin-lc/rex-files/actions/workflows/ci.yml"><img src="https://github.com/kelvin-lc/rex-files/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://pypi.org/project/rex-files/"><img src="https://img.shields.io/pypi/v/rex-files.svg" alt="PyPI"></a>
  <a href="https://pypi.org/project/rex-files/"><img src="https://img.shields.io/pypi/pyversions/rex-files.svg" alt="Python 3.10+"></a>
  <a href="https://github.com/kelvin-lc/rex-files/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
</p>

<p align="center">
  <a href="https://github.com/kelvin-lc/rex-files/blob/main/README.md">English</a> · <strong>简体中文</strong>
</p>

# rex-files

**为 [Rex](https://www.superlogical.com/rex) 终端原生打造的实时文件树侧栏。**
它停靠在 shell 旁边的窄窗格里，**实时跟随你的每一次 `cd`**；双击或按 <kbd>Space</kbd> 直接用
**Typora / Zed** 等桌面应用打开文档和代码，右键呼出 **Rex 原生命令面板选择器**，自由选择
Finder、本机已安装应用、Quick Look 与终端分屏预览。

> [!NOTE]
> `rex-files` 是独立开源社区项目，与 Rex 的开发商 Superlogical 没有关联，也不受其官方背书。

## 效果展示

<p align="center">
  <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/demo.gif" alt="rex-files 演示：实时跟随 cd、按 i 插入路径以及弹出 Rex 原生浮层选择器" width="100%">
  <br>
  <em>实时跟随 <code>cd</code> → 按 <kbd>i</kbd> 插入路径 → 呼出 Rex 原生浮层选择器（<code>rex.ui.pick</code>）与动态 macOS 应用列表</em>
</p>

<details>
<summary><strong>静态截图</strong></summary>

<table>
  <tr>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/screenshot.png" alt="rex-files 侧栏在 Rex 中跟随 zsh 目录" width="100%">
      <p align="center"><em>窄侧边栏实时跟随 shell 的 <code>cd</code> 切换目录</em></p>
    </td>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/context-menu.jpg" alt="右键弹出 Rex 原生浮层菜单，选择 Quick Look、Finder、Typora、Zed 等应用" width="100%">
      <p align="center"><em>Rex 原生选择器（<code>rex.ui.pick</code>）与动态 macOS 应用列表</em></p>
    </td>
  </tr>
</table>

</details>

## 平台支持与 Rex 兼容性

- **macOS**：主力支持平台 — 基于 LaunchServices 动态发现本机应用、Finder 联动、Quick Look，
  以及可自定义的智能默认打开（Markdown → `Typora`，代码/文本 → `Zed`）。
- **Linux**：支持目录树、实时跟随 `cd`（同时监听 `pwd_changed` 与 `process_changed`，默认
  bash 无需额外配置 OSC 7 也能跟随）、终端分屏预览（`bat` / `batcat` / `glow` / `less`）、
  OSC 52 远程剪贴板复制、`rex open`，以及 **zsh / bash** 自动打开与重启恢复。
- **Rex 兼容性**：已在 **Rex 1.0.1**（控制 API rev 31）验证。原生右键浮层选择器
  `rex.ui.pick` 需 API rev 17 及以上，低版本会自动回退到内置弹窗菜单。

随时可运行 `rex-files doctor` 检查 Rex 连接、shell 集成、Lua 浮层 action、默认应用与预览工具状态。

## 🚀 快速配置：直接粘贴给你的 Agent

在 **Rex 终端窗格内**打开你的 Coding Agent（Claude Code、Codex、Antigravity 等），直接粘贴：

```text
帮我安装并配置 rex-files（https://github.com/kelvin-lc/rex-files）：

1. 先检查前置条件：
   - 当前运行在 Rex 窗格内（`rex whoami --json` 正常且 $REX_BLOCK 已设置）
   - 已安装 `uv`（或 `pipx` + Python 3.10+）
2. 运行 `uv tool install rex-files` 安装（若已安装则 `uv tool upgrade rex-files`）。
3. 若当前 shell 尚未配置自动集成，按使用的 shell 追加：
   - zsh（`~/.zshrc`）：`[[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"`
   - bash（`~/.bashrc`）：`[[ -n $REX_BLOCK ]] && eval "$(rex-files init bash)"`
4. 若 `~/.config/rex/init.lua` 尚未定义 `rex_files_pick`，将 `rex-files init lua`
   追加到 `~/.config/rex/init.lua` 并运行 `rex config reload`。
5. 运行 `rex-files doctor` 并汇报完整检查结果。
```

<details>
<summary><strong>手动安装、升级与卸载</strong></summary>

### 安装

```sh
uv tool install rex-files
# 或者
pipx install rex-files
```

如需体验尚未发版的 `main` 分支最新代码，可从 `git+https://github.com/kelvin-lc/rex-files` 安装。

在 shell 配置文件中加入以下一行，让新标签页自动打开侧栏并在 Rex 重启后自动恢复：

```zsh
# ~/.zshrc（zsh）
[[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"
```

```bash
# ~/.bashrc（bash）
[[ -n $REX_BLOCK ]] && eval "$(rex-files init bash)"
```

为右键菜单启用 Rex 原生浮层选择器（可选；未配置时自动降级为内置弹窗菜单）：

```sh
mkdir -p ~/.config/rex
rex-files init lua >> ~/.config/rex/init.lua
rex config reload
```

运行自检确认配置就绪：

```sh
rex-files doctor
```

### 升级与卸载

```sh
uv tool upgrade rex-files      # 升级（或 pipx upgrade rex-files）
uv tool uninstall rex-files    # 卸载（再移除 shell 配置与 init.lua 中的对应片段）
```

</details>

## 核心功能

- **实时跟随 `cd`**：订阅相邻 shell 窗格的 `pwd_changed` 与 `process_changed` 事件流，目录切换时侧栏自动重定位（即使 Linux 默认 bash 未配置 OSC 7 也能生效）。
- **Rex 原生右键浮层菜单**：右键任意文件或文件夹（或按 <kbd>o</kbd>）呼出 Rex 原生命令面板
  选择器（`rex.ui.pick`），彻底避免窄侧栏内弹窗文字被裁切；支持 Finder、动态发现的 macOS 应用、
  Quick Look、终端分屏预览（`bat` / `glow`）及复制/插入路径。
- **清晰克制的交互设计**：单击文件仅选中高亮；双击或按 <kbd>Space</kbd> / <kbd>Enter</kbd>
  时，Markdown 默认用 **Typora** 打开，代码/文本默认用 **Zed** 打开，二进制文件走系统默认程序。
- **内容始终最新**：无论由谁增删文件，两秒内自动反映到目录树；已展开的文件夹、光标和滚动位置保持不变。
- **一键插入路径**：按 <kbd>i</kbd> 将选中项的相对路径（自动做 shell 转义）直接输入到终端命令行。
- **自动化的生命周期**：配合 shell 集成，新建标签页自动带出、Rex 重启后自动恢复、关闭 shell 时自动清理。

## 用法

在任意 Rex 窗格中手动打开：

```sh
rex-files            # 左侧打开，宽 13%
rex-files 20         # 宽 20%
rex-files 25 right   # 右侧打开，宽 25%
rex-files doctor     # 检查 Rex、shell 集成、Lua 选择器、应用与预览工具
rex-files --help     # 查看所有命令与选项
```

### 操作速查

| 操作 | 行为 |
| --- | --- |
| 单击文件夹，或按 <kbd>Space</kbd> / <kbd>Enter</kbd> | 展开或折叠文件夹 |
| 单击文件 | 选中文件 |
| 双击文件，或按 <kbd>Space</kbd> / <kbd>Enter</kbd> | 用智能默认应用打开（Markdown 用 Typora，代码/文本用 Zed，其他走系统默认） |
| 右键，或按 <kbd>o</kbd> | 弹出 Rex 原生「打开方式与常用操作」浮层菜单 |
| <kbd>i</kbd> | 将选中项的相对路径输入到旁边 shell 命令行 |
| <kbd>r</kbd> | 立即刷新（文件增删平时也会自动显示） |
| <kbd>q</kbd> | 关闭目录树侧栏 |

### 环境变量配置

| 环境变量 | 默认值 | 作用 |
| --- | --- | --- |
| `REX_FILES_WIDTH` | `13` | 默认宽度，占分屏百分比（`1`–`90`） |
| `REX_FILES_SIDE` | `left` | 默认位置（`left` 或 `right`） |
| `REX_FILES_MD_APP` | `Typora` | 双击 / 空格打开 Markdown 使用的 macOS 应用（设为空则走系统默认） |
| `REX_FILES_CODE_APP` | `Zed` | 双击 / 空格打开代码/文本使用的 macOS 应用（设为空则走系统默认） |
| `REX_FILES_AUTO` | `1` | 设为 `0` 时关闭 zsh 和 bash 的自动打开与重启恢复 |

请在 shell 配置文件中 `export` 这些环境变量，并放在 `rex-files init` 集成行**之前**，以便新打开的目录树继承它们。

### 环境自检（`rex-files doctor`）

```text
$ rex-files doctor
rex-files 0.3.3 (darwin)
  ✓ rex      Rex 1.0.1 (API rev 31)
  ✓ pane     REX_BLOCK=block:...
  ✓ zsh      configured in ~/.zshrc
  ✓ picker   rex_files_pick loaded (native Rex command-palette menu)
  ✓ apps     Markdown: Typora (/Applications/Typora.app); Code: Zed (/Applications/Zed.app)
  ✓ preview  bat, glow, qlmanage
```

支持 `--json` 输出结构化 JSON，方便脚本或 AI Agent 自动验收。

## 工作原理

```text
  Shell 窗格（anchor）                         files 窗格（Textual）
  ┌──────────────────────────┐                ┌──────────────────────────┐
  │ $ cd src/                │─ pwd_changed ─▶│ FileDirectoryTree        │
  │                          │  (rex events)  │  • 单击        选中       │
  │                          │◀─ rex send ────│  • i           插入路径   │
  └──────────────────────────┘                │  • 双击 / 空格            │
                                              │      └─▶ Typora / Zed    │
                                              │  • 右键 / o              │
                                              │      └─▶ rex.ui.pick     │
                                              └──────────────────────────┘
```

- `rex-files` 通过 `rex split` 切出标记为 `rex-files` 的窄窗格，再用 `session.resize_pane` 设定宽度。
- 目录树订阅 `rex events -s <anchor> --json`，shell 切换目录时随之切换根目录，原窗格关闭时自动退出。以 shell 自己上报的目录（`pwd_changed`）为准，只有从不上报的 shell 才改用其进程的工作目录（`process_changed`）；在别处运行的命令、子 shell 和远程 shell 不会带走目录树。
- 右键触发 `rex_files_pick` Lua action（`rex.ui.pick`），让菜单原生悬浮在 Rex 窗口上方而不受窄侧栏宽度裁切；未加载该 action 时自动降级为内置 Textual 弹窗。
- Rex 重启后，shell 集成检查恢复出来的窗格标签：`rex-files` 执行 `exec rex-files resume` 重新跟随相邻 shell，残留的 `rex-files-preview` 窗格自动关闭。

## 限制

- 目前为单向跟随：在目录树中浏览文件夹不会改变 shell 的当前工作目录。
- 自动打开与重启恢复目前支持 zsh 和 bash（目录树本身在任意 shell 下均可用）。
- shell 集成在每次新建 Rex 窗格时会查询一次窗格标签（耗时几十毫秒；在 Rex 外不执行）。

## 参与贡献

模块架构、本地开发方式与测试命令见 [CONTRIBUTING.md](https://github.com/kelvin-lc/rex-files/blob/main/CONTRIBUTING.md)。欢迎提交 Issue 和 PR，尤其欢迎其他 shell 与 Linux 支持。

## 许可证

[MIT](https://github.com/kelvin-lc/rex-files/blob/main/LICENSE)。
Rex 是 Superlogical 的产品，`rex-files` 为独立社区项目，与官方无关联。
