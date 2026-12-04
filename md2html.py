#!/usr/bin/env python3
"""md2html.py — 把 Markdown 转成「单文件 HTML」：CSS 内嵌、零外部依赖、中文排版、打印友好。

用法:
    python3 md2html.py 输入.md [-o 输出.html] [--title 覆盖标题] [--kicker 眉题]

依赖: python3 + markdown + pygments（均为纯 Python，无网络、无外部资源）。

变更记录:
    2.3  2026-12-02  mermaid 支持（gzip 内联，约 1.3MB）；TOC 侧栏断点 1700→1400；
                     滚动进度条；窄屏（≤900px）目录抽屉；alert 多块解析修复；
                     产物内加第三方组件 MIT 署名（mermaid / github-markdown-css）
    2.2  2026-10-20  基线版本（此前历史未记录）
"""

from __future__ import annotations

__version__ = "2.5"


def _build_id() -> str:
    """脚本内容的 sha256 前 8 位：改代码就变，不依赖人记得升版本号。"""
    import hashlib
    from pathlib import Path as _P
    try:
        return hashlib.sha256(_P(__file__).read_bytes()).hexdigest()[:8]
    except Exception:  # noqa: BLE001
        return "unknown"


__build__ = _build_id()

import argparse
import html as htmlmod
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

try:
    from zoneinfo import ZoneInfo

    TZ = ZoneInfo("Asia/Shanghai")
except Exception:  # pragma: no cover
    TZ = None

import markdown


