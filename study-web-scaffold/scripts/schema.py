#!/usr/bin/env python3
"""学习网页数据 schema 校验（供 scaffold.py 与 validate_page.py 共用）。"""
from __future__ import annotations

import re
from collections import Counter

NUM_RE = re.compile(r"^-?\d+(?:\.\d+)?(?:/-?\d+(?:\.\d+)?)?$")


def validate_study_data(data) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(data, dict):
        return ["数据根节点必须是对象"], []
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("缺少非空的 title")
    subtitle = data.get("subtitle")
    if subtitle is not None and not isinstance(subtitle, str):
        errors.append("subtitle 必须是字符串")
    notes = data.get("notes", [])
    if notes is None:
        notes = []
    if not isinstance(notes, list):
        errors.append("notes 必须是数组")
    else:
        for i, n in enumerate(notes):
            if not isinstance(n, dict):
                errors.append(f"notes[{i}] 不是对象")
                continue
            if not isinstance(n.get("title"), str) or not n["title"].strip():
                errors.append(f"notes[{i}] 缺少 title")
            if not isinstance(n.get("body"), str) or not n["body"].strip():
                errors.append(f"notes[{i}] 缺少 body")
    questions = data.get("questions")
    if not isinstance(questions, list):
        return errors + ["questions 必须是数组"], warnings
    if len(questions) == 0:
        errors.append("questions 不能为空（至少 1 题）")
    if len(questions) > 200:
        warnings.append(f"questions 有 {len(questions)} 题，页面可能较长")
    seen_ids: dict = {}
    seen_q: dict = {}
    types = Counter()
    for i, q in enumerate(questions):
        tag = f"questions[{i}]"
        if not isinstance(q, dict):
            errors.append(f"{tag} 不是对象")
            continue
        qid = q.get("id")
        if qid is not None:
            if not isinstance(qid, str) or not qid.strip():
                errors.append(f"{tag} 的 id 必须是非空字符串")
            elif qid in seen_ids:
                errors.append(f"{tag} 的 id {qid!r} 与 {seen_ids[qid]} 重复")
            else:
                seen_ids[qid] = tag
        text = q.get("q")
        if not isinstance(text, str) or not text.strip():
            errors.append(f"{tag} 缺少 q")
        else:
            key = re.sub(r"\s+", "", text).lower()
            if key in seen_q:
                warnings.append(f"{tag} 题面与 {seen_q[key]} 重复")
            else:
                seen_q[key] = qid or tag
        qtype = q.get("type")
        if qtype not in ("mcq", "num", "fill"):
            errors.append(f"{tag} 的 type 必须是 mcq / num / fill")
            continue
        types[qtype] += 1
        if q.get("level") is not None and q.get("level") not in (1, 2, 3):
            errors.append(f"{tag} 的 level 只能是 1 / 2 / 3")
        sol = q.get("sol")
        if not isinstance(sol, str) or not sol.strip():
            errors.append(f"{tag} 缺少 sol（解析）")
        if not isinstance(q.get("hint"), str) or not q["hint"].strip():
            warnings.append(f"{tag} 没有 hint（提示）")
        if qtype == "mcq":
            options = q.get("options")
            if not isinstance(options, list) or len(options) < 2:
                errors.append(f"{tag} 的 options 至少需要 2 个选项")
            else:
                if len(options) > 6:
                    warnings.append(f"{tag} 的 options 超过 6 个，页面只显示前 6 个字母编号")
                for j, o in enumerate(options):
                    if not isinstance(o, str) or not o.strip():
                        errors.append(f"{tag}.options[{j}] 为空或不是字符串")
            ai = q.get("answerIndex")
            if isinstance(ai, bool) or not isinstance(ai, int) or not isinstance(options, list) or not (0 <= ai < len(options)):
                errors.append(f"{tag} 的 answerIndex 越界或不是整数")
        elif qtype == "num":
            ans = q.get("answer")
            if isinstance(ans, bool) or not isinstance(ans, (str, int, float)):
                errors.append(f"{tag} 的 answer 应为数字或数字字符串")
            elif not NUM_RE.match(str(ans).strip()):
                errors.append(f"{tag} 的 answer 无法解析（应为数字或 a/b 分数）")
            tol = q.get("tol")
            if tol is not None and (isinstance(tol, bool) or not isinstance(tol, (int, float)) or tol < 0):
                errors.append(f"{tag} 的 tol 应为非负数")
        elif qtype == "fill":
            aa = q.get("answerAny")
            if not isinstance(aa, list) or not aa:
                errors.append(f"{tag} 的 answerAny 必须是非空数组")
            else:
                for j, a in enumerate(aa):
                    if not isinstance(a, str) or not a.strip():
                        errors.append(f"{tag}.answerAny[{j}] 为空或不是字符串")
    if types.get("mcq") and types.get("num") is None and types.get("fill") is None:
        pass
    return errors, warnings
