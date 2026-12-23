#!/usr/bin/env python3
"""Build a single-file, offline, timed mock-exam page from JSON.

Usage:
  python3 build_exam.py --data exam.json --out exam.html [--force]

Choice questions are auto-graded immediately; non-choice questions are
self-graded after submission. Progress is kept in localStorage.
"""
from __future__ import annotations
import argparse, html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
TEMPLATES = ROOT / "templates"


def esc(s) -> str:
    return html.escape(str(s), quote=False)


def asset_text(name: str, tag: str) -> str:
    """Read a bundled asset and strip its outer <style>/<script> wrapper."""
    raw = (ASSETS / name).read_text(encoding="utf-8").strip()
    op, cl = f"<{tag}>", f"</{tag}>"
    if raw.startswith(op):
        raw = raw[len(op):]
    if raw.endswith(cl):
        raw = raw[:-len(cl)]
    return raw.strip()


def validate(data):
    if not isinstance(data, dict):
        raise ValueError("数据根节点必须是一个 JSON 对象")
    if not str(data.get("title", "")).strip():
        raise ValueError("缺少 title")
    minutes = data.get("minutes")
    if not isinstance(minutes, (int, float)) or minutes <= 0:
        raise ValueError("minutes 必须是正数")
    secs = data.get("sections")
    if not isinstance(secs, list) or not secs:
        raise ValueError("sections 必须是非空数组")
    total = 0
    for si, sec in enumerate(secs):
        if not isinstance(sec, dict) or not str(sec.get("name", "")).strip():
            raise ValueError(f"sections[{si}] 缺少 name")
        if not isinstance(sec.get("points"), (int, float)) or sec["points"] <= 0:
            raise ValueError(f"sections[{si}].points 必须是正数")
        if not isinstance(sec.get("kind"), str) or not sec["kind"].strip():
            raise ValueError(f"sections[{si}] 缺少 kind（如 选择/填空/计算/证明）")
        items = sec.get("items")
        if not isinstance(items, list) or not items:
            raise ValueError(f"sections[{si}] 缺少 items")
        total += sec["points"] * len(items)
        for qi, it in enumerate(items):
            if not str(it.get("q", "")).strip():
                raise ValueError(f"sections[{si}].items[{qi}] 缺少 q")
            if not str(it.get("sol", "")).strip():
                raise ValueError(f"sections[{si}].items[{qi}] 缺少 sol")
            if sec["kind"] == "选择":
                opts = it.get("options")
                if not isinstance(opts, list) or len(opts) < 2:
                    raise ValueError(f"sections[{si}].items[{qi}] 选择题缺少 options")
                if it.get("ans") not in "ABCDEF"[:len(opts)]:
                    raise ValueError(f"sections[{si}].items[{qi}] ans 必须是选项字母")
    stated = data.get("total")
    if stated is not None and stated != total:
        raise ValueError(f"total={stated} 与各节 points×题量 合计 {total} 不一致")
    return total


