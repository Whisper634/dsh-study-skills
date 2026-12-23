# dsh-study-skills

三个给 **DeepSeek Harness (DSH)** 用的本地 Skill（Python 标准库；`exam-review-workflow` 另带离线 KaTeX 资源，并用本机 Chrome/Chromium 打印 PDF）：

| Skill | 作用 |
| --- | --- |
| [`discrete-math-bank`](discrete-math-bank/SKILL.md) | 给互动课程模拟卷题库出题、查题、校验并安全追加题目；自动编号、查重、备份、原子写回，支持 Chrome 无头全站/单节校验 |
| [`study-web-scaffold`](study-web-scaffold/SKILL.md) | 用 JSON 题目生成单文件学习/练习网页：自动判分、作答进度本地保存、提示与解析；带超时的 Chrome 无头自检 |
| [`exam-review-workflow`](exam-review-workflow/SKILL.md) | 错题驱动复习包：错题诊断 → 补漏讲义 → 限时模拟卷（KaTeX、自动判分、主观自评、错题本）→ A4 冲刺手册 PDF |

## 安装

把需要的目录复制到 DSH 的用户技能目录（默认 `~/.dsh/skills/`）：

```bash
cp -R discrete-math-bank study-web-scaffold exam-review-workflow ~/.dsh/skills/
```

DSH 会从 `~/.dsh/skills/<name>/SKILL.md` 发现技能；也可以直接调用 `scripts/` 下的脚本。

## 快速开始

### discrete-math-bank

```bash
python3 discrete-math-bank/scripts/bank.py info
python3 discrete-math-bank/scripts/bank.py validate
python3 discrete-math-bank/scripts/bank.py add --exam R --input new-questions.json --dry-run
```

- 默认课程目录：`~/Desktop/数学课/离散数学/互动课程`；可用 `--course` 或 `DISCRETE_MATH_COURSE_DIR` 覆盖。
- 依赖课程里的 `content/exams.js`、`tools/validate.html`、`tools/check-part.html`；Node 路径可用 `HS_NODE` / `DSH_NODE_EXECUTABLE` 指定（会自动尝试 `~/.dsh/dsh-runtimes/.../node` 和 PATH 中的 `node`）。
- 示例输入：`discrete-math-bank/examples/add-example.json`。

### study-web-scaffold

```bash
python3 study-web-scaffold/scripts/scaffold.py \
  --data study-web-scaffold/examples/sample-data.json \
  --out study-page.html --force
python3 study-web-scaffold/scripts/validate_page.py study-page.html --timeout 30
```

- 示例效果截图：[`study-web-scaffold/screenshot.png`](study-web-scaffold/screenshot.png)，生成好的示例：[`study-web-scaffold/examples/demo.html`](study-web-scaffold/examples/demo.html)。
- 校验脚本会启动 Chrome 无头模式跑页面内置自检（默认 30 秒超时并清理进程组）；Chrome 路径可用 `--chrome` 或 `CHROME` 指定。

### exam-review-workflow

```bash
# 题目 JSON → 单文件限时卷（离线，KaTeX 内嵌）
python3 exam-review-workflow/scripts/build_exam.py \
  --data exam-review-workflow/examples/example-exam.json \
  --out mock-exam.html --force

# Markdown → A4 冲刺手册 PDF（Chrome headless 打印）
python3 exam-review-workflow/scripts/build_handbook.py \
  --input exam-review-workflow/examples/example-handbook.md \
  --out sprint-handbook.pdf --title "期末冲刺手册" --force
```

- Agensi 上架页：[Exam Review Workflow](https://agensi.io/skills/exam-review-workflow)（免费，v1.0）。
- 页面截图：[考试页](exam-review-workflow/screenshots/exam-top.jpg)、[交卷得分页](exam-review-workflow/screenshots/exam-submitted.jpg)、[手册打印页](exam-review-workflow/screenshots/handbook-page.jpg)。
- `build_exam.py` 的 `sections[].points` 是每题分值，`total` 必须等于 points × 题量；选择题只有 `kind == "选择"` 时才即时判分。`build_handbook.py` 支持 Markdown-lite、表格和 KaTeX 公式，也可传 `--html-out` 保留中间 HTML。

## 状态

- `discrete-math-bank`、`study-web-scaffold` 均已在 DSH 0.3.0-rc.2 / macOS 上实测通过（`BANK PASS`、`SELFTEST PASS`）。
- `study-web-scaffold` 的页面模板支持单选 / 数值（含分数）/ 填空，文本按纯文本渲染；如需数学排版请自行内联 KaTeX 资源。
- `exam-review-workflow` 的示例卷已实测：开始计时 → 错/对选择 → 交卷 → 主观自评 → `55 / 70`；示例手册成功生成 A4 PDF（修复了表格里公式 `|` 被拆列、总分写死 `/ 100` 的问题）。

## 相关项目

- **[dsa1-interactive](https://github.com/Whisper634/dsa1-interactive)** — 用同一套「内容与引擎分离」思路做的完整互动课程站：13 章、38 节、自动判分练习、错题本、易错动作营、限时模拟卷与学习统计；含 GitHub Pages 在线演示与 MIT 许可，可作为 `study-web-scaffold` 的进阶参考。
  ![dsa1-interactive 首页](https://raw.githubusercontent.com/Whisper634/dsa1-interactive/main/docs/screenshot-home.jpg)
