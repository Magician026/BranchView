[English](README.md) | 简体中文

<div align="center">

# 枝图 · BranchView

**一张图，看清 Codex 里的对话分支。**

按项目整理主线与分支，找到分叉发生的轮次，也可以从一句原话继续提问。

[![版本](https://img.shields.io/badge/version-v1.4.0-167567)](https://github.com/Magician026/BranchView/releases/tag/v1.4.0)
[![macOS 13+](https://img.shields.io/badge/macOS-13%2B-315775)](#安装)
[![Apple Silicon](https://img.shields.io/badge/Apple-Silicon-3f5263)](native/Info.plist)
[![MIT 许可证](https://img.shields.io/badge/license-MIT-167567)](LICENSE)

[打开在线演示](https://magician026.github.io/BranchView/?lang=zh) · [下载 v1.4.0](https://github.com/Magician026/BranchView/releases/tag/v1.4.0) · [提交问题](https://github.com/Magician026/BranchView/issues/new/choose)

</div>

![从第 3 轮的原话找到缓存分支](docs/overview.svg)

侧栏里有「搜索页提速 (2)」「搜索页提速 (3)」，哪条在聊缓存？在枝图里，沿着连线就能找到第 3 轮的「同一个关键词会重复请求。」点开卡片，还能看到这条分支里问的第一个问题。

## 在线试用

[打开虚构数据演示](https://magician026.github.io/BranchView/?lang=zh)，点击「试试划词分支」，选中一句话并预览子分支。演示只使用虚构会话，不安装程序，也不会读取本机 Codex 数据。

## 功能

- 展示主线、后代、同级分支，以及分叉发生的具体轮次。
- 按 Codex 项目归类。无法确认项目的会话会进入「未归入项目」。
- 打开本机完整对话，保留分叉位置之前的全部轮次。
- 从已完成轮次中划选一句话，创建一条可在 Codex 继续编辑和发送的新分支。
- 从会话末尾分叉，保留已有上下文。
- 支持浅色、深色和跟随 macOS 外观，也支持简体中文与 English。
- 可用 Ollama 或兼容 OpenAI 接口的本机服务概括分支内容。自动命名默认关闭。

## 从一句话开出新分支

<p align="center">
  <img src="docs/quoting.gif" width="800" alt="在虚构 Codex 对话中选中一句话并创建分支">
</p>

假设你已经聊到第 5 轮，正在改列表渲染，却想回头试试缓存。打开「完整对话」，在第 3 轮划选原句，点「引用并分支」，核对来源后再点「创建并打开」。

新分支保留**第 1 到第 3 轮的完整对话**。后两轮留在原会话里。枝图会尝试将原句预填到 Codex，等你编辑和发送。若输入框里没有原句，在分支详情点「复制引用」。新会话沿用原工作目录，不会创建 Git 工作树。

每次可在一条消息内选取最多 2,000 个字符。选中继承来的消息时，分支挂在原话所属的会话下。进行中或无法确认轮次的消息只能阅读。若创建结果未确认，请先刷新，避免重复创建。

动图和截图均使用虚构数据。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/light.png">
  <img src="docs/light.png" alt="浅色主题下的枝图">
</picture>

还可以查看[深色主题](docs/dark.png)、[分支详情](docs/inspector.png)和[完整对话](docs/conversation.png)。

## 安装

v1.4.0 适用于 Apple Silicon Mac 和 macOS 13 及以上版本。安装包内含 CPython 3.14.4，不需要另外安装 Python。需要先安装 Codex Desktop，并且本机有可读取的对话。

### Homebrew Cask

```sh
brew install --cask Magician026/tap/branchview
```

Tap 源码见 [Magician026/homebrew-tap](https://github.com/Magician026/homebrew-tap)。通过 Homebrew 安装不会让应用获得 Apple 公证。

### 直接下载

从 [BranchView-1.4.0-macOS-arm64.zip](https://github.com/Magician026/BranchView/releases/download/v1.4.0/BranchView-1.4.0-macOS-arm64.zip) 下载，使用发布页的 `SHA256SUMS.txt` 核对 SHA-256，解压后把 `BranchView.app` 移到「应用程序」。升级前先用 `⌘ Q` 退出旧版枝图。

安装包采用 ad-hoc 签名，未经 Apple 公证。如果 macOS 拦截了已核对来源和哈希的下载，请先打开「系统设置 → 隐私与安全性」，确认警告内容，再按 Apple 的[安全打开 Mac 应用说明](https://support.apple.com/en-us/102445)使用「仍要打开」。如果来源和校验和都已核准，仍遇到开发者验证拦截，以下可选命令只移除这个应用的隔离标记。遇到损坏、篡改或恶意软件警告时请停止，切勿执行。

```sh
xattr -dr com.apple.quarantine /Applications/BranchView.app
```

## 自动命名

**默认关闭，旧版升级也需重新选择。** 看图、阅读和新建分支都不需要模型。点左下角「自动命名」，选取本机服务、已安装模型及语言，再打开开关。默认根据分支新提问识别中英文，也可以固定语言。

开启后会**直接修改 Codex 中已有和新建分支的标题**，例如「缓存 · 复用搜索结果」。枝图会核对标题历史，跳过手动改过、来源不明、已归档或还没有新提问的会话。可在命名记录中恢复原名，恢复后不再改写。关闭窗口后仍会检查，按 `⌘ Q` 退出后暂停。

支持 Ollama（默认 `http://127.0.0.1:11434`）及兼容 OpenAI 的本机服务（示例 `http://127.0.0.1:1234/v1`）。枝图只向本机回环地址发起 HTTP 请求。模型会收到必要的对话摘录、父标题和同级标题。请确认所选模型在本地推理，服务没有启用云端转发。

## 快捷操作

用 `⌘ F` 搜索项目、标题和原话。方向键沿树移动，`+`、`-` 缩放，`0` 显示全图，`Esc` 关闭详情。侧栏底部可以切换外观和语言。旧记录缺少分叉标记时，枝图会比较共同消息，并标出推断来源。

## 隐私与数据边界

枝图读取 `~/.codex` 中的本机索引、项目设置和会话记录，不上传这些数据，不读取仅存在云端的对话，也不会复制附件。阅读页只显示文字消息，不包含工具日志。

创建分支、补充项目归属和修改标题会调用本机 Codex app-server。引用原句通过本机 `codex://` 链接交给 Codex。只有你选择相应操作时，才会改变 Codex 数据。

枝图会在 `~/Library/Application Support/枝图/titles.json` 保存命名历史和引用定位，可能包含私人标题与摘录。请妥善保管，不要把它附到公开 Issue 中。

## 构建与测试

源码构建需要 Apple Silicon Mac、Xcode 命令行工具和支持 `compression.zstd` 的 Python 3.14+。

```sh
git clone https://github.com/Magician026/BranchView.git
cd BranchView
python3 -B -m unittest discover -s tests -v
./build.sh
open ../BranchView.app
```

发布包使用 `uv` 下载固定版本的运行时。`BRANCHVIEW_OUTPUT` 可指定输出目录。

```sh
BRANCHVIEW_RUNTIME_ROOT="$PWD/build" ./scripts/fetch_runtime.sh
BRANCHVIEW_PYTHON_RUNTIME="$PWD/build/uv-python/cpython-3.14.4-macos-aarch64-none" BRANCHVIEW_REQUIRE_RUNTIME=1 ./build.sh
```

前端测试使用虚构数据。请安装 Node.js，将 `CHROME_PATH` 指向 Chromium 可执行文件。

```sh
npm install --no-save --no-package-lock playwright-core@1.59.1
node tests/ui-smoke.cjs
node tests/settings-smoke.cjs
python3 demo/build.py
node tests/demo-smoke.cjs
```

安装兼容的 Codex CLI 后，可在测试命令前加 `BRANCHVIEW_FORK_TEST=1`，在临时 `CODEX_HOME` 中验证真实分叉。无需调用模型。Codex 版本变化可能影响本机索引和接口。

## Roadmap

v1.4.0 已完成

- 按项目分组的分支树、完整对话阅读、划词分支和末尾分支
- 简体中文与 English 界面、浅色与深色主题
- 支持 Ollama 和本机 OpenAI-compatible 模型的可选自动命名
- Apple Silicon 自包含安装包和虚构数据在线演示

后续考虑

- Intel 与 Universal macOS 构建
- 将单条分支路径导出为 Markdown
- 对比同级分支并标出首次分叉
- 只读导入 Claude Code 与 OpenCode 日志

欢迎在 [GitHub Issues](https://github.com/Magician026/BranchView/issues) 报告问题，也可以在 [GitHub Discussions](https://github.com/Magician026/BranchView/discussions) 讨论功能。

## 来源与许可证

树状浏览的灵感来自 [KnowledgeFlow](https://github.com/whatoas/KnowledgeFlow)。枝图独立实现 Codex 本地读取、分支创建、项目归类和可选命名。

本项目采用 [MIT 许可证](LICENSE)。Copyright © 2026 Magician026。
