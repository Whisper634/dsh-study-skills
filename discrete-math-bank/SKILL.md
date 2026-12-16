---
name: discrete-math-bank
description: 给离散数学互动课程的模拟卷题库出题、查题、校验和追加题目。当用户要求为卷 A–S 新增/补写/修改模拟题、检查题库答案与格式、或跑全站/单节校验时使用。自动编号、查重、备份并原子写回 content/exams.js。
---

# 离散数学生成卷题库助手

课程默认目录：`~/Desktop/数学课/离散数学/互动课程`
（可用 `DISCRETE_MATH_COURSE_DIR` 或 `--course <dir>` 覆盖；先确认该目录存在 `content/exams.js`）。

题库结构：`content/exams.js` 内容是一个 JSON 数组 `window.HS.exams = [...]`，每卷：

```json
{"id":"R","name":"卷名","scope":"范围说明","minutes":60,"problems":[...]}
```

题目类型（每卷 ≥10 题，现为 19 套卷 422 题，卷 A–S）：

- `mcq`：`options` 必须 4 个非空字符串，`answerIndex` 0–3。
- `num`：`answer` 为数字字符串（整数、小数或 `a/b` 分数）或数字，可选 `tol` 为非负数。
- `fill`：`answerAny` 非空字符串数组（接受写法都列出）。
- 公共字段：`id`（形如 `R-26`，自动分配可省略）、`type`、`level` 1–3、`q`、`hint`、`sol`（解答建议 ≥30 字，脚本对 <20 字给警告）；所有文本里不要出现 `<script>`、`<img>`、`<iframe>`、`<a href>`。数学用 `$...$`，在 JSON 输入里反斜杠要写成 `\\`（例如 `$p \\to q$`）。

## 标准流程

1. **先看现状**（只读）：
   ```bash
   python3 ~/.dsh/skills/discrete-math-bank/scripts/bank.py info
   ```
   需要看某卷已有题时，用 `grep -n '"id": "R-' content/exams.js` 或读 `content/exams.js`，避免与已有题重复（`validate` 会对相同题面给警告，追加时会拒绝完全相同的题面）。
2. **按用户要求写新题**，先决定目标卷和题型/分值/难度搭配（建议参考该卷现有 `mcq/num/fill` 和 `level` 分布）。把新题写成 JSON 文件，格式：
   ```json
   {"exam": "R", "problems": [ {题目1}, {题目2} ]}
   ```
   也接受纯数组 `[...]` + `--exam R`。示例见 `examples/add-example.json`。
   每题必须自己把答案算对再写：把解题过程完整放进 `sol`，选项/答案与 `sol` 一致；`hint` 只提示思路不要直接泄题。若题目引用了原书/课堂术语，先读课程 `SPEC.md` 与对应 `content/parts/sec-X.Y.js` 确认范围。
3. **先演练校验**（不写盘）：
   ```bash
   python3 ~/.dsh/skills/discrete-math-bank/scripts/bank.py add --exam R --input new.json --dry-run
   ```
   有 `FAIL` 就按提示改（id 重复、题面重复、字段缺失、选择/答案非法等）。
4. **确认后写入**（自动生成 `.bak-时间戳` 备份、原子替换、`node --check` 校验；`--no-backup` 不推荐）：
   ```bash
   python3 ~/.dsh/skills/discrete-math-bank/scripts/bank.py add --exam R --input new.json
   ```
   省略题的 `id` 会自动接在现有最大编号后（`R-26`、`R-27`…）；脚本只向已有卷追加，不新建卷。
5. **验证**：
   ```bash
   python3 ~/.dsh/skills/discrete-math-bank/scripts/bank.py validate
   python3 ~/.dsh/skills/discrete-math-bank/scripts/bank.py site-check --timeout 60
   python3 ~/.dsh/skills/discrete-math-bank/scripts/bank.py part-check --part 1.1 --timeout 30
   ```
   `validate` 复核结构/答案/ID/禁用标签/查重；`site-check` 用 Chrome headless 跑 `tools/validate.html`（带超时并在超时后杀进程组，避免 Chrome 僵尸）；`part-check` 用 `tools/check-part.html?p=X.Y` 校验单节。结果必须以 `BANK PASS` / `RESULT: PASS` 为准，任何 FAIL 都不要当完成。
6. 若用户只要求"出题"没让改文件，不要写入：先给题目和 `--dry-run` 结果，得到确认再执行写入。绝不修改 `index.html`、`assets/app.js`、`content/meta.js` 等无关文件；不要改动其它课程目录。

## 注意

- 写完题目后，若用户要求同步单文件版，提示使用课程自带 `tools/build-single.py`（会重建到 `~/Desktop/学/离散数学互动课程-单文件版.html`）；本 skill 不自动覆盖用户的单文件。
- 本机无 `gh`/`node` 在 PATH；脚本会自动查找课程校验用的 Node runtime。若找不到 Chrome（路径 `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`），站点检查会明确失败。
- 结果以脚本退出码和 `PASS`/`FAIL` 原文为准，不要凭感觉声称通过。