CSS = r"""
:root {
  --bg: #ffffff;
  --fg: #1f2328;
  --muted: #59636e;
  --border: #d8dee4;
  --soft: #f6f8fa;
  --row-alt: #fbfcfd;
  --accent: #0969da;
  --code-bg: #f6f8fa;
  --inline-code-bg: #eff1f3;
  --tok-k: #cf222e;
  --tok-s: #0a3069;
  --tok-m: #0550ae;
  --tok-f: #8250df;
  --tok-b: #953800;
  --tok-c: #6e7781;
  --tok-o: #0550ae;
  --tok-n: #24292f;
  --tok-nt: #116329;
  --max: 46rem;
}

@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0d1117;
    --fg: #e6edf3;
    --muted: #9198a1;
    --border: #30363d;
    --soft: #151b23;
    --row-alt: #11161d;
    --accent: #4493f8;
    --code-bg: #151b23;
    --inline-code-bg: #262c36;
    --tok-k: #ff7b72;
    --tok-s: #a5d6ff;
    --tok-m: #79c0ff;
    --tok-f: #d2a8ff;
    --tok-b: #ffa657;
    --tok-c: #8b949e;
    --tok-o: #79c0ff;
    --tok-n: #e6edf3;
    --tok-nt: #7ee787;
  }
}

* { box-sizing: border-box; }

html { -webkit-text-size-adjust: 100%; }

@media (prefers-reduced-motion: no-preference) {
  html { scroll-behavior: smooth; }
}

body {
  margin: 0;
  background: var(--bg);
  color: var(--fg);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans",
    "Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC", "Microsoft YaHei",
    "Hiragino Sans GB", "WenQuanYi Micro Hei", sans-serif;
  font-size: 16px;
  line-height: 1.8;
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
  font-synthesis: none;
}

.page {
  max-width: var(--max);
  margin: 0 auto;
  padding: 56px 24px 72px;
}

/* ---------- 文档头 ---------- */
.doc-head {
  margin: 0 0 2.2em;
  padding-bottom: 1.2em;
  border-bottom: 2px solid var(--border);
}
.doc-kicker {
  font-size: 0.76em;
  font-weight: 600;
  letter-spacing: 0.14em;
  color: var(--muted);
  margin: 0 0 0.7em;
}
.doc-head h1 {
  margin: 0;
  font-size: 1.88em;
  font-weight: 700;
  line-height: 1.3;
  letter-spacing: 0.005em;
}

/* ---------- 正文排版 ---------- */
.doc-body > :first-child { margin-top: 0; }

h2, h3, h4 {
  line-height: 1.4;
  font-weight: 700;
  margin: 2.1em 0 0.7em;
}
h2 {
  font-size: 1.3em;
  padding-bottom: 0.32em;
  border-bottom: 1px solid var(--border);
}
h3 { font-size: 1.08em; }
h4 { font-size: 1em; color: var(--muted); }

p { margin: 0.85em 0; }

a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; text-underline-offset: 2px; }

strong { font-weight: 700; }

ul, ol { margin: 0.85em 0; padding-left: 1.55em; }
li { margin: 0.3em 0; }
li > ul, li > ol { margin: 0.3em 0; }
li::marker { color: var(--muted); }

hr {
  border: 0;
  border-top: 1px solid var(--border);
  margin: 2.4em 0;
}

/* ---------- 提示块（引用） ---------- */
blockquote {
  margin: 1.3em 0;
  padding: 0.85em 1.15em;
  background: var(--soft);
  border-left: 3px solid var(--accent);
  border-radius: 0 6px 6px 0;
}
blockquote p {
  margin: 0.25em 0;
  font-size: 0.94em;
}
blockquote p:first-child { margin-top: 0; }
blockquote p:last-child { margin-bottom: 0; }

/* ---------- 表格 ---------- */
.table-wrap {
  margin: 1.3em 0;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}
table {
  border-collapse: collapse;
  width: 100%;
  font-size: 0.93em;
  line-height: 1.62;
}
th, td {
  border: 1px solid var(--border);
  padding: 0.48em 0.75em;
  text-align: left;
  vertical-align: top;
}
th {
  background: var(--soft);
  font-weight: 700;
  white-space: nowrap;
}
tbody tr:nth-child(even) { background: var(--row-alt); }

/* ---------- 代码 ---------- */
code, pre, kbd {
  font-family: "JetBrains Mono", "Cascadia Code", "SFMono-Regular", Consolas,
    "Liberation Mono", Menlo, monospace;
}
:not(pre) > code {
  background: var(--inline-code-bg);
  padding: 0.14em 0.38em;
  border-radius: 4px;
  font-size: 0.86em;
  word-break: break-word;
}
pre {
  margin: 1.05em 0;
  padding: 0.9em 1.1em;
  background: var(--code-bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  overflow-x: auto;
  font-size: 0.855em;
  line-height: 1.62;
}
pre code {
  background: none;
  padding: 0;
  font-size: inherit;
  white-space: pre;
}
.codehilite, .highlight { margin: 1.05em 0; }
.codehilite pre, .highlight pre { margin: 0; }

/* Pygments token 配色（跟随主题变量） */
.highlight .c, .highlight .c1, .highlight .cm, .highlight .cs, .highlight .ch {
  color: var(--tok-c); font-style: italic;
}
.highlight .k, .highlight .kc, .highlight .kd, .highlight .kn,
.highlight .kp, .highlight .kr, .highlight .kt { color: var(--tok-k); }
.highlight .s, .highlight .s1, .highlight .s2, .highlight .sb, .highlight .sc,
.highlight .sd, .highlight .se, .highlight .sh, .highlight .si, .highlight .sx,
.highlight .sr, .highlight .ss, .highlight .sa { color: var(--tok-s); }
.highlight .m, .highlight .mi, .highlight .mf, .highlight .mh, .highlight .mo { color: var(--tok-m); }
.highlight .nf, .highlight .fm { color: var(--tok-f); }
.highlight .nb, .highlight .bp { color: var(--tok-b); }
.highlight .nn, .highlight .nc { color: var(--tok-f); }
.highlight .o, .highlight .ow { color: var(--tok-o); }
.highlight .nv, .highlight .vg, .highlight .vi { color: var(--tok-b); }
.highlight .nt { color: var(--tok-nt); }
.highlight .n, .highlight .p, .highlight .w { color: var(--tok-n); }

/* ---------- 目录 ---------- */
.toc {
  margin: 0 0 2.4em;
  padding: 1em 1.2em;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--soft);
  font-size: 0.92em;
}
.toc .toctitle {
  display: block;
  font-size: 0.86em;
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--muted);
  margin-bottom: 0.55em;
}
.toc > ul { margin: 0; padding-left: 0; list-style: none; }
.toc > ul > li { margin: 0.3em 0; }
.toc ul ul { margin: 0.25em 0 0.35em 0; padding-left: 1.1em; list-style: none; }
.toc a { color: var(--fg); }
.toc a:hover { color: var(--accent); }

/* ---------- 页脚 ---------- */
.doc-foot {
  margin-top: 3.2em;
  padding-top: 1em;
  border-top: 1px solid var(--border);
  color: var(--muted);
  font-size: 0.8em;
  line-height: 1.7;
}
.doc-foot span + span::before { content: " · "; }

/* ---------- 窄屏 ---------- */
@media (max-width: 640px) {
  body { font-size: 15.5px; }
  .page { padding: 36px 18px 56px; }
  .doc-head h1 { font-size: 1.6em; }
  th { white-space: normal; }
}

/* ---------- 打印 / 存 PDF ---------- */
@media print {
  :root {
    --bg: #ffffff;
    --fg: #000000;
    --muted: #444444;
    --border: #bbbbbb;
    --soft: #f5f5f5;
    --row-alt: #ffffff;
    --accent: #000000;
    --code-bg: #f7f7f7;
    --inline-code-bg: #f0f0f0;
    --tok-k: #cf222e;
    --tok-s: #0a3069;
    --tok-m: #0550ae;
    --tok-f: #8250df;
    --tok-b: #953800;
    --tok-c: #6e7781;
    --tok-o: #0550ae;
    --tok-n: #000000;
    --tok-nt: #116329;
  }
  @page { size: A4; margin: 18mm 16mm; }
  body { font-size: 10.5pt; line-height: 1.6; }
  .page { max-width: none; padding: 0; }
  .doc-head { border-bottom-width: 1px; }
  pre { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  th, td { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  a { color: inherit; text-decoration: none; }
  h1, h2, h3, h4 { break-after: avoid; page-break-after: avoid; }
  pre, blockquote, table, tr, .toc { break-inside: avoid; page-break-inside: avoid; }
  .table-wrap { overflow: visible; }
}

/* 提示块 alert */
.markdown-alert {
  margin: 1.3em 0; padding: 0.85em 1.1em;
  border-left: 3px solid; border-radius: 0 6px 6px 0;
}
.markdown-alert-title { margin: 0 0 0.35em; font-weight: 700; font-size: 0.92em; }
.markdown-alert p:last-child { margin-bottom: 0; }
.markdown-alert-note { border-color: #0969da; background: #ddf4ff; }
.markdown-alert-tip { border-color: #1a7f37; background: #dafbe1; }
.markdown-alert-important { border-color: #8250df; background: #fbefff; }
.markdown-alert-warning { border-color: #9a6700; background: #fff8c5; }
.markdown-alert-caution { border-color: #cf222e; background: #ffebe9; }
@media (prefers-color-scheme: dark) {
  .markdown-alert-note { border-color: #1f6feb; background: #121d2f; }
  .markdown-alert-tip { border-color: #238636; background: #0f2417; }
  .markdown-alert-important { border-color: #8957e5; background: #1d1626; }
  .markdown-alert-warning { border-color: #9e6a03; background: #272115; }
  .markdown-alert-caution { border-color: #da3633; background: #2a1215; }
}
@media print {
  .markdown-alert { background: #fff !important; border-color: #999 !important; }
}

/* 脚注 */
.footnotes {
  margin-top: 2.4em; padding-top: 1em;
  border-top: 1px solid var(--border);
  font-size: 0.88em; color: var(--muted);
}
.footnotes ol { padding-left: 1.4em; }
.footnotes p { margin: 0.3em 0; }
.footnote-ref { font-size: 0.8em; }
"""

