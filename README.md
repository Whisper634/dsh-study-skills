# dsh-study-skills

两个给 **DeepSeek Harness (DSH)** 用的本地 Skill（Python 标准库，无额外依赖）：

| Skill | 作用 |
| --- | --- |
| [`discrete-math-bank`](discrete-math-bank/SKILL.md) | 给互动课程模拟卷题库出题、查题、校验并安全追加题目；自动编号、查重、备份、原子写回，支持 Chrome 无头全站/单节校验 |
| [`study-web-scaffold`](study-web-scaffold/SKILL.md) | 用 JSON 题目生成单文件学习/练习网页：自动判分、作答进度本地保存、提示与解析；带超时的 Chrome 无头自检 |

## 安装

把两个目录复制到 DSH 的用户技能目录（默认 `~/.dsh/skills/`）：

```bash
cp -R discrete-math-bank study-web-scaffold ~/.dsh/skills/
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

## 状态

- 两个 Skill 均已在 DSH 0.3.0-rc.2 / macOS 上实测通过（`BANK PASS`、`SELFTEST PASS`）。
- `study-web-scaffold` 的页面模板支持单选 / 数值（含分数）/ 填空，文本按纯文本渲染；如需数学排版请自行内联 KaTeX 资源。

## 相关项目

- **[dsa1-interactive](https://github.com/Whisper634/dsa1-interactive)** — 用同一套「内容与引擎分离」思路做的完整互动课程站：13 章、38 节、自动判分练习、错题本、易错动作营、限时模拟卷与学习统计；含 GitHub Pages 在线演示与 MIT 许可，可作为 `study-web-scaffold` 的进阶参考。
  ![dsa1-interactive 首页](https://raw.githubusercontent.com/Whisper634/dsa1-interactive/main/docs/screenshot-home.jpg)
