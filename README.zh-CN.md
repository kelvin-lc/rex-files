<p align="center">
  <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/banner.svg" alt="rex-files：Rex 终端的 Warp 风格目录树侧栏" width="100%">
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

**给 [Rex](https://www.superlogical.com/rex) 终端打造的 Warp 风格目录树侧栏。**
它贴在 shell 旁边的窄窗格里，**自动跟着你的 `cd` 走**；双击或按 <kbd>Space</kbd> 直接用
**Typora / Zed** 等本地应用打开文档和代码，右键弹出 **Rex 原生命令面板浮层**，自由选择
Finder、本机可用应用、Quick Look 与终端分屏预览。

> [!NOTE]
> `rex-files` 是独立开源项目，与 Rex 的开发商 Superlogical 没有关联，也不受其官方背书。

## 效果展示

<table>
  <tr>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/screenshot.png" alt="rex-files 侧栏在 Rex 中跟随 zsh 目录" width="100%">
      <p align="center"><em>窄侧边栏实时跟随 shell 的 <code>cd</code> 切换目录</em></p>
    </td>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/context-menu.jpg" alt="右键弹出 Rex 原生浮层菜单，选择 Finder、Typora、Zed 等应用" width="100%">
      <p align="center"><em>右键呼出 Rex 原生选择器（<code>rex.ui.pick</code>）与本机应用列表</em></p>
    </td>
  </tr>
</table>

## 平台支持与 Rex 兼容性

- **macOS**：主力支持平台（通过 LaunchServices 动态发现本机应用、Finder 显示/打开、Quick Look，
  以及 Markdown → Typora、代码 → Zed 的智能默认打开）。
- **Linux**：支持目录树、跟随 `cd`、终端预览与 `rex open`；自动打开与重启恢复目前针对 zsh，
  欢迎贡献其他 shell 与 Linux 改进。
- **Rex 兼容性**：已在 **Rex 1.0.1**（API rev 31）验证；原生浮层选择器 `rex.ui.pick` 需 API
  rev 17 及以上。

随时可运行 `rex-files doctor` 检查 Rex 连接、zsh 集成、Lua 浮层 action、默认应用及预览工具状态。

## 🚀 快速配置：直接粘贴给你的 Agent

在 **Rex 终端窗格内**打开你的 Coding Agent（Claude Code、Codex、Antigravity 等），把下面这段直接粘贴给它：

```text
帮我安装并配置 rex-files（https://github.com/kelvin-lc/rex-files）：

1. 先检查环境：
   - 当前在 Rex 窗格内（`rex whoami --json` 正常且 $REX_BLOCK 已设置）
   - 已安装 `uv`（或 `pipx` + Python 3.10+）
2. 运行 `uv tool install rex-files` 安装（若已安装则 `uv tool upgrade rex-files`）。
3. 若 `~/.zshrc` 尚未包含 `rex-files init zsh`，追加：
     [[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"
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

如需体验尚未发版的最新 `main` 代码，可改为从 `git+https://github.com/kelvin-lc/rex-files` 安装。

在 `~/.zshrc` 中加入以下一行，让新标签页自动带出侧栏并在 Rex 重启后恢复：

```zsh
[[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"
```

为右键菜单启用 Rex 原生浮层选择器（可选；未配置时自动回退至内置弹窗菜单）：

```sh
mkdir -p ~/.config/rex
rex-files init lua >> ~/.config/rex/init.lua
rex config reload
```

运行自检确认一切就绪：

```sh
rex-files doctor
```

### 升级与卸载

```sh
uv tool upgrade rex-files      # 升级（或 pipx upgrade rex-files）
uv tool uninstall rex-files    # 卸载（再删掉 ~/.zshrc 和 init.lua 里的对应片段）
```

</details>

## 核心功能

- **自动跟随 `cd`**：订阅 Rex 窗格的 `pwd_changed` 事件，shell 切换目录时侧栏自动重定位。
- **右键原生「打开方式」浮层**：右键任意文件或文件夹（或按 <kbd>o</kbd>），呼出 Rex 原生命令面板
  选择器（`rex.ui.pick`），动态列出 Finder、Typora、Zed、浏览器等本机应用，以及 Quick Look、
  终端分屏预览（`bat` / `glow`）与复制/插入路径。
- **单击选中、双击/空格智能打开**：单击文件仅选中高亮；双击或按 <kbd>Space</kbd> / <kbd>Enter</kbd>
  时，Markdown 默认用 **Typora** 打开，代码/文本默认用 **Zed** 打开，图片/PDF 等二进制文件走系统默认程序。
- **一键插入路径**：按 <kbd>i</kbd> 将选中项的相对路径（自动做好 shell 转义）直接输入到旁边终端命令行。
- **自动打开与重启恢复**：配合 zsh 集成，新建标签页/窗口自动带出侧栏，重启 Rex 后无缝恢复。
- **自动清理**：关闭 shell 窗格时，对应侧栏随之自动退出。

## 用法

在任意 Rex 窗格中手动运行：

```sh
rex-files            # 左侧打开，宽 13%
rex-files 20         # 宽 20%
rex-files 25 right   # 右侧打开，宽 25%
rex-files doctor     # 检查 Rex、zsh、Lua 选择器、应用与预览工具
rex-files --help     # 查看所有命令与选项
```

### 操作速查

| 操作 | 行为 |
| --- | --- |
| 单击文件夹，或按 <kbd>Space</kbd> / <kbd>Enter</kbd> | 展开或折叠文件夹 |
| 单击文件 | 选中文件 |
| 双击文件，或按 <kbd>Space</kbd> / <kbd>Enter</kbd> | 用智能默认应用打开（Markdown 用 Typora，代码/文本用 Zed，其他走系统默认） |
| 右键，或按 <kbd>o</kbd> | 弹出 Rex 原生「打开方式与常用操作」浮层菜单 |
| <kbd>i</kbd> | 把选中项的路径打到旁边 shell 的命令行上 |
| <kbd>q</kbd> | 关闭目录树侧栏 |

### 环境变量配置

| 环境变量 | 默认值 | 作用 |
| --- | --- | --- |
| `REX_FILES_WIDTH` | `13` | 默认宽度，占分屏百分比（`1`–`90`） |
| `REX_FILES_SIDE` | `left` | 默认位置（`left` 或 `right`） |
| `REX_FILES_MD_APP` | `Typora` | 双击 / 空格打开 Markdown 使用的 macOS 应用（设为空则走系统默认） |
| `REX_FILES_CODE_APP` | `Zed` | 双击 / 空格打开代码/文本使用的 macOS 应用（设为空则走系统默认） |
| `REX_FILES_PREVIEW` | `auto` | 预览模式（`auto`、`quicklook` 或 `terminal`） |
| `REX_FILES_AUTO` | `1` | 设为 `0` 时关闭 zsh 自动打开与重启恢复 |

### 环境自检（`rex-files doctor`）

```text
$ rex-files doctor
rex-files 0.2.0 (darwin)
  ✓ rex      Rex 1.0.1 (API rev 31)
  ✓ pane     REX_BLOCK=block:...
  ✓ zsh      configured in ~/.zshrc
  ✓ picker   rex_files_pick loaded (native Rex command-palette menu)
  ✓ apps     Markdown: Typora (/Applications/Typora.app); Code: Zed (/Applications/Zed.app)
  ✓ preview  bat, glow, qlmanage
```

传入 `--json` 可输出结构化 JSON，方便脚本或 AI Agent 验收。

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

- `rex-files` 用 `rex split` 切出标记为 `files` 的窄窗格，再通过 `session.resize_pane` 调整宽度。
- 目录树订阅 `rex events -s <anchor> --json`，监听到 `pwd_changed` 即切换根目录，原窗格关闭时自动退出。
- 右键调用 `rex_files_pick` Lua action（`rex.ui.pick`），让操作菜单原生悬浮在 Rex 窗口上方，不受窄侧栏宽度裁切；未加载该 action 时自动降级到内置弹窗菜单。
- 重启 Rex 后，zsh 集成检查窗格标签：`files` 窗格执行 `exec rex-files resume` 自动找回相邻 shell，残留的 `preview` 窗格自动关闭。

## 限制

- 目前为单向跟随：在目录树中展开目录不会改变 shell 的当前工作目录。
- 自动打开与重启恢复目前仅支持 zsh（目录树本身在任意 shell 下均可用）。
- zsh 集成在每次新建 Rex 窗格时会查询一次窗格标签（耗时几十毫秒；在 Rex 外不执行）。

## 参与贡献

开发架构、测试命令和提交流程见 [CONTRIBUTING.md](https://github.com/kelvin-lc/rex-files/blob/main/CONTRIBUTING.md)。欢迎提 Issue 和 PR，尤其欢迎其他 shell 与 Linux 支持。

## 许可证

[MIT](https://github.com/kelvin-lc/rex-files/blob/main/LICENSE)。
Rex 是 Superlogical 的产品，`rex-files` 为独立社区项目，与官方无关联。