# theme=github：正文样式来自本地主题文件（模型不产出样式，0 token）
def resolve_themes_dir() -> Path:
    """主题查找顺序：$MD2HTML_THEMES -> ~/.config/md2html/themes -> 脚本同级 themes/"""
    import os
    cands = [
        Path(os.environ["MD2HTML_THEMES"]) if os.environ.get("MD2HTML_THEMES") else None,
        Path.home() / ".config" / "md2html" / "themes",
        Path(__file__).resolve().parent / "themes",
        Path(__file__).resolve().parent,  # 允许 github-markdown.css 与脚本同级
    ]
    for c in cands:
        if c and (c / "github-markdown.css").is_file():
            return c
    raise SystemExit("找不到主题文件 github-markdown.css（请运行 install.sh 或设置 MD2HTML_THEMES）")

GITHUB_LAYOUT_CSS = r"""
:root {
  --page-bg: #ffffff;
  --page-fg: #1f2328;
  --page-muted: #59636e;
  --page-border: #d1d9e0;
  --page-soft: #f6f8fa;
}
@media (prefers-color-scheme: dark) {
  :root {
    --page-bg: #0d1117;
    --page-fg: #e6edf3;
    --page-muted: #9198a1;
    --page-border: #3d444d;
    --page-soft: #151b23;
  }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
@media (prefers-reduced-motion: no-preference) {
  html { scroll-behavior: smooth; }
}
body {
  margin: 0;
  background: var(--page-bg);
  color: var(--page-fg);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans",
    "Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", "Hiragino Sans GB", sans-serif;
}
.container { max-width: 1012px; margin: 0 auto; padding: 40px 24px 72px; }
.doc-head { max-width: 964px; margin: 0 auto; padding-bottom: 14px; }
.doc-kicker {
  font-size: 12px; font-weight: 600; letter-spacing: 0.14em;
  color: var(--page-muted); margin: 0 0 8px;
}
.doc-head h1 { margin: 0; font-size: 30px; line-height: 1.3; font-weight: 600; }
.markdown-body { max-width: 964px; margin: 0 auto; padding: 0; }
.toc {
  max-width: 964px; margin: 0 auto 28px; padding: 12px 18px;
  border: 1px solid var(--page-border); border-radius: 6px;
  background: var(--page-soft); font-size: 13px; line-height: 1.85;
}
.toc .toctitle {
  display: block; font-size: 12px; font-weight: 600; letter-spacing: 0.08em;
  color: var(--page-muted); margin-bottom: 4px;
}
.toc ul { margin: 0; padding-left: 0; list-style: none; }
.toc ul ul { padding-left: 16px; }
.toc a { color: inherit; text-decoration: none; }
.toc a:hover { color: #0969da; text-decoration: underline; }
.doc-foot {
  max-width: 964px; margin: 48px auto 0; padding: 12px 0 0;
  border-top: 1px solid var(--page-border);
  color: var(--page-muted); font-size: 12px; line-height: 1.7;
}
.doc-foot span + span::before { content: " · "; }
@media (max-width: 640px) {
  .container { padding: 24px 16px 48px; }
  .doc-head h1 { font-size: 24px; }
}
@media print {
  @page { size: A4; margin: 16mm; }
  .container { padding: 0; }
  pre { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
}

/* Pygments token -> GitHub prettylights 变量（颜色跟随主题） */
.markdown-body .highlight :is(.c,.c1,.cm,.cs,.ch) { color: var(--color-prettylights-syntax-comment); font-style: italic; }
.markdown-body .highlight :is(.k,.kc,.kd,.kn,.kp,.kr,.kt,.o,.ow) { color: var(--color-prettylights-syntax-keyword); }
.markdown-body .highlight :is(.s,.s1,.s2,.sb,.sc,.sd,.se,.sh,.si,.sx,.sr,.ss,.sa) { color: var(--color-prettylights-syntax-string); }
.markdown-body .highlight :is(.m,.mi,.mf,.mh,.mo,.nb,.bp) { color: var(--color-prettylights-syntax-constant); }
.markdown-body .highlight :is(.nf,.fm,.nc,.nn) { color: var(--color-prettylights-syntax-entity); }
.markdown-body .highlight :is(.nv,.vg,.vi) { color: var(--color-prettylights-syntax-variable); }
.markdown-body .highlight :is(.nt) { color: var(--color-prettylights-syntax-entity-tag); }
"""

UI_CSS = r"""
/* ===== 三件套：代码复制 / 图片灯箱 / 宽屏悬浮目录 ===== */
pre { position: relative; }
.copy-btn {
  position: absolute; top: 8px; right: 8px; z-index: 2;
  padding: 2px 8px; font-size: 12px; line-height: 1.5;
  color: #57606a; background: #ffffff; border: 1px solid #d1d9e0;
  border-radius: 5px; cursor: pointer; opacity: 0.45;
}
pre:hover .copy-btn, .copy-btn:focus-visible { opacity: 1; }
.copy-btn.copied { color: #1a7f37; border-color: #1a7f37; }
@media (prefers-color-scheme: dark) {
  .copy-btn { color: #9198a1; background: #21262d; border-color: #3d444d; }
}
.img-overlay {
  position: fixed; inset: 0; z-index: 9999; display: none;
  align-items: center; justify-content: center; padding: 24px;
  background: rgba(0, 0, 0, 0.82); cursor: zoom-out;
}
.img-overlay.show { display: flex; }
.img-overlay img { max-width: 100%; max-height: 100%; border-radius: 4px; }
.markdown-body img, .doc-body img { cursor: zoom-in; }
@media (min-width: 1400px) {
  body.toc-side .toc {
    position: fixed; top: 88px; margin: 0;
    max-height: calc(100vh - 120px); overflow-y: auto;
    font-size: 13px; line-height: 1.55;
    scrollbar-width: thin;
  }
  body.toc-side .toc ul ul { padding-left: 10px; }
  body.toc-side.theme-github .toc {
    left: auto; right: calc(50vw + 500px);
    width: clamp(180px, calc(50vw - 520px), 360px);
  }
  body.toc-side.theme-custom .toc {
    left: auto; right: calc(50vw + 380px);
    width: clamp(180px, calc(50vw - 400px), 360px);
  }
}
@media print {
  .copy-btn, .img-overlay { display: none !important; }
  .toc { display: none !important; }
}
"""

