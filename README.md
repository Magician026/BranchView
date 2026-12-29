English | [简体中文](README.zh-CN.md)

<div align="center">

# BranchView · 枝图

**See every Codex conversation branch in one tree.**

Find the sentence that started a branch. Quote an earlier reply to try a different approach.

Native Swift shell · 15 MB ZIP · No Python setup · Local, read-only browsing · Opt-in local AI naming

[![version](https://img.shields.io/badge/version-v1.4.0-167567)](https://github.com/Magician026/BranchView/releases/tag/v1.4.0)
[![macOS 13+](https://img.shields.io/badge/macOS-13%2B-315775)](#install)
[![Apple Silicon](https://img.shields.io/badge/Apple-Silicon-3f5263)](native/Info.plist)
[![Tests](https://github.com/Magician026/BranchView/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/Magician026/BranchView/actions/workflows/test.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-167567)](LICENSE)

[Try the live demo](https://magician026.github.io/BranchView/?lang=en) · [Download v1.4.0](https://github.com/Magician026/BranchView/releases/tag/v1.4.0) · [Report a bug](https://github.com/Magician026/BranchView/issues/new/choose)

</div>

Was it *Faster search (2)* or *Faster search (3)* where you tried caching? Follow the branch back to “We send the same query twice.”

![Trace a cache experiment back to the words that started it](docs/overview.en.svg)

## Quote a turn and fork

**Go back to turn 3 without losing turns 4 and 5.** This [13-second recording](https://magician026.github.io/BranchView/quoting.en.mp4) uses fictional chats.

https://github.com/user-attachments/assets/dd958066-00d6-45a3-8a56-90fd1a963cc0

1. Open **Full conversation**. In turn 3, select “We send the same query twice.”
2. Choose **Quote and fork** and check the source turn.
3. Click **Preview fork** in the [browser demo](https://magician026.github.io/BranchView/?lang=en) or **Create and open** in the Mac app.

The new branch keeps turns 1–3, including the full third reply. Turns 4 and 5 stay in the original chat. In Codex, edit the quoted text and send it when you’re ready.

<details>
<summary>What gets copied, and what if the quote is missing?</summary>

- Select up to 2,000 characters in a single message. Inherited text forks from the conversation that owns it.
- Active turns and turns without reliable IDs are view-only. If confirmation times out, refresh before trying again.
- The new thread uses the same working directory. BranchView does not create a Git worktree.
- If Codex opens without the draft, copy the quote from the branch details.

</details>

## Try it in your browser

[Open the interactive demo](https://magician026.github.io/BranchView/?lang=en) and click **Try quote-to-fork** to jump to the selected sentence. It uses fictional chats, never reads your local Codex data, and resets on reload. [中文版演示](https://magician026.github.io/BranchView/?lang=zh)

## What it does

- **Browse by project.** See the main thread, siblings and descendants. Chats without a confirmed project stay in an unassigned group.
- **Trace a fork.** Read the full conversation and find the turn where the paths split. Inferred fork points are marked.
- **Continue in Codex.** Start from a quote or the end of a thread. Both work without a model.
- **Make branches easier to find.** Turn on [local AI naming](#automatic-naming) to replace numbered defaults.

The interface supports English and Simplified Chinese, with light, dark and system themes. Screenshots use fictional chats.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/dark.en.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/light.en.png">
  <img src="docs/light.en.png" alt="BranchView in a light theme">
</picture>

[Dark theme](docs/dark.en.png) · [Branch details](docs/inspector.en.png) · [Full conversation](docs/conversation.en.png) · [中文截图](README.zh-CN.md#从一句话开出新分支)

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

**Off by default**, including upgrades from v1.3. Browsing and forking work without AI.

Open [**Auto naming**](docs/naming.en.png) in the sidebar, choose a local service and an installed model, then switch it on. Titles follow the language of new questions in each branch. You can also choose English or Simplified Chinese explicitly.

| In Codex | What happens |
| --- | --- |
| Confirmed default title | Existing and future branches can be renamed, e.g. *Faster search (2)* → *Search cache · Reuse results*. |
| Manual or uncertain title | Stays as it is. Archived chats and branches without a new question are also skipped. |
| Restored title | Choose **Restore and keep** in the naming history to prevent future renaming. |

**To stop automatic naming**, turn it off or quit with `⌘ Q`. Closing the window keeps it running.

<details>
<summary>Local models and the data they receive</summary>

Choose Ollama at `http://127.0.0.1:11434` or an OpenAI-compatible local server such as `http://127.0.0.1:1234/v1`. BranchView sends relevant excerpts and related titles to the selected loopback service. Check that the model runs locally and the server does not forward requests to a cloud service.

</details>

## Navigation

| Shortcut | Action |
| --- | --- |
| `⌘ F` | Search projects, titles and quotes |
| Arrow keys | Follow the tree |
| `+` / `-` / `0` | Zoom in, zoom out or fit the tree |
| `Esc` | Dismiss details |

Change the theme and language at the bottom of the sidebar. For older forks without an explicit marker, BranchView compares shared messages to infer the source.

## Privacy and data boundaries

BranchView reads local Codex indexes, project metadata, and conversation records from `~/.codex`. It does not upload them, read cloud-only conversations, or store attachments as a second copy. Transcript text is displayed locally and tool logs are excluded.

Creating a branch, filling its project, and changing a title call the local Codex app-server. A quote is passed to Codex through a local `codex://` link. These operations change Codex data only when you choose the corresponding action.

BranchView stores naming history and quote locations in `~/Library/Application Support/枝图/titles.json`. That file can contain private titles and excerpts. Keep it private and do not attach it to a public issue.

## Build and test

[GitHub Actions](https://github.com/Magician026/BranchView/actions/workflows/test.yml) runs the offline Python tests on pushes and pull requests. Source builds need an Apple Silicon Mac, Xcode Command Line Tools and Python 3.14+ with `compression.zstd`.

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
