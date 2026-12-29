English | [简体中文](README.zh-CN.md)

<div align="center">

# BranchView · 枝图

**See every Codex conversation branch in one tree.**

Find where a branch came from, read the inherited context, and fork from a selected sentence.

[![version](https://img.shields.io/badge/version-v1.4.0-167567)](https://github.com/Magician026/BranchView/releases/tag/v1.4.0)
[![macOS 13+](https://img.shields.io/badge/macOS-13%2B-315775)](#install)
[![Apple Silicon](https://img.shields.io/badge/Apple-Silicon-3f5263)](native/Info.plist)
[![MIT license](https://img.shields.io/badge/license-MIT-167567)](LICENSE)

[Try the live demo](https://magician026.github.io/BranchView/) · [Download v1.4.0](https://github.com/Magician026/BranchView/releases/tag/v1.4.0) · [Report a bug](https://github.com/Magician026/BranchView/issues/new/choose)

</div>

![Trace a cache experiment back to the words that started it](docs/overview.en.svg)

Was it *Faster search (2)* or *Faster search (3)* where you tried caching? BranchView groups your chats by Codex project and shows the words that led to each fork. Follow the line back to “We send the same query twice.”

## Try it in your browser

[Explore a sample project](https://magician026.github.io/BranchView/). It contains fictional conversations only. Click **Try quote-to-fork** to start with a selected sentence. Preview the new branch, then reload to reset it. Nothing is installed, and no local Codex data is read. Use `?lang=zh` for the Chinese demo.

## What it does

- Shows roots, descendants, sibling branches, and the source turn when it can be verified.
- Groups conversations by the project Codex assigns to them, with an unassigned group when the project cannot be confirmed.
- Opens a full local transcript and preserves all turns through the selected fork point.
- Lets you select text from one completed turn and create a Codex branch with that text ready to edit and send.
- Creates a branch from the end of a conversation when you need to continue with the existing context.
- Uses a light theme, dark theme, or the macOS appearance setting. The interface is available in English and Simplified Chinese.
- Can optionally summarize branch-only content with a local Ollama model or another loopback OpenAI-compatible endpoint. Automatic naming is off by default.

## Quote a turn and fork

Suppose you’re five turns into a chat about performance. Open **Full conversation**, select “We send the same query twice” in turn 3 and choose **Quote and fork**. Confirm the source and open the new chat in Codex.

**The fork keeps turns 1–3, including the entire third reply.** Turns 4 and 5 stay in the original chat. The new thread uses the same working directory without creating a Git worktree. BranchView tries to prefill the quote. Edit it and send it yourself. If the draft is missing, copy the quote from the branch details.

Select up to 2,000 characters within one message. Inherited text forks from the conversation that owns it. Active turns and turns without reliable IDs are view-only. If confirmation times out, refresh before trying again.

[Try this example in your browser →](https://magician026.github.io/BranchView/?lang=en)

These screenshots show the app interface with fictional conversations.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/dark.en.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/light.en.png">
  <img src="docs/light.en.png" alt="BranchView in a light theme">
</picture>

More views are available in [dark theme](docs/dark.en.png), [branch details](docs/inspector.en.png), and [full conversation](docs/conversation.en.png). Chinese screenshots are available as [light](docs/light.png) and [dark](docs/dark.png).

## Install

BranchView v1.4.0 targets Apple Silicon Macs running macOS 13 or later. The release package includes a relocatable CPython 3.14.4 runtime, so a separate Python installation is not required. Codex Desktop must be installed and have local conversations available.

### Homebrew Cask

```sh
brew install --cask Magician026/tap/branchview
```

The tap source is [Magician026/homebrew-tap](https://github.com/Magician026/homebrew-tap). Homebrew installation does not make the app Apple-notarized.

### Direct download

Download [BranchView-1.4.0-macOS-arm64.zip](https://github.com/Magician026/BranchView/releases/download/v1.4.0/BranchView-1.4.0-macOS-arm64.zip), verify its SHA-256 against `SHA256SUMS.txt` on the release page, unzip it, and move `BranchView.app` to Applications. Quit an older BranchView window with `⌘ Q` before upgrading.

The package is ad-hoc signed and is not notarized by Apple. If macOS blocks a verified download, first open **System Settings → Privacy & Security**, review the warning, and use **Open Anyway** only when you trust the source and the checksum matches. Apple documents this flow in [Safely open apps on your Mac](https://support.apple.com/en-us/102445). If the only remaining issue is developer verification, the following optional command removes quarantine for this verified app only. Stop if macOS reports malware, damage or tampering.

```sh
xattr -dr com.apple.quarantine /Applications/BranchView.app
```

## Automatic naming

**Off by default, including upgrades from v1.3.** Browsing and forking need no model. Open **Auto naming** in the sidebar, select a service and installed model, choose a language and turn on the switch. By default, the new requests in each branch determine English or Chinese. You can override that choice.

Once enabled, BranchView **renames existing and future branches in Codex**, for example *Search cache · Reuse results*. It checks the title history and skips manual edits, uncertain matches, archived chats and branches without a new question. Restore an original title in the naming history to keep it permanently. Closing the window leaves the watcher running. Quit with `⌘ Q` to stop it.

Use Ollama at `http://127.0.0.1:11434` or an OpenAI-compatible local server such as `http://127.0.0.1:1234/v1`. BranchView sends relevant excerpts and related titles to that loopback HTTP service. Choose a model that runs locally and check that your server does not forward requests to a cloud model.

## Navigation

Use `⌘ F` to search projects, titles and quotes, arrow keys to follow the tree, `+` and `-` to zoom, `0` to fit and `Esc` to dismiss details. Change the theme and language at the bottom of the sidebar. If an older fork lacks an explicit marker, BranchView compares shared messages and labels the inferred source.

## Privacy and data boundaries

BranchView reads local Codex indexes, project metadata, and conversation records from `~/.codex`. It does not upload them, read cloud-only conversations, or store attachments as a second copy. Transcript text is displayed locally and tool logs are excluded.

Creating a branch, filling its project, and changing a title call the local Codex app-server. A quote is passed to Codex through a local `codex://` link. These operations change Codex data only when you choose the corresponding action.

BranchView stores naming history and quote locations in `~/Library/Application Support/枝图/titles.json`. That file can contain private titles and excerpts. Keep it private and do not attach it to a public issue.

## Build and test

Source builds need an Apple Silicon Mac, Xcode Command Line Tools and Python 3.14+ with `compression.zstd`.

```sh
git clone https://github.com/Magician026/BranchView.git
cd BranchView
python3 -B -m unittest discover -s tests -v
./build.sh
open ../BranchView.app
```

For a release build, install `uv` and fetch the pinned runtime. Set `BRANCHVIEW_OUTPUT` to change the output directory.

```sh
BRANCHVIEW_RUNTIME_ROOT="$PWD/build" ./scripts/fetch_runtime.sh
BRANCHVIEW_PYTHON_RUNTIME="$PWD/build/uv-python/cpython-3.14.4-macos-aarch64-none" BRANCHVIEW_REQUIRE_RUNTIME=1 ./build.sh
```

The UI tests use fictional data. Install Node.js and point `CHROME_PATH` to the Chromium executable.

```sh
npm install --no-save --no-package-lock playwright-core@1.59.1
node tests/ui-smoke.cjs
node tests/settings-smoke.cjs
python3 demo/build.py
node tests/demo-smoke.cjs
```

With a compatible Codex CLI, prefix the Python test command with `BRANCHVIEW_FORK_TEST=1` to verify persistent forks inside a disposable `CODEX_HOME`. No model call is needed. Local index and app-server formats may vary across Codex versions.

## Roadmap

Shipped in v1.4.0

- Project-grouped branch tree, transcript reader, quote-to-fork, and end-of-thread fork
- English and Simplified Chinese UI with light and dark themes
- Opt-in local automatic naming with Ollama and OpenAI-compatible loopback models
- Self-contained Apple Silicon package and synthetic browser demo

Under consideration

- Intel and universal macOS builds
- Export one branch path as Markdown
- Compare sibling branches and show their first divergence
- Read-only import adapters for Claude Code and OpenCode logs

Ideas and bug reports are welcome in [GitHub Issues](https://github.com/Magician026/BranchView/issues). Product discussion is available in [GitHub Discussions](https://github.com/Magician026/BranchView/discussions).

## Origin and license

The tree-view idea was inspired by [KnowledgeFlow](https://github.com/whatoas/KnowledgeFlow). BranchView independently implements local Codex reading, branch creation, project grouping, and optional naming.

Released under the [MIT License](LICENSE). Copyright © 2026 Magician026.
