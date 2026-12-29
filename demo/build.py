"""Build a static, synthetic-only copy of the viewer. Never package local user files."""
from pathlib import Path
import shutil
import sys

demo = Path(__file__).resolve().parent
web = demo.parent / "web"
out = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else demo.parent / "dist"
out.mkdir(parents=True, exist_ok=True)
for filename in ("style.css", "app.js", "conversation.js", "i18n.js"):
    shutil.copyfile(web / filename, out / filename)
for filename in ("demo.css", "demo.js"):
    shutil.copyfile(demo / filename, out / filename)
shutil.copyfile(demo.parent / "docs" / "social-preview.png", out / "social-preview.png")
html = (web/"index.html").read_text()
assert html.count('<script src="i18n.js"') == 1
html = html.replace('<title>枝图 · BranchView</title>', '''<title>BranchView · Interactive Codex branch demo</title>
  <meta name="description" content="Explore a sample Codex chat. Pick a reply, highlight a sentence and preview a new branch. Nothing is installed or connected.">
  <meta property="og:image" content="https://magician026.github.io/BranchView/social-preview.png">
  <meta property="og:title" content="BranchView · Try a Codex conversation tree">
  <meta name="twitter:card" content="summary_large_image">''')
html = html.replace('<script src="i18n.js"', '''<link rel="stylesheet" href="demo.css">
  <script src="demo.js" defer></script>
  <script src="i18n.js"''')
html = html.replace('<body>', '''<body>
  <div id="demo-banner">
    <strong id="demo-flag"></strong><span id="demo-info"></span>
    <button id="demo-try"></button>
    <nav><button id="demo-reset"></button><button id="demo-lang"></button>
      <a href="https://github.com/Magician026/BranchView" target="_blank" rel="noreferrer">GitHub ↗</a></nav>
  </div>''')
(out/"index.html").write_text(html)
(out/".nojekyll").touch()