TOOLBAR_CSS = r"""
/* ===== 滚动进度条 ===== */
.scroll-progress {
  position: fixed; top: 0; left: 0; height: 3px; width: 0; z-index: 200;
  background: var(--accent, var(--fgColor-accent, #0969da));
  pointer-events: none;
}
/* ===== 窄屏目录抽屉 ===== */
.toc-fab {
  display: none; position: fixed; right: 16px; bottom: 16px; z-index: 150;
  padding: 10px 16px; border-radius: 999px; cursor: pointer;
  font-size: 13px; line-height: 1;
  color: var(--fg, var(--fgColor-default, #1f2328));
  background: var(--bg, var(--bgColor-default, #ffffff));
  border: 1px solid var(--border, var(--borderColor-default, #d1d9e0));
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.12);
}
.toc-backdrop { display: none; position: fixed; inset: 0; z-index: 110; background: rgba(0, 0, 0, 0.45); }
@media (max-width: 900px) {
  .toc-fab { display: block; }
  .toc {
    display: block !important;
    position: fixed !important; top: 0 !important; left: 0 !important; bottom: 0;
    width: min(78vw, 320px); max-height: none !important; margin: 0 !important;
    padding: 24px 18px; overflow-y: auto; z-index: 120;
    background: var(--bg, var(--bgColor-default, #ffffff));
    border-right: 1px solid var(--border, var(--borderColor-default, #d1d9e0));
    transform: translateX(-100%); transition: transform 0.24s ease;
  }
  body.toc-open .toc { transform: translateX(0); }
  body.toc-open .toc-backdrop { display: block; }
}
@media (prefers-reduced-motion: reduce) { .toc { transition: none !important; } }
@media print {
  .scroll-progress, .toc-fab, .toc-backdrop { display: none !important; }
}
"""

TOOLBAR_JS = r"""
(function () {
  // 滚动进度条
  var bar = document.getElementById("scroll-progress");
  if (bar) {
    var upd = function () {
      var h = document.documentElement.scrollHeight - window.innerHeight;
      bar.style.width = (h > 0 ? Math.min(100, (window.scrollY / h) * 100) : 0) + "%";
    };
    window.addEventListener("scroll", upd, { passive: true });
    window.addEventListener("resize", upd);
    upd();
  }
  // 窄屏目录抽屉
  var fab = document.getElementById("toc-fab");
  var backdrop = document.getElementById("toc-backdrop");
  if (!fab) return;
  var close = function () { document.body.classList.remove("toc-open"); };
  fab.addEventListener("click", function () { document.body.classList.toggle("toc-open"); });
  if (backdrop) backdrop.addEventListener("click", close);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
  Array.prototype.forEach.call(document.querySelectorAll(".toc a"), function (a) {
    a.addEventListener("click", close);
  });
})();
"""

UI_JS = r"""
(function () {
  document.querySelectorAll("pre").forEach(function (pre) {
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "copy-btn"; btn.textContent = "复制";
    btn.addEventListener("click", function () {
      var code = pre.querySelector("code") || pre;
      var text = code.innerText;
      var done = function () {
        btn.textContent = "已复制"; btn.classList.add("copied");
        setTimeout(function () { btn.textContent = "复制"; btn.classList.remove("copied"); }, 1500);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () {});
      } else {
        var ta = document.createElement("textarea");
        ta.value = text; document.body.appendChild(ta); ta.select();
        try { document.execCommand("copy"); done(); } catch (e) {}
        document.body.removeChild(ta);
      }
    });
    pre.appendChild(btn);
  });

  var overlay = document.createElement("div");
  overlay.className = "img-overlay";
  var big = document.createElement("img");
  overlay.appendChild(big); document.body.appendChild(overlay);
  function close() { overlay.classList.remove("show"); }
  overlay.addEventListener("click", close);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
  document.querySelectorAll(".markdown-body img, .doc-body img").forEach(function (img) {
    img.addEventListener("click", function () { big.src = img.src; overlay.classList.add("show"); });
  });

  // 3) 演示模式：键盘翻屏
  if (document.body.classList.contains("type-deck")) {
    var slides = Array.prototype.slice.call(document.querySelectorAll(".doc-head, .slide"));
    var idx = 0;
    function go(n) {
      idx = Math.max(0, Math.min(slides.length - 1, n));
      slides[idx].scrollIntoView({ behavior: "smooth", block: "start" });
    }
    document.addEventListener("keydown", function (e) {
      if (["ArrowDown", "ArrowRight", "PageDown", " "].indexOf(e.key) >= 0) {
        e.preventDefault(); go(idx + 1);
      } else if (["ArrowUp", "ArrowLeft", "PageUp"].indexOf(e.key) >= 0) {
        e.preventDefault(); go(idx - 1);
      } else if (e.key === "Home") { e.preventDefault(); go(0); }
      else if (e.key === "End") { e.preventDefault(); go(slides.length - 1); }
    });
  }
})();
"""

