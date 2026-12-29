# 枝图 · BranchView

在 Mac 上浏览 Codex 的真实会话分支。选一条主线，就能看到它在哪一轮分叉、每条支线从哪句话开始，以及后来又分出了哪些对话。

[下载 Apple Silicon 版](https://github.com/Magician026/BranchView/releases/latest) · [查看分叉详情](docs/inspector.png) · [从源码构建](#从源码构建)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/dark.png">
  <img src="docs/light.png" alt="城市漫游指南的五条分支，地图、路线和排版三条路径使用不同的连线颜色">
</picture>

[浅色全景](docs/light.png) · [深色全景](docs/dark.png)　截图均使用虚构的演示数据。

## 开始使用

1. 在本机打开过 Codex 桌面端并创建过分支。枝图读取当前用户的 `~/.codex`，只显示有分支的对话组。
2. 使用支持 `compression.zstd` 的 Python 3.14 或更高版本。已在 Apple Silicon Mac 上使用 Homebrew Python 3.15 和 Codex CLI `0.180.0-alpha.5.1` 验证。应用会查找 `/opt/homebrew/bin` 和 `/usr/local/bin` 下的 Python。
3. 下载 Release 中的 ZIP，解压后打开「枝图.app」。本地构建采用 ad-hoc 签名，没有 Apple 开发者公证。若系统限制下载版运行，可从源码在本机构建。

**自动命名默认开启，会更新符合条件的 Codex 原会话标题。** 命名需要本机运行 Ollama 并已有 `gpt-oss:20b`。如果只想浏览，点左下角「自动命名」关闭开关。没有本机模型也可以浏览分支树。

## 读懂一条分支

- **沿线查看**　墨绿色卡片是主线。直接从主线分出的不同路径有各自的颜色，后续分支沿用该色。悬停卡片，经过的连线会高亮，其他路径淡出。
- **核对前后两句话**　点击分支卡片，右侧按顺序显示分叉前的原话、分支首问和最近提问。点击父会话名称回到上一级，或点「在 Codex 打开」继续对话。
- **快速定位**　按 `⌘ F` 搜标题、项目名、命名摘要、分叉原话、首问或最近提问。用方向键在父子和同级间移动，`Esc` 收起详情。左侧可按最近更新或分支数量排序。
- **调整画布**　大树会自动压缩卡片。拖动空白处平移，按 `+` 或 `-` 缩放，按 `0` 回到全景。工具栏可切换横向和纵向布局。
- **切换外观**　用侧栏底部的「系统 / 浅色 / 深色」或 macOS 菜单栏的「显示」切换。外观偏好保存在当前用户的 macOS 设置中。默认跟随系统。

![深色模式下的分叉原话与首问](docs/inspector.png)

## 自动命名与恢复

应用运行时约每 25 秒检查一次。关闭窗口后仍会运行，点 Dock 图标可以重新显示窗口。按 `⌘ Q` 退出后暂停，下一次打开时补查。没有添加登录启动项。

- 只处理创建时先继承父标题、随即获得编号且后来没有改过名的分支，例如「论文图表 (2)」。核对创建时间和命名历史，跳过已归档、手动改过、历史不足或没有新提问的分支。
- 本机模型只接收摘录，包括分支的首问、最近几次要求和最近回答，以及用于理解指代的父标题、分叉片段和同级标题。请求发往本机 `127.0.0.1:11434`，不会在对话里添加整理消息。
- 写入前后都通过 Codex app-server 核对标题。标题可能有概括偏差，打开「自动命名」可查看记录、重试或恢复原名。恢复后不再自动修改。也可以在 Codex 里自行重新命名。

## 数据边界

枝图只读本机的会话索引、分支元数据和消息记录，包括压缩历史。主线和分支按 Codex 保存的关系连接。新版记录提供分叉位置，旧记录按消息编号、发言人和正文逐条比对共同前缀，推断出的分叉点会标明来源。并行代理不会作为独立分支列出，用户从子任务创建的会话会保留来源。

数据库和日志不随安装包分发。原名、新名、摘要和恢复状态保存在 `~/Library/Application Support/枝图/titles.json`，其中可能包含私人会话信息。请保留此文件以便恢复原名。应用不另存完整对话。只在云端或其他设备上的会话不会显示。若 Codex 改变本地索引格式或命名时序，读取或识别规则可能需要更新。

## 从源码构建

使用 Apple Silicon Mac 和包含 Swift 编译器的 Xcode Command Line Tools。构建目标为 macOS 13 及以上，实测系统为 macOS 27.0.1。先退出旧版枝图，再在仓库根目录运行以下命令。

```sh
python3 -I -c "from compression import zstd"
python3 -B -m unittest discover -s tests -v
./build.sh
open ../枝图.app
```

可用 `BRANCHVIEW_OUTPUT` 指定输出目录。前端测试使用 Node.js 和 Playwright，仅加载虚构数据。将 `CHROME_PATH` 指向本机 Chromium 可执行文件，或使用 Playwright 已安装的 Chromium。

```sh
npm install --no-save --no-package-lock playwright-core@1.59.1
node tests/ui-smoke.cjs
```

`reader.py` 读取分叉，`naming.py` 识别默认名并调用本机模型，`codex_api.py` 处理标题读写，`server.py` 负责轮询和恢复。界面在 `web/`，原生窗口在 `native/`。

树形浏览的想法来自 [KnowledgeFlow](https://github.com/whatoas/KnowledgeFlow)。枝图独立实现了 Codex 数据读取、macOS 窗口和自动命名。