def build(data: dict) -> str:
    total = validate(data)
    minutes = int(data["minutes"])
    key = str(data.get("storageKey") or ("exam-review-" + re.sub(r"\W+", "-", data["title"])))
    # ---------- items ----------
    parts, n = [], 0
    for sec in data["sections"]:
        kind = sec["kind"]
        pts = sec["points"]
        parts.append('<div class="exsec"><h3>' + esc(sec["name"]) + '</h3>')
        for it in sec["items"]:
            n += 1
            qid = str(it.get("id") or ("q%d" % n))
            ans = it.get("ans", "") if kind == "选择" else ""
            art = ('<article class="examitem" id="wq%d" data-qid="%s" data-qtype="%s" data-pts="%s" data-ans="%s">'
                   % (n, esc(qid), esc(kind), pts, esc(ans)))
            art += '<div class="qh"><span class="qno">%d.</span><span class="qtype">%s</span><div class="qt">%s</div></div>' % (n, esc(kind), esc(it["q"]))
            if kind == "选择":
                art += '<div class="opts">'
                for k, o in zip("ABCDEF", it["options"]):
                    label = str(o)
                    if not re.match(r"^[A-F][.、)]", label.strip()):
                        label = k + ". " + label
                    art += '<button type="button" class="opt" data-k="%s">%s</button>' % (k, esc(label))
                art += '</div>'
            else:
                art += '<textarea class="ta" placeholder="在这里写步骤；交卷后再对着解析自评" spellcheck="false"></textarea>'
            art += '<div class="fb"></div>'
            art += '<details class="ansd"><summary>答案与解析（交卷后可展开）</summary>'
            art += '<div class="ansbox"><b>答案：</b>' + esc(it.get("ans", "")) + '</div>'
            art += '<div class="sol"><b>解析：</b>' + esc(it["sol"]) + '</div></details>'
            if kind != "选择":
                art += ('<div class="selfrest"><span>自评：</span>'
                        '<button type="button" class="sb" data-self="ok">做对了</button>'
                        '<button type="button" class="sb" data-self="no">做错了</button>'
                        '<span class="smsg"></span></div>')
            art += '</article>'
            parts.append(art)
        parts.append('</div>')
    items_html = "".join(parts)

    css_base = (TEMPLATES / "base.css").read_text(encoding="utf-8")
    css_exam = (TEMPLATES / "exam.css").read_text(encoding="utf-8")
    js = (TEMPLATES / "exam.js").read_text(encoding="utf-8")
    js = js.replace("__DURATION__", str(int(minutes * 60))).replace("__STORAGE_KEY__", key.replace("'", "").replace('"', ""))
    js = js.replace("__TOTAL__", str(total))
    katex_css = asset_text("katex.css", "style")
    katex_js = asset_text("katex.js", "script")
    auto_js = asset_text("auto-render.js", "script")

    title = esc(data["title"])
    subtitle = esc(data.get("subtitle", ""))
    lede = esc(data.get("lede", "点击「开始答题」后计时。选择题点选项立即判对错；其余题交卷后自评。计时结束会自动交卷。"))

    body = f'''<header class="topbar">
  <div class="tb-in" style="max-width:960px">
    <div class="brand">{title}<span>{esc(data.get("badge", "计时模拟卷 · 单文件 · 离线可用"))}</span></div>
    <nav class="docnav"><span>{minutes} 分钟 · {total} 分 · {n} 题</span></nav>
  </div>
</header>
<div class="examwrap">
  <section class="hero">
    <div class="kicker">{esc(data.get("kicker", "模拟卷"))}</div>
    <h1>{title}</h1>
    <p class="lead">{subtitle}</p>
    <div class="meta"><span>{n} 题</span><span>{total} 分</span><span>{minutes} 分钟</span><span>可反复做</span></div>
  </section>
  <section class="panel" id="paper">
    <div class="examtop" id="examtop">
      <div class="et-left"><span class="et-lbl" id="etlbl">限时</span><span class="et-clock" id="etclock">--:--</span><span class="et-prog" id="etprog">已答 0 / {n} 题</span>
        <div class="et-hint" id="ethint">点右上角「开始答题」后开始计时；选择题点选项立即判对错，其余交卷后自评。计时到 {minutes}:00 会自动交卷。</div></div>
      <div class="et-right"><button type="button" class="ebtn primary" id="btnStart">开始答题</button><button type="button" class="ebtn primary" id="btnSubmit" style="display:none">交卷</button><button type="button" class="ebtn" id="btnRetry" style="display:none">再做一次</button></div>
    </div>
    <div class="examres" id="examres" style="display:none"></div>
    <p class="lead2" style="margin:0 0 6px">{lede}</p>
    {items_html}
    <div class="examfoot"><span class="scorebox">满分 {total} 分 · {n} 题 · 建议闭卷限时完成</span></div>
  </section>
</div>
<footer class="foot">由 exam-review-workflow 生成 · 离线可用 · 计时、作答与得分仅保存在本机浏览器</footer>
'''

    extra = '''\n.examwrap{max-width:960px;margin:0 auto;padding:22px 22px 60px}\n.examwrap .hero{margin-bottom:18px}\n.examwrap .panel{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px 20px 22px;box-shadow:var(--shadow)}\n.topbar .docnav span{font-size:12.5px;color:var(--ink3)}\n@media (max-width:700px){.examwrap{padding:14px 12px 40px}.examwrap .panel{padding:12px 12px 18px}}\n'''
    html_doc = (
        '<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{title}</title>'
        f'<style>{css_base}\n{css_exam}\n{extra}</style>'
        f'<style id="katex-css">{katex_css}</style>'
        '</head><body>\n' + body +
        '\n<script id="katex-js">' + katex_js + '</script>\n'
        '<script id="katex-auto">' + auto_js + '</script>\n'
        '<script>(function(){try{renderMathInElement(document.body,{delimiters:[{left:"$$",right:"$$",display:true},{left:"$",right:"$",display:false}],throwOnError:false});}catch(e){document.title="KATEXERR "+e.message;}})();</script>\n'
        '<script>' + js + '</script>\n</body></html>'
    )
    return html_doc


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", required=True, help="exam JSON path")
    ap.add_argument("--out", required=True, help="output HTML path")
    ap.add_argument("--force", action="store_true", help="overwrite existing file")
    a = ap.parse_args()
    data = json.loads(Path(a.data).read_text(encoding="utf-8"))
    out = Path(a.out).expanduser()
    if out.exists() and not a.force:
        sys.exit(f"refuse to overwrite {out} (use --force)")
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = build(data)
    out.write_text(doc, encoding="utf-8")
    print("written", out, len(doc), "chars", out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