TYPE_CSS = {
    "doc": "",
    "guide": "",
    "report": r"""
/* ===== report ===== */
.doc-meta {
  margin: 0.5em 0 0.15em;
  font-size: 0.86em;
  color: var(--page-muted, var(--muted));
  letter-spacing: 0.02em;
}
.type-report .doc-head h1 { font-size: 2.05em; }
.type-report .markdown-body { font-size: 15.5px; }
.type-report .markdown-body h2 { margin-top: 2.5em; }
.type-report .markdown-body table { font-size: 0.9em; }
""",
    "compare": r"""
/* ===== compare ===== */
.markdown-body table thead th {
  background: var(--page-soft, var(--soft));
  font-weight: 700;
  color: var(--page-fg, var(--fg));
}
.markdown-body table td:first-child {
  font-weight: 700;
  background: var(--page-soft, var(--soft));
  width: 28%;
}
.markdown-body table td:first-child code { font-weight: 400; }
.markdown-body > blockquote {
  border-left-width: 4px;
  background: var(--page-soft, var(--soft));
}
.markdown-body > blockquote p { font-size: 0.95em; }
""",
    "deck": r"""
/* ===== deck：一屏一节 ===== */
html, body { height: 100%; }
body.type-deck { overflow: hidden; }
.type-deck .page {
  max-width: none;
  height: 100vh;
  padding: 0;
  overflow-y: auto;
  scroll-snap-type: y mandatory;
}
.type-deck .doc-head,
.type-deck .slide {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 6vh 8vw;
  scroll-snap-align: start;
  position: relative;
}
.type-deck .toc, .type-deck .doc-foot { display: none; }
.type-deck .markdown-body { max-width: none; padding: 0; }
.type-deck .doc-head h1 { font-size: clamp(2rem, 5.5vw, 4rem); line-height: 1.2; }
.type-deck .slide h2 {
  margin-top: 0;
  font-size: clamp(1.3rem, 3vw, 2.2rem);
  border-bottom: 0;
}
.type-deck .slide { border-bottom: 1px solid var(--page-border, var(--border)); }
.type-deck .doc-kicker { font-size: 0.9em; }
.type-deck .doc-head::after {
  content: "↓ / 空格 / PageDown 翻页";
  margin-top: 2.4rem;
  font-size: 0.9rem;
  letter-spacing: 0.08em;
  color: var(--page-muted, var(--muted));
}
@media print {
  body.type-deck { overflow: visible; }
  .type-deck .page { height: auto; overflow: visible; }
  .type-deck .doc-head, .type-deck .slide { min-height: auto; break-after: page; }
  .type-deck .slide:last-child { break-after: auto; }
}
""",
}


def make_slides(body: str) -> str:
    parts = [p for p in re.split(r"(?=<h2)", body) if p.strip()]
    return "".join(f'<section class="slide">{p}</section>' for p in parts)


def _license_comment(theme: str, has_mermaid: bool) -> str:
    """随产物分发的第三方组件署名：MIT 要求副本中保留版权与许可声明。"""
    parts = []
    if theme == "github":
        parts.append("github-markdown-css (MIT) https://github.com/sindresorhus/github-markdown-css")
    if has_mermaid:
        parts.append("mermaid (MIT) https://github.com/mermaid-js/mermaid")
    if not parts:
        return ""
    return ("<!-- 本文件内含第三方组件（MIT 许可）：\n     "
            + "\n     ".join(parts)
            + "\n     版权归各自作者所有。-->\n")


