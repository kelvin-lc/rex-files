# rex-files

[English](https://github.com/kelvin-lc/rex-files/blob/main/README.md) | 简体中文

![rex-files 在 Rex 里的样子](https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/screenshot.png)

给 [Rex](https://www.superlogical.com/rex) 终端用的 Warp 风格目录树侧栏。它待在 shell 旁边的窄窗格里，**跟着你的 `cd` 走**。

> rex-files 是独立项目，与 Rex 的开发商 Superlogical 没有关系。

## 功能

- **跟随 shell**：旁边窗格每次 `cd`，目录树就换到新目录。原理是监听 Rex 为每个窗格发出的 `pwd_changed` 事件。
- **原地展开**：点击文件夹就地展开或折叠，和 Warp、编辑器侧栏一样。
- **预览文件**：点击文件，在 shell 旁边的窗格里显示内容：代码用 `bat`，Markdown 用 `glow`，都没有时用 `less`。图片、PDF 等二进制文件在 macOS 上用快速查看打开，在其他系统上通过 `rex open` 交给默认程序打开。点另一个文件会替换预览，按 `q` 关闭。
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
| 点击文件夹，或按 <kbd>Enter</kbd> | 展开或折叠 |
| 点击文件，或按 <kbd>Enter</kbd> | 预览（在预览窗格里按 <kbd>q</kbd> 关闭） |
| <kbd>i</kbd> | 把选中项的路径打到旁边 shell 的命令行上 |
| <kbd>q</kbd> | 关闭目录树 |

### 配置

| 环境变量 | 默认值 | 作用 |
| --- | --- | --- |
| `REX_FILES_WIDTH` | `13` | 默认宽度，占分屏的百分比 |
| `REX_FILES_SIDE` | `left` | 默认放在哪一边，`left` 或 `right` |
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
