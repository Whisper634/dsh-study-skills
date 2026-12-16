#!/usr/bin/env python3
"""单文件学习页自动校验：静态 schema + Chrome 无头内置 SELFTEST（带超时）。

用法：
  python3 validate_page.py page.html [--timeout 30] [--chrome /path/to/chrome]
退出码：0 通过；1 失败。
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from schema import validate_study_data

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]


def find_chrome(explicit: str | None) -> str | None:
    for cand in (explicit, os.environ.get("CHROME"), *CHROME_CANDIDATES):
        if cand and Path(cand).is_file():
            return cand
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def run_chrome(chrome: str, url: str, timeout: float, profile_dir: str) -> tuple[int | None, str, str, bool]:
    cmd = [
        chrome, "--headless", "--disable-gpu", "--no-sandbox", "--no-first-run",
        "--no-default-browser-check", "--disable-extensions", "--disable-background-networking",
        "--disable-component-update", "--disable-sync", "--mute-audio",
        f"--user-data-dir={profile_dir}", "--virtual-time-budget=6000", "--dump-dom", url,
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out, err, False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            out, err = proc.communicate(timeout=5)
        except Exception:
            out, err = "", ""
        return None, out, err, True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="校验单文件学习页")
    ap.add_argument("html", help="要校验的 HTML 文件")
    ap.add_argument("--timeout", type=float, default=30, help="Chrome 校验超时秒数（默认 30）")
    ap.add_argument("--chrome", help="Chrome/Chromium 可执行文件路径")
    args = ap.parse_args(argv)

    path = Path(args.html).expanduser().resolve()
    if not path.is_file():
        print(f"FAIL 找不到文件：{path}")
        return 1
    text = path.read_text(encoding="utf-8", errors="replace")

    # 静态检查
    failures: list[str] = []
    warnings: list[str] = []
    for ph in ("__TITLE__", "__SUBTITLE__", "__DATA_JSON__"):
        if ph in text:
            failures.append(f"仍有未替换占位符 {ph}")
    m = re.search(r'<script\s+id="study-data"\s+type="application/json">([\s\S]*?)</script>', text)
    if not m:
        failures.append("找不到 <script id=\"study-data\" type=\"application/json\"> 数据块")
    else:
        try:
            data = json.loads(m.group(1))
            errors, warns = validate_study_data(data)
            failures.extend("数据 " + e for e in errors)
            warnings.extend("数据 " + w for w in warns)
        except Exception as exc:
            failures.append(f"study-data 不是合法 JSON：{exc}")
    if 'id="selftest"' not in text:
        failures.append("缺少 <pre id=\"selftest\"> 自检输出节点")
    if re.search(r'(?:src|href)\s*=\s*["\']https?://', text, re.I):
        warnings.append("页面引用了外部 http(s) 资源，离线时可能失效（单文件学习页建议内联）")
    size = path.stat().st_size
    if size > 3 * 1024 * 1024:
        warnings.append(f"文件较大（{size / 1024 / 1024:.1f} MB），浏览器加载会变慢")
    for w in warnings:
        print("WARN", w)
    if failures:
        for f in failures:
            print("FAIL", f)
        print("RESULT: FAIL（静态检查未通过，未启动浏览器）")
        return 1

    chrome = find_chrome(args.chrome)
    if not chrome:
        print("FAIL 找不到 Chrome/Chromium（可用 --chrome 指定）")
        return 1
    url = path.as_uri() + "?selftest=1"
    with tempfile.TemporaryDirectory(prefix="study-validate-") as tmp:
        rc, out, err, timed_out = run_chrome(chrome, url, args.timeout, tmp)
    if timed_out:
        print(f"FAIL Chrome 自检超时（>{args.timeout:g}s），已清理进程组")
        print("RESULT: FAIL")
        return 1
    rm = re.search(r'<pre id="selftest"[^>]*>([\s\S]*?)</pre>', out)
    if not rm:
        print("FAIL 没有读到 <pre id=\"selftest\"> 输出；Chrome stderr 尾部：")
        print((err or "")[-600:])
        print("RESULT: FAIL")
        return 1
    report = html.unescape(re.sub(r"<[^>]+>", "", rm.group(1))).strip()
    print(report)
    if report.startswith("SELFTEST PASS"):
        print(f"RESULT: PASS（Chrome 无头自检，{args.timeout:g}s 超时保护）")
        return 0
    print("RESULT: FAIL")
    return 1


if __name__ == "__main__":
    sys.exit(main())
