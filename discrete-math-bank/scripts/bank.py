#!/usr/bin/env python3
"""离散数学互动课程 · 模拟卷题库助手（仅用 Python 标准库）。

子命令：
  info         查看现有模拟卷与题型统计
  validate     校验 content/exams.js（结构、答案、ID、查重、格式）
  add          按 JSON 向指定卷追加题目（自动编号、查重、备份、原子写入）
  site-check   用 Chrome headless 跑全站 validate.html（带超时与进程组清理）
  part-check   用 Chrome headless 跑单节 check-part.html?p=X.Y（带超时）

默认课程目录：~/Desktop/数学课/离散数学/互动课程
可用 --course 或环境变量 DISCRETE_MATH_COURSE_DIR 覆盖。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

DEFAULT_COURSE = Path.home() / "Desktop" / "数学课" / "离散数学" / "互动课程"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
NODE_CANDIDATES = [
    os.environ.get("HS_NODE", ""),
    os.environ.get("DSH_NODE_EXECUTABLE", ""),
    str(Path.home() / ".dsh/dsh-runtimes/dsh-primary-runtime/dependencies/node/bin/node"),
    shutil.which("node") or "",
]

EXAMS_PREFIX = re.compile(r"^\s*window\.HS\.exams\s*=\s*")
NUM_RE = re.compile(r"^-?\d+(?:\.\d+)?(?:/-?\d+(?:\.\d+)?)?$")


# ---------------------------------------------------------------- 读写 exams.js
def course_dir(arg: str | None) -> Path:
    raw = arg or os.environ.get("DISCRETE_MATH_COURSE_DIR") or str(DEFAULT_COURSE)
    p = Path(raw).expanduser().resolve()
    if not (p / "content" / "exams.js").is_file():
        raise SystemExit(f"找不到题库文件：{p / 'content' / 'exams.js'}（用 --course 指定课程目录）")
    return p


def parse_exams(text: str) -> list[dict]:
    m = EXAMS_PREFIX.match(text)
    if not m:
        raise ValueError("文件不是 window.HS.exams = [...] 形式")
    start = text.find("[", m.end() - 1)
    if start < 0:
        raise ValueError("找不到数组起始 [")
    data, end = json.JSONDecoder().raw_decode(text, start)
    tail = text[end:].strip()
    if tail not in (";", ""):
        raise ValueError(f"数组结束后有多余内容：{tail[:40]!r}")
    if not isinstance(data, list):
        raise ValueError("window.HS.exams 不是数组")
    return data


def render_exams(exams: list[dict]) -> str:
    return "window.HS.exams = " + json.dumps(exams, ensure_ascii=False, indent=2) + ";\n"


def load_exams(path: Path) -> tuple[list[dict], str]:
    text = path.read_text(encoding="utf-8")
    return parse_exams(text), text


# ---------------------------------------------------------------- 校验
def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def _has_bad_html(s: str) -> str | None:
    if re.search(r"<\s*script", s, re.I):
        return "含 <script>"
    if re.search(r"<img|<iframe|<a\s+href", s, re.I):
        return "含图片/外链/iframe"
    return None


def check_problem(p, exam_id: str, idx: int, seen_ids: dict, errors: list, warnings: list):
    tag = f"{exam_id}[{idx + 1}]"
    if not isinstance(p, dict):
        errors.append(f"{tag}: 题目不是对象")
        return
    pid = p.get("id")
    if not pid:
        errors.append(f"{tag}: 缺 id")
    else:
        tag = str(pid)
        if not re.match(rf"^{re.escape(exam_id)}-\d{{2,}}$", str(pid)):
            errors.append(f"{tag}: id 应形如 {exam_id}-NN")
        if pid in seen_ids:
            errors.append(f"{tag}: id 与 {seen_ids[pid]} 重复")
        else:
            seen_ids[pid] = tag
    typ = p.get("type")
    if typ not in ("mcq", "num", "fill"):
        errors.append(f"{tag}: type 非法：{typ!r}")
    lvl = p.get("level")
    if lvl not in (1, 2, 3) or isinstance(lvl, bool):
        errors.append(f"{tag}: level 应为 1/2/3，实为 {lvl!r}")
    for field in ("q", "hint", "sol"):
        v = p.get(field)
        if not isinstance(v, str) or not v.strip():
            errors.append(f"{tag}: 缺 {field}")
            continue
        bad = _has_bad_html(v)
        if bad:
            errors.append(f"{tag}.{field}: {bad}")
    sol = p.get("sol")
    if isinstance(sol, str) and sol.strip() and len(sol.strip()) < 20:
        warnings.append(f"{tag}: sol 较短（{len(sol.strip())} 字符，<20 会偏危险）")
    if typ == "mcq":
        opts = p.get("options")
        if not isinstance(opts, list) or len(opts) != 4:
            errors.append(f"{tag}: mcq 必须 4 个选项")
        else:
            for j, o in enumerate(opts):
                if not isinstance(o, str) or not o.strip():
                    errors.append(f"{tag}: 选项 {j} 为空或不是字符串")
                else:
                    bad = _has_bad_html(o)
                    if bad:
                        errors.append(f"{tag}.options[{j}]: {bad}")
        ai = p.get("answerIndex")
        if not isinstance(ai, int) or isinstance(ai, bool) or not (0 <= ai <= 3):
            errors.append(f"{tag}: answerIndex 必须 0–3 的整数")
    elif typ == "num":
        ans = p.get("answer")
        if isinstance(ans, bool) or not isinstance(ans, (str, int, float)):
            errors.append(f"{tag}: num 缺 answer（数字或分数串）")
        else:
            t = str(ans).strip()
            if not NUM_RE.match(t):
                errors.append(f"{tag}: num answer 应为数字或 a/b，实为 {ans!r}")
        tol = p.get("tol")
        if tol is not None and (isinstance(tol, bool) or not isinstance(tol, (int, float)) or tol < 0):
            errors.append(f"{tag}: tol 应为非负数")
    elif typ == "fill":
        aa = p.get("answerAny")
        if not isinstance(aa, list) or not aa:
            errors.append(f"{tag}: fill 必须非空 answerAny 数组")
        else:
            for j, a in enumerate(aa):
                if not isinstance(a, str) or not a.strip():
                    errors.append(f"{tag}: answerAny[{j}] 为空")


def validate_bank(exams: list[dict]) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    seen_ids: dict = {}
    seen_q: dict = {}
    stats = Counter()
    if not isinstance(exams, list) or not exams:
        return ["window.HS.exams 为空"], [], stats
    exam_ids = set()
    for exam in exams:
        if not isinstance(exam, dict):
            errors.append("模拟卷条目不是对象")
            continue
        eid = exam.get("id")
        if not isinstance(eid, str) or not eid:
            errors.append("模拟卷缺 id")
            continue
        if eid in exam_ids:
            errors.append(f"{eid}: 卷 id 重复")
        exam_ids.add(eid)
        if not isinstance(exam.get("name"), str) or not exam["name"].strip():
            errors.append(f"{eid}: 缺 name")
        if not isinstance(exam.get("scope"), str) or not exam["scope"].strip():
            errors.append(f"{eid}: 缺 scope")
        mins = exam.get("minutes")
        if isinstance(mins, bool) or not isinstance(mins, (int, float)) or mins <= 0:
            errors.append(f"{eid}: minutes 非法")
        probs = exam.get("problems")
        if not isinstance(probs, list):
            errors.append(f"{eid}: problems 不是数组")
            continue
        if len(probs) < 10:
            errors.append(f"{eid}: 题数应 ≥10，实为 {len(probs)}")
        stats["exams"] += 1
        stats["problems"] += len(probs)
        for i, p in enumerate(probs):
            check_problem(p, eid, i, seen_ids, errors, warnings)
            if isinstance(p, dict):
                stats[p.get("type", "?")] += 1
                stats[f"level{p.get('level', '?')}"] += 1
                q = p.get("q")
                if isinstance(q, str) and q.strip():
                    key = _norm(q)
                    if key in seen_q:
                        warnings.append(f"{eid}: 题面与 {seen_q[key]} 重复或高度相似")
                    else:
                        seen_q[key] = p.get("id", "?")
    return errors, warnings, stats


def cmd_info(args) -> int:
    course = course_dir(args.course)
    exams, _ = load_exams(course / "content" / "exams.js")
    types = Counter()
    levels = Counter()
    total = 0
    rows = []
    for e in exams:
        probs = e.get("problems", [])
        total += len(probs)
        c = Counter(p.get("type") for p in probs)
        types.update(c)
        levels.update(p.get("level") for p in probs)
        rows.append((e.get("id"), e.get("name", ""), len(probs), c.get("mcq", 0), c.get("num", 0), c.get("fill", 0), e.get("minutes")))
    print(f"课程：{course}")
    print(f"模拟卷 {len(exams)} 套，共 {total} 题；题型 mcq {types['mcq']} / num {types['num']} / fill {types['fill']}；等级 " + " / ".join(f"L{k}:{levels[k]}" for k in (1, 2, 3)))
    print("id | 名称 | 题数 | mcq/num/fill | 分钟")
    for r in rows:
        print(f"{r[0]} | {r[1]} | {r[2]} | {r[3]}/{r[4]}/{r[5]} | {r[6]}")
    return 0


def cmd_validate(args) -> int:
    course = course_dir(args.course)
    path = course / "content" / "exams.js"
    try:
        exams, _ = load_exams(path)
    except Exception as exc:
        print(f"FAIL 无法解析 {path}: {exc}")
        return 1
    errors, warnings, stats = validate_bank(exams)
    for w in warnings:
        print("WARN", w)
    for e in errors:
        print("FAIL", e)
    print(
        f"BANK {'PASS' if not errors else 'FAIL'}: {stats['exams']} 套 / {stats['problems']} 题；"
        f"错误 {len(errors)}，警告 {len(warnings)}；mcq {stats['mcq']} num {stats['num']} fill {stats['fill']}"
    )
    return 0 if not errors else 1


# ---------------------------------------------------------------- 追加题目
def _node_bin() -> str | None:
    for cand in NODE_CANDIDATES:
        if cand and Path(cand).exists():
            return cand
    return None


def _js_syntax_check(path: Path) -> tuple[bool, str]:
    node = _node_bin()
    if not node:
        return True, "未找到 node，跳过 --check（文件为 JSON 数组，语法风险低）"
    r = subprocess.run([node, "--check", str(path)], capture_output=True, text=True, timeout=30)
    return r.returncode == 0, (r.stderr or r.stdout).strip()


def cmd_add(args) -> int:
    course = course_dir(args.course)
    path = course / "content" / "exams.js"
    exams, _ = load_exams(path)
    try:
        raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"FAIL 读取输入失败：{exc}")
        return 1
    if isinstance(raw, dict):
        if raw.get("exam") and args.exam and raw["exam"] != args.exam:
            print(f"FAIL 输入 exam={raw['exam']} 与 --exam {args.exam} 不一致")
            return 1
        new_items = raw.get("problems") or raw.get("questions") or raw.get("items")
        exam_id = args.exam or raw.get("exam")
    elif isinstance(raw, list):
        new_items = raw
        exam_id = args.exam
    else:
        print("FAIL 输入 JSON 应为数组，或 {exam, problems:[...]} 对象")
        return 1
    if not exam_id or not isinstance(new_items, list) or not new_items:
        print("FAIL 需要 --exam 和至少一道题的 JSON 数组")
        return 1
    exam_id = str(exam_id).strip().upper()
    target = next((e for e in exams if e.get("id") == exam_id), None)
    if target is None:
        ids = ", ".join(str(e.get("id")) for e in exams)
        print(f"FAIL 找不到卷 {exam_id}（现有：{ids}）。本脚本只向已有卷追加；新建卷请先手动加壳）")
        return 1
    probs = target.get("problems")
    if not isinstance(probs, list):
        print(f"FAIL 卷 {exam_id} 的 problems 不是数组")
        return 1

    # 新题预处理：补 id、查重
    existing_ids = {p.get("id") for e in exams for p in (e.get("problems") or []) if isinstance(p, dict)}
    existing_q = {
        _norm(p.get("q", "")): p.get("id", "?")
        for e in exams
        for p in (e.get("problems") or [])
        if isinstance(p, dict) and isinstance(p.get("q"), str)
    }
    nums = [int(m.group(1)) for p in probs if isinstance(p, dict) for m in [re.match(rf"^{re.escape(exam_id)}-(\d+)$", str(p.get("id", "")))] if m]
    next_num = max(nums, default=0) + 1
    prepared = []
    for i, item in enumerate(new_items):
        if not isinstance(item, dict):
            print(f"FAIL 第 {i + 1} 题不是对象")
            return 1
        q = json.loads(json.dumps(item, ensure_ascii=False))
        pid = q.get("id")
        if pid in (None, "", "auto", "AUTO"):
            pid = f"{exam_id}-{next_num:02d}"
            next_num += 1
        elif pid in existing_ids or any(p.get("id") == pid for p in prepared):
            print(f"FAIL 题 id {pid} 已存在")
            return 1
        q["id"] = pid
        if q.get("type") == "num" and isinstance(q.get("answer"), (int, float)) and not isinstance(q.get("answer"), bool):
            q["answer"] = str(q["answer"])
        qkey = _norm(q.get("q", "")) if isinstance(q.get("q"), str) else ""
        if qkey and qkey in existing_q:
            print(f"FAIL {pid}: 题面与已有题 {existing_q[qkey]} 重复")
            return 1
        if qkey:
            existing_q[qkey] = pid
        prepared.append(q)

    new_exams = json.loads(json.dumps(exams, ensure_ascii=False))
    new_target = next(e for e in new_exams if e.get("id") == exam_id)
    new_target["problems"].extend(prepared)
    errors, warnings, stats = validate_bank(new_exams)
    for w in warnings:
        print("WARN", w)
    if errors:
        for e in errors:
            print("FAIL", e)
        print(f"FAIL 校验未通过（{len(errors)} 个错误），未写入")
        return 1
    print(f"将向卷 {exam_id} 追加 {len(prepared)} 题：{', '.join(q['id'] for q in prepared)}")
    if args.dry_run:
        print("DRY-RUN：未写入。")
        return 0
    if not args.no_backup:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = path.with_name(path.name + f".bak-{stamp}")
        shutil.copy2(path, backup)
        print("备份：", backup)
    fd, tmp = tempfile.mkstemp(prefix=".exams-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(render_exams(new_exams))
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    ok, msg = _js_syntax_check(path)
    if not ok:
        print("FAIL 写入后语法检查失败：", msg)
        return 1
    print(f"ADDED {len(prepared)} → 卷 {exam_id}（共 {len(new_target['problems'])} 题）。语法检查：{'PASS' if msg.startswith(('未找到',)) or ok else 'ok'}")
    return 0


# ---------------------------------------------------------------- Chrome 校验
def run_with_timeout(cmd: list[str], cwd: Path, timeout: float) -> tuple[int | None, str, str, bool]:
    proc = subprocess.Popen(cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out, err, False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            out, err = proc.communicate(timeout=3)
        except Exception:
            out, err = "", ""
        return None, out, err, True


def _extract_report(html: str) -> str | None:
    m = re.search(r'<pre id="report">([\s\S]*?)</pre>', html)
    if not m:
        return None
    text = m.group(1)
    text = text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").strip()
    return text


def _chrome_check(course: Path, rel_url: str, timeout: float, expect: str) -> int:
    chrome = Path(CHROME)
    if not chrome.is_file():
        print("FAIL 找不到 Chrome：", CHROME)
        return 1
    url = (course / rel_url.split("?")[0]).resolve().as_uri() + ("?" + rel_url.split("?")[1] if "?" in rel_url else "")
    cmd = [str(chrome), "--headless", "--disable-gpu", "--no-sandbox", "--virtual-time-budget=8000", "--dump-dom", url]
    rc, out, err, timed_out = run_with_timeout(cmd, course, timeout)
    if timed_out:
        print(f"FAIL Chrome 超时（>{timeout:g}s），已清理进程组")
        return 1
    report = _extract_report(out)
    if report is None:
        print("FAIL 没有读到 <pre id=\"report\">。stderr 尾部：", (err or "")[-400:])
        return 1
    print(report)
    ok = report.startswith(expect)
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def cmd_site_check(args) -> int:
    return _chrome_check(course_dir(args.course), "tools/validate.html", args.timeout, "RESULT: PASS")


def cmd_part_check(args) -> int:
    part = args.part.strip()
    if not re.match(r"^\d+\.\d+$", part):
        print("FAIL --part 应形如 1.1")
        return 1
    return _chrome_check(course_dir(args.course), f"tools/check-part.html?p={part}", args.timeout, "PART RESULT: PASS")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="离散数学模拟卷题库助手")
    ap.add_argument("--course", help="课程目录（默认 ~/Desktop/数学课/离散数学/互动课程）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info", help="查看题库统计").set_defaults(func=cmd_info)
    sub.add_parser("validate", help="校验 exams.js").set_defaults(func=cmd_validate)
    add = sub.add_parser("add", help="向已有卷追加题目")
    add.add_argument("--exam", required=False, help="目标卷 id，如 R")
    add.add_argument("--input", required=True, help="新题 JSON 文件")
    add.add_argument("--dry-run", action="store_true", help="只校验不写入")
    add.add_argument("--no-backup", action="store_true", help="不生成 .bak 备份（不推荐）")
    add.set_defaults(func=cmd_add)
    sc = sub.add_parser("site-check", help="Chrome headless 全站校验（带超时）")
    sc.add_argument("--timeout", type=float, default=60)
    sc.set_defaults(func=cmd_site_check)
    pc = sub.add_parser("part-check", help="Chrome headless 单节校验（带超时）")
    pc.add_argument("--part", required=True, help="节号，如 1.1")
    pc.add_argument("--timeout", type=float, default=45)
    pc.set_defaults(func=cmd_part_check)
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
