#!/usr/bin/env python3
"""Build a compact, print-ready A4 PDF handbook from Markdown-lite or HTML.

Usage:
  python3 build_handbook.py --input handbook.md --out handbook.pdf --title "期末冲刺手册"
  python3 build_handbook.py --input body.html --out handbook.pdf --title "..."   # HTML fragment

Markdown-lite: #/##/### headings, - lists, 1. lists, **bold**, `code`,
> callout blocks, | simple | tables |, blank-line paragraphs. Inline $...$ math
is rendered with the bundled KaTeX (offline). For complex layouts pass an HTML
fragment instead. Requires Chrome/Chromium/Edge for PDF generation.
"""
from __future__ import annotations
import argparse, html, os, re, shutil, signal, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS, TEMPLATES = ROOT / "assets", ROOT / "templates"
CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]


def find_chrome(explicit=None):
    for c in (explicit, os.environ.get("CHROME"), *CHROME_CANDIDATES):
        if c and Path(c).is_file():
            return c
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        p = shutil.which(name)
        if p:
            return p
    return None


def asset(name, tag):
    raw = (ASSETS / name).read_text(encoding="utf-8").strip()
    for a in (f"<{tag}>", f"</{tag}>"):
        if raw.startswith(a): raw = raw[len(a):].strip()
        if raw.endswith(a): raw = raw[:-len(a)].strip()
    return raw.strip()


def esc(s):
    return html.escape(str(s), quote=False)


def inline(s: str) -> str:
    """Very small inline renderer; math is protected from escaping helpers."""
    # Protect math spans first.
    parts = re.split(r"(\$\$?[^$\n]+\$\$?)", s)
    out = []
    for i, part in enumerate(parts):
        if i % 2:
            out.append(part)
            continue
        t = esc(part)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        out.append(t)
    return "".join(out)


def md_to_html(md: str) -> str:
    lines, out, para, i = md.splitlines(), [], [], 0
    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para).strip()) + "</p>"); para.clear()
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s:
            flush(); i += 1; continue
        m = re.match(r"^(#{1,3})\s+(.+)$", s)
        if m:
            flush(); lvl = len(m.group(1)); out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>"); i += 1; continue
        if s.startswith(">"):
            flush(); q = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q.append(re.sub(r"^\s*>\s?", "", lines[i])); i += 1
            out.append("<blockquote><p>" + inline(" ".join(q)) + "</p></blockquote>"); continue
        # simple pipe table
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-+", lines[i + 1].strip()):
            flush()
            def cells(row):
                r = row.strip()
                if r.startswith("|"): r = r[1:]
                if r.endswith("|"): r = r[:-1]
                out_c, cur, inm = [], [], False
                for ch in r:
                    if ch == "$": inm = not inm
                    if ch == "|" and not inm:
                        out_c.append("".join(cur).strip()); cur = []
                    else:
                        cur.append(ch)
                out_c.append("".join(cur).strip())
                return out_c
            th = cells(lines[i]); i += 2; rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(cells(lines[i])); i += 1
            out.append('<table><tr>' + "".join(f"<th>{inline(c)}</th>" for c in th) + "</tr>" + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows) + "</table>"); continue
        if re.match(r"^[-*]\s+", s) or re.match(r"^\d+\.\s+", s):
            flush(); ordered = bool(re.match(r"^\d+\.\s+", s)); items = []
            pat = r"^\d+\.\s+" if ordered else r"^[-*]\s+"
            while i < len(lines) and re.match(pat, lines[i].strip()):
                items.append(re.sub(pat, "", lines[i].strip())); i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>"); continue
        if s in ("---", "***"):
            flush(); out.append("<hr>"); i += 1; continue
        para.append(s); i += 1
    flush()
    return "\n".join(out)


def page(title: str, body: str, footer_note: str = "") -> str:
    css = (TEMPLATES / "handbook.css").read_text(encoding="utf-8")
    kcss = asset("katex.css", "style")
    kjs = asset("katex.js", "script")
    aj = asset("auto-render.js", "script")
    return ("<!doctype html>\n<html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            f"<title>{esc(title)}</title><style>{css}</style><style id=\"katex-css\">{kcss}</style></head>\n<body>\n"
            '<header class="hb"><div class="kicker">考前冲刺手册 · 打印版</div>' + f"<h1>{esc(title)}</h1>" + (f'<p class="sub">{esc(footer_note)}</p>' if footer_note else '') + "</header>\n"
            "<main>\n" + body + "\n</main>\n"
            f"<script id=\"katex-js\">{kjs}</script><script id=\"katex-auto\">{aj}</script>"
            "<script>try{renderMathInElement(document.body,{delimiters:[{left:'$$',right:'$$',display:true},{left:'$',right:'$',display:false}],throwOnError:false});}catch(e){}</script>\n</body></html>")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, help="Markdown-lite .md or HTML fragment")
    ap.add_argument("--out", required=True, help="output .pdf path")
    ap.add_argument("--title", default="考前冲刺手册")
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--html-out", default="", help="also save the intermediate HTML here")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    out = Path(a.out).expanduser()
    if out.exists() and not a.force:
        sys.exit(f"refuse to overwrite {out} (use --force)")
    src = Path(a.input).expanduser().read_text(encoding="utf-8")
    body = src if Path(a.input).suffix.lower() in (".html", ".htm") else md_to_html(src)
    doc = page(a.title, body, a.subtitle)
    out.parent.mkdir(parents=True, exist_ok=True)
    html_path = Path(a.html_out).expanduser() if a.html_out else out.with_suffix(".html")
    html_path.write_text(doc, encoding="utf-8")
    chrome = find_chrome()
    if not chrome:
        sys.exit("未找到 Chrome / Chromium / Edge；已生成 HTML，可手动用浏览器「打印为 PDF」。")
    profile = tempfile.mkdtemp(prefix="hbpdf-")
    cmd = [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
           f"--user-data-dir={profile}", "--virtual-time-budget=30000", f"--print-to-pdf={out}", html_path.resolve().as_uri()]
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        p.wait(timeout=90)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL); sys.exit("Chrome print timed out after 90s")
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if not out.exists() or out.stat().st_size < 10000:
        sys.exit("PDF 生成失败：检查 Chrome 是否可运行，或用 --html-out 手动导出")
    print("written", out, out.stat().st_size, "bytes", "| html:", html_path)


if __name__ == "__main__":
    main()
