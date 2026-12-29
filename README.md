<div align="center">

# 枝图 · BranchView

**一张图，看清 Codex 里的对话分支。**

选中聊过的一句话，从那一轮接着问。

[![版本 v1.3.0](https://img.shields.io/badge/version-v1.3.0-167567)](https://github.com/Magician026/BranchView/releases/tag/v1.3.0)
[![macOS 13 及以上](https://img.shields.io/badge/macOS-13%2B-315775)](#安装到-mac)
[![Apple Silicon](https://img.shields.io/badge/Apple-Silicon-3f5263)](native/Info.plist)
[![MIT 许可证](https://img.shields.io/badge/license-MIT-167567)](LICENSE)

[下载 Mac 版](https://github.com/Magician026/BranchView/releases/download/v1.3.0/BranchView-1.3.0-macOS-arm64.zip) · [安装指南](#安装到-mac) · [使用演示](#从一句话开出新分支) · [反馈问题](https://github.com/Magician026/BranchView/issues)

</div>

![搜索页提速的三条分支。沿着绿色连线，可以找到第 3 轮关于重复请求的原话。](docs/overview.svg)

上周和 Codex 一起排查搜索页卡顿，开了几条分支。今天想接着查重复请求，侧栏里却只剩「搜索页提速 (2)」「搜索页提速 (3)」。当时是在哪一轮发现的？

**枝图** 是一款 macOS 应用。它按 Codex 项目把同一条主线和它的分支画在一起。沿着连线能看到分叉前的原话，点开卡片能读到分支里的第一个问题。

## 从一句话开出新分支

<p align="center">
  <img src="docs/quoting.gif" width="800" alt="打开搜索页提速的完整对话，选中第 3 轮里关于重复请求的原句，确认后在树上看到新分支。">
</p>

**假设你已经聊到第 5 轮，正在改列表渲染，却想回头试试缓存。**

| ① 找到主线 | ② 选中原句 | ③ 到 Codex 继续问 |
| :--- | :--- | :--- |
| 在项目下点「搜索页提速」，打开「完整对话」。 | 点目录里的第 3 轮，划选回答中的「同一个关键词会重复请求。」 | 点「引用并分支」，核对轮次后点「创建并打开」。在引用下接着问「缓存多久合适？」 |

新分支保留**第 1 到第 3 轮的完整对话**。第 4、5 轮留在原会话里。枝图会尝试把选中的话预填到 Codex 输入框，等你编辑和发送。创建的是 Codex 里可以继续聊的会话，沿用原工作目录，不会创建 Git 工作树。

*动图使用虚构会话，模拟创建分支。查看实际界面布局可点 [浅色全景](docs/light.png) · [深色全景](docs/dark.png) · [分支详情](docs/inspector.png) · [完整对话](docs/conversation.png)。*

## 安装到 Mac

适用于 **Apple Silicon Mac**，构建目标为 macOS 13 及以上。需要本机安装 Codex 桌面端和支持 `compression.zstd` 的 Python 3.14 或更高版本。

> [!IMPORTANT]
> **自动命名默认开启，会改动符合条件的 Codex 分支标题。** 它需要本机 Ollama 和 `gpt-oss:20b`。只想看图和创建分支时，无需安装模型。想保留原标题，可以在左下角「自动命名」中关闭开关。

1. 打开 Codex 桌面端，在本机开始一次对话。
2. 在终端运行 `python3 -I -c "from compression import zstd"`。没有报错即通过。枝图会从 `/opt/homebrew/bin` 和 `/usr/local/bin` 查找 Python。
3. [下载枝图 v1.3.0](https://github.com/Magician026/BranchView/releases/download/v1.3.0/BranchView-1.3.0-macOS-arm64.zip)，解压并打开 **枝图.app**。升级前请用 `⌘ Q` 退出旧版。
4. 已有分支会按项目显示。第一次分叉可以切到「全部会话」，点一张卡片，选择「新建分支」从末尾继续。

发布包采用本地 ad-hoc 签名，未经 Apple 公证。可在 [发布页](https://github.com/Magician026/BranchView/releases/tag/v1.3.0) 核对 SHA256。若系统限制运行，可按下方说明从源码构建。

## 分支名怎么来的？

有了新的提问，枝图会用本机模型概括这条分支独有的内容。比如「搜索页提速 (3)」可能变成「缓存 · 复用搜索结果」。

- **只改能确认的默认编号名。** 已有和新建分支都会检查。手动改过名、来源不确定、已归档或还没提问的分支会跳过。
- **可以撤回。** 在「自动命名」里点「恢复原名」，这条分支就会保留原名。你也可以直接在 Codex 里改名。
- **随应用运行。** 每隔约 25 秒检查一次。关闭窗口后仍在运行，按 `⌘ Q` 退出后暂停。

## 使用提示

<details>
<summary><strong>怎么在项目里快速找到一条分支？</strong></summary>

点「全部项目」筛选，或点项目名折叠。项目旁的数字表示列表条目数，主线旁的数字表示分支数。枝图优先使用 Codex 保存的项目归属，旧记录缺少分配信息时按工作目录匹配。无法确认的会话放在「未归入项目」。

在全景按 `⌘ F` 搜标题、项目、摘要、引用、首问或最近提问。鼠标悬停在卡片上会高亮整个来路。方向键在上下游和同级分支间移动，`+`、`-` 缩放，`0` 回到全景。`Esc` 关闭详情。侧栏底部可以切换浅色、深色或跟随系统。

</details>

<details>
<summary><strong>划词分支会保留哪些内容？</strong></summary>

Codex 按轮次分叉。即使选中提问里的半句话，这轮回答也会保留。选中继承自上游的文字时，新分支会挂在原话所属的会话下。确认框会显示来源和轮次。

每次可在同一条消息里选取最多 2000 个字。尚在进行或没有可靠轮次的消息只能阅读。中断或失败的轮次会保留已经生成的内容。

如果新分支已创建但没有出现预填文字，点分支详情里的「复制引用」，再到 Codex 粘贴。若创建结果未确认，请先刷新列表，避免重复创建。

</details>

<details>
<summary><strong>哪些数据会被读取、保存或修改？</strong></summary>

枝图以只读方式读取 `~/.codex` 的本机索引、项目设置和会话记录。阅读页显示用户和 Codex 的文字消息，不含工具日志和附件原件。只在其他设备或云端的对话不会显示。旧会话缺少分叉标记时，枝图会比对共同消息，并标注推断来源。

新建分支、为新分支补充项目归属和改名都通过 Codex app-server 完成。选中的原句通过本机 `codex://` 链接传给 Codex。自动命名会把必要的会话摘录和相关标题发给本机 Ollama（`127.0.0.1:11434`），不会向对话插入整理消息。

`~/Library/Application Support/枝图/titles.json` 保存原名、新名、摘要、恢复状态和引用定位信息。它可能包含私人信息，请妥善保留，不要附在公开 Issue 中。枝图不另存完整对话。

</details>

<details>
<summary><strong>怎么从源码构建和运行测试？</strong></summary>

需要 Apple Silicon Mac、带 Swift 编译器的 Xcode Command Line Tools 和上述 Python 环境。先退出旧版，再运行以下命令。

```sh
git clone https://github.com/Magician026/BranchView.git
cd BranchView
python3 -I -c "from compression import zstd"
python3 -B -m unittest discover -s tests -v
./build.sh
open ../枝图.app
```

设置 `BRANCHVIEW_OUTPUT` 可以指定应用输出目录。已在 macOS 27.0.1、Python 3.15 和 Codex CLI `0.180.0-alpha.5.1` 上验证。Codex 的本地索引和接口可能随版本变化。

前端测试需要 Node.js、Playwright 和 Chromium。将 `CHROME_PATH` 指向本机 Chromium 可执行文件，或使用 Playwright 已安装的 Chromium。

```sh
npm install --no-save --no-package-lock playwright-core@1.59.1
node tests/ui-smoke.cjs
```

如已安装兼容的 Codex CLI，可执行 `BRANCHVIEW_FORK_TEST=1 python3 -B -m unittest discover -s tests -v`。此测试在独立的临时 `CODEX_HOME` 中创建合成会话并连续分叉，拦截桌面跳转，不发起模型对话。

</details>

## 反馈与致谢

发现分叉位置不对、会话缺失或标题异常，欢迎[提交 Issue](https://github.com/Magician026/BranchView/issues/new)。请附上枝图和 Codex 的版本、复现步骤及错误提示。截图请先遮住项目名、路径和私人对话。

树形浏览的灵感来自 [KnowledgeFlow](https://github.com/whatoas/KnowledgeFlow)。枝图独立实现了 Codex 会话读取、分支创建和自动命名。

## 开源许可证

枝图采用 [MIT 许可证](LICENSE)。Copyright © 2026 Magician026。
