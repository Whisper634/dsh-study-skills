#!/usr/bin/env python3
"""从模板和题目 JSON 生成一个单文件学习练习页。

用法：
  python3 scaffold.py --data data.json --out page.html [--title "覆盖标题"] [--force]
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

from schema import validate_study_data

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "template" / "study-page.html"


def embed_json(data) -> str:
    text = json.dumps(data, ensure_ascii=False, indent=2)
    # 防止题目文本里的 </script> 提前闭合数据块；JSON 中 \/ 等价于 /。
    return text.replace("</", "<\\/")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="生成单文件学习练习页")
    ap.add_argument("--data", required=True, help="题目/知识点 JSON 文件")
    ap.add_argument("--out", required=True, help="输出的 HTML 路径")
    ap.add_argument("--template", default=str(TEMPLATE), help="模板路径（默认技能自带模板）")
    ap.add_argument("--title", help="覆盖数据里的 title")
    ap.add_argument("--force", action="store_true", help="允许覆盖已存在的输出文件")
    args = ap.parse_args(argv)

    template_path = Path(args.template).expanduser().resolve()
    if not template_path.is_file():
        print(f"FAIL 找不到模板：{template_path}")
        return 1
    try:
        data = json.loads(Path(args.data).expanduser().read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"FAIL 无法读取数据 JSON：{exc}")
        return 1
    if isinstance(data, dict) and args.title:
        data["title"] = args.title
    errors, warnings = validate_study_data(data)
    for w in warnings:
        print("WARN", w)
    if errors:
        for e in errors:
            print("FAIL", e)
        print(f"FAIL 数据校验未通过（{len(errors)} 个错误）")
        return 1

    out = Path(args.out).expanduser().resolve()
    if out.exists() and not args.force:
        print(f"FAIL 输出已存在：{out}（加 --force 覆盖）")
        return 1
    html_text = template_path.read_text(encoding="utf-8")
    title = str(data.get("title", "")).strip()
    subtitle = str(data.get("subtitle", ""))
    html_text = html_text.replace("__TITLE__", html.escape(title, quote=True))
    html_text = html_text.replace("__SUBTITLE__", html.escape(subtitle, quote=True))
    html_text = html_text.replace("__DATA_JSON__", embed_json(data))
    for placeholder in ("__TITLE__", "__SUBTITLE__", "__DATA_JSON__"):
        if placeholder in html_text:
            print(f"FAIL 模板仍包含未替换占位符 {placeholder}")
            return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html_text, encoding="utf-8")
    n = len(data.get("questions", []))
    print(f"OK 已生成：{out}")
    print(f"题目 {n} 题，文件 {out.stat().st_size} 字节")
    print(f"下一步：python3 {Path(__file__).with_name('validate_page.py')} {json.dumps(str(out))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
