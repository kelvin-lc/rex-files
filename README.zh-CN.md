# rex-files

[English](https://github.com/kelvin-lc/rex-files/blob/main/README.md) | 简体中文

![rex-files 在 Rex 里的样子](https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/screenshot.png)

给 [Rex](https://www.superlogical.com/rex) 终端用的 Warp 风格目录树侧栏。它待在 shell 旁边的窄窗格里，**跟着你的 `cd` 走**。

> rex-files 是独立项目，与 Rex 的开发商 Superlogical 没有关系。

## 功能

- **跟随 shell**：旁边窗格每次 `cd`，目录树就换到新目录。原理是监听 Rex 为每个窗格发出的 `pwd_changed` 事件。
- **原地展开**：点击文件夹就地展开或折叠，和 Warp、编辑器侧栏一样。
- **右键「打开方式」原生浮层菜单**：右键任意文件或文件夹（或按 `o`），调用 Rex 原生命令面板选择器，动态列出 Finder、本机已安装应用（如 Typora、Zed、浏览器等）、Quick Look、终端分屏预览（`bat` / `glow`）及复制/插入路径。
- **单击选中、双击/空格智能打开**：单击文件仅选中；双击或按 `Space` / `Enter` 时，Markdown 默认用 Typora 打开，代码/文本默认用 Zed 打开，其他文件走系统默认程序（可通过环境变量自定义）。
- **插入路径**：按 `i`，把选中项的路径打到 shell 的命令行上。
- **自动打开、重启恢复**：配合 zsh 集成，每个新标签页或窗口都会自动带上侧栏，重启后也会自动恢复。
- **自动清理**：关掉 shell 窗格时，它的侧栏也会跟着关掉。

## 依赖

- Rex 1.0 及以上，`rex` 命令在 `PATH` 里（Rex 窗格里默认就有）
- [uv](https://docs.astral.sh/uv/)（自带 Python），或者 pipx 加上 Python 3.10 及以上
- 可选：[`bat`](https://github.com/sharkdp/bat) 和 [`glow`](https://github.com/charmbracelet/glow)，预览效果更好（`brew install bat glow`）
- 自动打开和重启恢复需要 zsh（目录树本身在任何 shell 里都能用）

## 安装

```sh
uv tool install rex-files
# 或者
pipx install rex-files
```

想用还没发版的最新代码，可以改成从 `git+https://github.com/kelvin-lc/rex-files` 安装。

想让每个新标签页自动打开侧栏、重启后自动恢复，在 `~/.zshrc` 里加上：

```zsh
[[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"
```

想让右键菜单使用 Rex 原生命令面板浮层（可选；未配置时会自动回退到内置弹窗菜单），把 Lua action 加到 `~/.config/rex/init.lua` 并重载配置：

```sh
rex-files init lua >> ~/.config/rex/init.lua
rex config reload
```

升级：`uv tool upgrade rex-files`（或 `pipx upgrade rex-files`）。卸载：`uv tool uninstall rex-files`（或 `pipx uninstall rex-files`），再删掉 `~/.zshrc` 里的那一行。

## 用法

在 Rex 窗格里运行：

```sh
rex-files            # 在左边打开，宽 13%
rex-files 20         # 宽 20%
rex-files 25 right   # 放在右边
rex-files --help     # 查看所有命令和选项
```

| 在目录树里 | |
| --- | --- |
| 点击文件夹，或按 <kbd>Space</kbd> / <kbd>Enter</kbd> | 展开或折叠 |
| 单击文件 | 选中文件 |
| 双击文件，或按 <kbd>Space</kbd> / <kbd>Enter</kbd> | 用智能默认应用打开（Markdown 用 Typora，代码/文本用 Zed，其他走系统默认） |
| 右键，或按 <kbd>o</kbd> | 弹出操作与「打开方式」菜单（Finder、各应用、Quick Look、终端分屏预览、复制路径） |
| <kbd>i</kbd> | 把选中项的路径打到旁边 shell 的命令行上 |
| <kbd>q</kbd> | 关闭目录树 |

### 配置

| 环境变量 | 默认值 | 作用 |
| --- | --- | --- |
| `REX_FILES_WIDTH` | `13` | 默认宽度，占分屏的百分比 |
| `REX_FILES_SIDE` | `left` | 默认放在哪一边，`left` 或 `right` |
| `REX_FILES_MD_APP` | `Typora` | 双击 / 空格打开 Markdown 时使用的 macOS 应用（设为空则走系统默认） |
| `REX_FILES_CODE_APP` | `Zed` | 双击 / 空格打开代码/文本时使用的 macOS 应用（设为空则走系统默认） |
| `REX_FILES_PREVIEW` | `auto` | 预览模式（`auto`、`quicklook` 或 `terminal`） |
| `REX_FILES_AUTO` | `1` | 设为 `0` 时，zsh 集成不再自动打开和恢复侧栏 |

## 限制

- 只在 macOS + Rex 1.0.1 上测试过。Linux 理论上可以用，但还没试过。
- 只能单向跟随：在目录树里浏览不会改变 shell 的当前目录。
- 自动打开和重启恢复目前只支持 zsh，欢迎贡献其他 shell 的支持。
- zsh 集成会在每次启动 zsh 时向 Rex 查询窗格标签。在 Rex 里大约要几十毫秒，在 Rex 外不会运行。

## 开发

```sh
git clone https://github.com/kelvin-lc/rex-files
cd rex-files
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv tool install --editable .   # 在 Rex 里试用你的改动
```

实现原理见英文 README 的 [How it works](https://github.com/kelvin-lc/rex-files#how-it-works) 一节。

## 参与贡献

欢迎提 issue 和 PR，尤其是其他 shell 和 Linux 的支持。

## 许可证

[MIT](https://github.com/kelvin-lc/rex-files/blob/main/LICENSE)