HTML_TMPL = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="md2html.py (single-file, no external assets)">
{licenses}<title>{title}</title>
<style>{css}</style>
</head>
<body class="theme-{theme} type-{doc_type} toc-{toc_layout}">
<div class="scroll-progress" id="scroll-progress" aria-hidden="true"></div>
<div class="toc-backdrop" id="toc-backdrop"></div>
<main class="page">
<header class="doc-head">
<p class="doc-kicker">{kicker}</p>
<h1>{title}</h1>
{meta_block}
</header>
{toc}
<article class="{body_class}">
{body}
</article>
<footer class="doc-foot">
<span>来源：{source}</span><span>md2html v{version} · {build}</span><span>生成于 {date}</span><span>单文件离线可用，Ctrl+P 可打印或另存 PDF</span>
</footer>
</main>
<button type="button" class="toc-fab" id="toc-fab" aria-label="打开目录">目录</button>
{ui_js}
</body>
</html>
"""


def slugify_cn(value: str, separator: str = "-") -> str:
    """保留中文的锚点：0. 按目的选路径 -> 0-按目的选路径"""
    v = unicodedata.normalize("NFKC", value).strip().lower()
    v = re.sub(r"[^\w\s-]", "", v, flags=re.UNICODE)
    v = re.sub(r"[\s_-]+", separator, v)
    return v.strip(separator) or "section"


ALERT_LABELS = {"note": "注意", "tip": "提示", "important": "重要", "warning": "警告", "caution": "当心"}


def convert_alerts(html: str) -> str:
    """把 > [!NOTE]/[!WARNING]... 引用块转成 GitHub alert 结构（github 主题自带样式）"""
    def repl(m):
        inner = m.group(1)
        if not re.search(r"\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]", inner, re.I):
            return m.group(0)
        # 相邻的两个 alert 会被 python-markdown 合并成同一个 blockquote，这里逐段处理
        chunks = re.split(r"<p>\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*", inner, flags=re.I)
        out = [chunks[0]] if chunks[0].strip() else []
        for i in range(1, len(chunks), 2):
            kind = chunks[i].lower()
            body = chunks[i + 1].strip()
            body = re.sub(r"^\s*</p>\s*", "", body)
            body = re.sub(r"</p>\s*$", "", body).strip()
            out.append(f'<div class="markdown-alert markdown-alert-{kind}">'
                       f'<p class="markdown-alert-title">{ALERT_LABELS[kind]}</p>'
                       f'<div class="markdown-alert-body">{body}</div></div>')
        return "".join(out)
    return re.sub(r"<blockquote>(.*?)</blockquote>", repl, html, flags=re.S)


# ===== mermaid 支持（原型补丁）=====
MERMAID_BLOCK_RE = re.compile(r"^```mermaid[ \t]*\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)


def extract_mermaid(text: str) -> tuple[str, list[str]]:
    """把 ```mermaid 块抽成占位符，避开 markdown/codehilite 的代码高亮。"""
    blocks: list[str] = []

    def repl(m):
        blocks.append(m.group(1).rstrip("\n"))
        return f"\n<!--MERMAID-BLOCK-{len(blocks) - 1}-->\n"

    return MERMAID_BLOCK_RE.sub(repl, text), blocks


def resolve_mermaid_asset() -> Path | None:
    """mermaid 资产查找：$MD2HTML_THEMES -> ~/.config/md2html -> 脚本同级。找不到返回 None（降级为源码块）。"""
    import os
    cands = [
        (Path(os.environ["MD2HTML_THEMES"]) / "mermaid.min.js") if os.environ.get("MD2HTML_THEMES") else None,
        Path.home() / ".config" / "md2html" / "mermaid.min.js",
        Path(__file__).resolve().parent / "mermaid.min.js",
    ]
    for c in cands:
        if c and c.is_file():
            return c
    return None


def render_mermaid_blocks(blocks: list[str]) -> tuple[list, list, list]:
    """把源码块交给 node 侧的 jsdom+mermaid 渲染成静态 SVG（深浅两套）。"""
    import json
    import subprocess

    here = Path(__file__).resolve().parent
    payload = json.dumps({"blocks": blocks}, ensure_ascii=False)
    try:
        proc = subprocess.run(
            ["node", str(here / "renderer.mjs")],
            input=payload, capture_output=True, text=True, timeout=180,
        )
    except Exception as e:  # noqa: BLE001 - 渲染器缺失不应让整份文档失败
        return [], [], [f"renderer: {e}"]
    if proc.returncode != 0:
        return [], [], [f"renderer exit {proc.returncode}: {proc.stderr[:300]}"]
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return [], [], ["renderer 返回非 JSON"]
    return data.get("light", []), data.get("dark", []), data.get("errors", [])


# 中文排版修正：微软雅黑、苹方等中文字体只有 400/700 两档，声明 600/650 时浏览器会
# 合成加粗或跳到 700，而拉丁字体（Segoe UI 有 600）走另一档 —— 中英混排时粗细对不上，
# 视觉上就是正文里凭空冒出一段突兀的黑体。统一拉到 700 + 禁掉合成，两头才一致。
TYPO_FIX_CSS = """
/* ===== 中文排版修正 ===== */
body { font-synthesis: none; }
strong, b, .markdown-body strong, .doc-body strong { font-weight: 700; }
th, .markdown-body table th { font-weight: 700; }
"""

MERMAID_CSS = """
/* ===== mermaid ===== */
#mermaid-status {
  position: sticky; top: 0; z-index: 99; display: none;
  margin: 0 0 1em 0; padding: 6px 12px;
  font: 12px/1.5 ui-monospace, monospace;
  background: #fff8c5; color: #4d3800; border-bottom: 1px solid #d4a72c;
}
.mermaid-wrap { margin: 1.25em 0; overflow-x: auto; overflow-y: hidden; }
.mermaid-src-hidden { display: none; }
.mermaid-fig { width: fit-content; margin: 0 auto; }
.mermaid-fig svg { max-width: none; height: auto; display: block; }
.mermaid-err {
  margin: 0.6em 0; padding: 8px 12px; text-align: left; white-space: pre-wrap;
  font: 12px/1.5 ui-monospace, monospace;
  background: #ffebe9; color: #82071e; border: 1px solid #ff8182; border-radius: 6px;
}
.mermaid-dark { display: none; }
@media (prefers-color-scheme: dark) {
  .mermaid-light { display: none; }
  .mermaid-dark { display: block; }
  #mermaid-status { background: #272115; color: #e8d9a8; border-bottom-color: #9e6a03; }
  .mermaid-err { background: #2a1215; color: #ffb3b8; border-color: #6e2a2e; }
}
@media print {
  .mermaid-dark { display: none !important; }
  .mermaid-light { display: block !important; }
  #mermaid-status { display: none !important; }
  .mermaid-fig, .mermaid-wrap { break-inside: avoid; page-break-inside: avoid; }
  .mermaid-wrap { overflow: visible !important; }
  .mermaid-fig { width: auto !important; }
  .mermaid-fig svg { max-width: 100% !important; height: auto !important; }
}
"""

MERMAID_RUNNER = """
(async function () {
  var bar = document.getElementById('mermaid-status');
  if (!bar) {
    bar = document.createElement('div');
    bar.id = 'mermaid-status';
    (document.body || document.documentElement).insertBefore(bar, document.body ? document.body.firstChild : null);
  }
  function say(msg) { bar.textContent = msg; bar.style.display = 'block'; }
  var nodes = Array.prototype.slice.call(document.querySelectorAll('pre.mermaid-src'));
  function srcOf(n) {
    var b = n.getAttribute('data-src');
    if (!b) return n.textContent;
    try {
      var bin = atob(b), bytes = new Uint8Array(bin.length);
      for (var k = 0; k < bin.length; k++) bytes[k] = bin.charCodeAt(k);
      return new TextDecoder('utf-8').decode(bytes);
    } catch (e) { return n.textContent; }
  }
  if (!nodes.length) return;
  if (!window.mermaid) {
    try {
      if (typeof DecompressionStream === 'undefined') {
        throw new Error('浏览器不支持 DecompressionStream（需 Chrome 80+ / Safari 16.4+），可用 --mermaid raw 重新生成');
      }
      var bin = Uint8Array.from(atob(window.__MERMAID_GZ__), function (c) { return c.charCodeAt(0); });
      var stream = new Blob([bin]).stream().pipeThrough(new DecompressionStream('gzip'));
      var code = await new Response(stream).text();
      var sc = document.createElement('script');
      sc.text = code;
      document.head.appendChild(sc);
    } catch (e) {
      say('mermaid 加载失败: ' + String(e && e.message || e));
      return;
    }
  }
  if (!window.mermaid) { say('mermaid 未加载 · 已回退为源码显示'); return; }
  var ver = window.mermaid.version || (window.mermaid.mermaidAPI && window.mermaid.mermaidAPI.getVersion && window.mermaid.mermaidAPI.getVersion()) || '未知';
  var inFrame = (window.self !== window.top);
  var LIGHT = { background: '#ffffff', primaryColor: '#f6f8fa', primaryTextColor: '#1f2328',
    primaryBorderColor: '#d0d7de', lineColor: '#57606a', secondaryColor: '#eef2f6',
    fontFamily: '"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif',
    tertiaryColor: '#f6f8fa', noteBkgColor: '#fff8c5', noteBorderColor: '#d4a72c' };
  var DARK = { background: '#0d1117', primaryColor: '#161b22', primaryTextColor: '#e6edf3',
    primaryBorderColor: '#30363d', lineColor: '#8b949e', secondaryColor: '#21262d',
    fontFamily: '"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif',
    tertiaryColor: '#161b22', noteBkgColor: '#272115', noteBorderColor: '#9e6a03' };
  var ok = 0, fails = [];
  var modes = [['light', LIGHT], ['dark', DARK]];
  for (var mi = 0; mi < modes.length; mi++) {
    var mode = modes[mi][0], vars = modes[mi][1];
    try {
      window.mermaid.initialize({ startOnLoad: false, securityLevel: 'loose',
        theme: (mode === 'dark' ? 'dark' : 'default'),
        htmlLabels: false,
        fontFamily: '"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",-apple-system,sans-serif',
        flowchart: { htmlLabels: false, nodeSpacing: 35, rankSpacing: 45, padding: 10, useMaxWidth: false },
        sequence: { useMaxWidth: false, wrap: true, width: 180 },
        state: { useMaxWidth: false, nodeSpacing: 50, rankSpacing: 60 } });
    } catch (e) { say('mermaid initialize 失败: ' + String(e && e.message || e)); return; }
    for (var i = 0; i < nodes.length; i++) {
      try {
        var res = await window.mermaid.render('mmd-' + mode + '-' + i + '-' + (mi * 31 + i), srcOf(nodes[i]));
        var box = document.createElement('div');
        box.className = 'mermaid-fig mermaid-' + mode;
        box.innerHTML = res.svg;
        nodes[i].parentNode.insertBefore(box, nodes[i].nextSibling);
        if (mode === 'light') ok++;
      } catch (e) {
        var src = srcOf(nodes[i]);
        var msg = String(e && e.message || e).replace(/\\s+/g, ' ').slice(0, 260);
        fails.push('图' + (i + 1) + ':' + msg);
        if (mode === 'light' && nodes[i].parentNode) {
          var err = document.createElement('div');
          err.className = 'mermaid-err';
          var raw = nodes[i].textContent;
          err.textContent = '图' + (i + 1) + ' 渲染失败: ' + msg
            + ' ｜ 文本通道 ' + raw.length + ' 字 / 解码 ' + src.length + ' 字'
            + (raw === src ? '（一致，说明文本没问题）'
                           : '（不一致！HTML 文本被改写，末尾: ' + raw.slice(-24) + '）');
          nodes[i].parentNode.insertBefore(err, nodes[i]);
        }
      }
    }
  }
  for (var j = 0; j < nodes.length; j++) {
    var next = nodes[j].nextSibling;
    if (next && next.className && String(next.className).indexOf('mermaid-fig') >= 0) {
      nodes[j].classList.add('mermaid-src-hidden');
    }
  }
  if (fails.length) {
    say('mermaid ' + ver + ' · 成功 ' + ok + '/' + nodes.length + ' · 失败 ' + fails.join(' | '));
  } else {
    bar.style.display = 'none';
  }
})();
"""


def build(md_text: str, source_name: str, title_override: str | None, kicker: str, theme: str = "custom",
          doc_type: str = "doc", meta: str = "", toc_layout: str = "side",
          mermaid_mode: str = "inline") -> str:
    text = md_text.replace("\r\n", "\n")
    if mermaid_mode == "off":
        mermaid_blocks: list[str] = []
    else:
        text, mermaid_blocks = extract_mermaid(text)

    # 取第一个 H1 作为文档标题，并从正文中移除（避免重复）
    m = re.search(r"^#\s+(.+?)\s*$", text, re.MULTILINE)
    title = title_override or (m.group(1).strip() if m else Path(source_name).stem)
    if m:
        text = text[: m.start()] + text[m.end():]
    text = text.lstrip("\n")

    ui_css = UI_CSS + TYPE_CSS.get(doc_type, "") + TOOLBAR_CSS
    ui_js = f"<script>{UI_JS}</script>" + f"<script>{TOOLBAR_JS}</script>"
    meta_block = f'<p class="doc-meta">{htmlmod.escape(meta)}</p>' if meta else ""

    # mermaid：inline=浏览器端渲染（可靠）；ssr=node 预渲染静态 SVG（jsdom 无布局引擎，仅试验）
    if mermaid_blocks:
        ui_css += MERMAID_CSS
        asset = resolve_mermaid_asset() if mermaid_mode in ("inline", "raw") else None
        if mermaid_mode in ("inline", "raw") and asset is None:
            print("警告：没找到 mermaid.min.js，图按源码块输出（下载方法见 README）", file=sys.stderr)
        elif mermaid_mode == "inline":
            import base64 as _b64
            import gzip as _gz
            payload = _b64.b64encode(_gz.compress(asset.read_bytes(), 9)).decode("ascii")
            ui_js += (f'<script>window.__MERMAID_GZ__="{payload}";</script>'
                      f"<script>{MERMAID_RUNNER}</script>")
        elif mermaid_mode == "raw":
            ui_js += (f"<script>{asset.read_text(encoding='utf-8')}</script>"
                      f"<script>{MERMAID_RUNNER}</script>")

    if theme == "github":
        github_css = (resolve_themes_dir() / "github-markdown.css").read_text(encoding="utf-8")
        css = github_css + "\n" + GITHUB_LAYOUT_CSS
        body_class = "markdown-body"
    else:
        css = CSS
        body_class = "doc-body"
    css += TYPO_FIX_CSS

    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "codehilite", "toc", "sane_lists", "footnotes"],
        extension_configs={
            "toc": {"title": "目录", "toc_depth": "2-3", "slugify": slugify_cn},
            "codehilite": {"guess_lang": False, "linenums": False, "css_class": "highlight"},
        },
    )
    body = md.convert(text)
    toc = md.toc or ""

    light_svgs, dark_svgs, render_errors = ([], [], [])
    if mermaid_blocks and mermaid_mode == "ssr":
        light_svgs, dark_svgs, render_errors = render_mermaid_blocks(mermaid_blocks)
        for msg in render_errors:
            print(f"WARN mermaid: {msg}", file=sys.stderr)

    for i, code in enumerate(mermaid_blocks):
        ph = f"<!--MERMAID-BLOCK-{i}-->"
        if mermaid_mode == "ssr":
            light = light_svgs[i] if i < len(light_svgs) else None
            dark = dark_svgs[i] if i < len(dark_svgs) else None
            if not light:
                # 渲染失败：降级为源码块，不报废整份文档
                block = ('<div class="mermaid-wrap">'
                         '<pre class="mermaid-src">%s</pre></div>') % htmlmod.escape(code)
            else:
                block = ('<div class="mermaid-wrap">'
                         '<div class="mermaid-fig mermaid-light">%s</div>'
                         '<div class="mermaid-fig mermaid-dark">%s</div></div>') % (light, dark or light)
        else:
            # inline：源码以 base64 存在属性里，绕开 HTML 文本解析；可见内容仅作降级
            import base64 as _b64
            b64 = _b64.b64encode(code.encode('utf-8')).decode('ascii')
            block = ('<div class="mermaid-wrap">'
                     '<pre class="mermaid-src" data-src="%s">%s</pre></div>'
                     % (b64, htmlmod.escape(code)))
        body = body.replace(f"<p>{ph}</p>", block).replace(ph, block)

    body = convert_alerts(body)
    # python-markdown 输出 class="footnote"（单数），GitHub 主题针对 .footnotes（复数）
    body = body.replace('<div class="footnote">', '<div class="footnotes">')

    # 表格加横向滚动容器（打印时恢复）
    body = re.sub(
        r"<table>.*?</table>",
        lambda mm: '<div class="table-wrap">' + mm.group(0) + "</div>",
        body,
        flags=re.DOTALL,
    )

    if doc_type == "deck":
        body = make_slides(body)

    now = datetime.now(TZ) if TZ else datetime.now()
    return HTML_TMPL.format(
        title=htmlmod.escape(title),
        kicker=htmlmod.escape(kicker),
        css=css + ui_css,
        body_class=body_class,
        theme=theme,
        doc_type=doc_type,
        meta_block=meta_block,
        ui_js=ui_js,
        toc=toc,
        body=body,
        source=htmlmod.escape(source_name),
        date=now.strftime("%Y-%m-%d"),
        version=__version__,
        build=__build__,
        licenses=_license_comment(theme, bool(mermaid_blocks)),
        toc_layout=toc_layout,
    )


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Markdown -> 单文件 HTML")
    ap.add_argument("input", help="输入的 .md 文件")
    ap.add_argument("-o", "--output", help="输出的 .html 文件（默认同名）")
    ap.add_argument("--title", help="覆盖文档标题")
    ap.add_argument("--kicker", default="文档", help="标题上方的小字眉题")
    ap.add_argument("--type", choices=["doc", "guide", "report", "compare", "deck"], default="doc",
                    help="版式类型：guide 操作指引 / report 报告 / compare 对比 / deck 演示")
    ap.add_argument("--meta", default="", help="标题下的元信息行（报告类常用：作者·日期·版本）")
    ap.add_argument("--toc", choices=["side", "top"], default="side",
                    help="目录形态：side 左侧悬浮（宽屏自动加宽，默认）/ top 正文顶部")
    ap.add_argument("-V", "--version", action="version", version=f"md2html {__version__} (build {__build__})")
    ap.add_argument("--theme", choices=["custom", "github"], default="github",
                    help="custom=脚本自带精简样式；github=本地 themes/github-markdown.css（样式 0 token）")
    ap.add_argument("--mermaid", choices=["inline", "raw", "ssr", "off"], default="inline",
                    help="inline=gzip 内联渲染（默认，约 1.3MB）/ raw=原文内联（约 3.5MB，兼容性最好）/ ssr=静态预渲染（试验）/ off=当普通代码块")
    args = ap.parse_args(argv)

    src = Path(args.input).expanduser()
    if not src.is_file():
        print(f"找不到输入文件: {src}", file=sys.stderr)
        return 1

    out = Path(args.output).expanduser() if args.output else src.with_suffix(".html")
    try:
        md_text = src.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        md_text = src.read_text(encoding="gbk")  # Windows 中文环境常见编码
    html = build(md_text, src.name, args.title, args.kicker, args.theme, args.type, args.meta, args.toc,
                 args.mermaid)
    out.write_text(html, encoding="utf-8")
    print(f"OK  {out}  ({out.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
