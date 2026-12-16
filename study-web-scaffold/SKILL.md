---
name: study-web-scaffold
description: 制作单文件学习/练习网页：用 JSON 题目（单选/数值/填空）填充自带模板，生成可自动判分、保存作答进度、带提示与解析的独立 HTML，并用带超时的 Chrome 无头自检验证。适合做复习小测、课程练习页、知识点速览页。
---

# 学习网页脚手架（单文件 · 可校验）

生成一个可离线双击打开的学习练习页：知识速览卡片 + 自动判分的题目（单选 / 数值 / 填空）+ 提示与解析 + 每题提交反馈 + 作答进度写入 `localStorage` + 一键清空。无需联网、无外部依赖。

技能目录：`~/.dsh/skills/study-web-scaffold/`

- `template/study-page.html`：页面模板（数据放在 `<script id="study-data" type="application/json">` 数据块里）。
- `examples/sample-data.json`：可直接生成示例页的数据。
- `scripts/scaffold.py`：校验数据并填充模板，生成 HTML。
- `scripts/validate_page.py`：先做静态 schema 检查，再用 Chrome 无头模式打开 `?selftest=1` 跑内置自检，**默认 30 秒超时**（超时会杀掉整个进程组，避免残留 Chrome）。
- `scripts/schema.py`：共用数据校验。

## 数据格式

```json
{
  "title": "页面标题",
  "subtitle": "一句话说明",
  "storageKey": "唯一标识（可选，默认按页面路径）",
  "notes": [{"title": "知识点标题", "body": "正文（可换行）"}],
  "questions": [
    {"id": "q1", "type": "mcq", "level": 1, "q": "题干",
     "options": ["A 项", "B 项"], "answerIndex": 1,
     "hint": "提示", "sol": "解析（必填）"},
    {"type": "num", "q": "题干", "answer": "9", "tol": 0, "hint": "提示", "sol": "解析"},
    {"type": "fill", "q": "题干", "answerAny": ["答案1", "答案2"], "hint": "提示", "sol": "解析"}
  ]
}
```

规则：`title` 必填；`questions` 至少 1 题；每题必须有 `q`、`type`、`sol`；`mcq` 的 `options` ≥2 个且 `answerIndex` 在范围内；`num` 的 `answer` 可为数字或 `a/b` 分数，`tol` ≥0（不写默认 `0.01`）；`fill` 的 `answerAny` 非空。`level` 可选 1–3，`hint` 可选（没有会警告）。`id` 可选，用于排查；同题面会警告。**文字按纯文本渲染**（安全，HTML 标签不会生效）；数学公式如需要渲染，需在生成的 HTML 里自行内联本地 KaTeX 资源或改用纯文本记法。

## 标准流程

1. 把题目写成上面的 JSON（可先参考 `examples/sample-data.json`）。
2. 生成页面：
   ```bash
   python3 ~/.dsh/skills/study-web-scaffold/scripts/scaffold.py \
     --data my-data.json --out ~/Desktop/学/我的小测.html --force
   ```
   `--title "…"` 可覆盖标题；输出目录会用 `mkdir -p` 自动创建；默认不覆盖已有文件（需 `--force`）。
3. 自动校验（必须通过才算完成）：
   ```bash
   python3 ~/.dsh/skills/study-web-scaffold/scripts/validate_page.py ~/Desktop/学/我的小测.html --timeout 30
   ```
   通过标志：`SELFTEST PASS questions=N` 与 `RESULT: PASS`。失败时按 `FAIL` 与浏览器 stderr 修数据/模板。
4. 需要定制样式或交互时，直接修改技能里的 `template/study-page.html`（保留 `study-data` 数据块、`#selftest` 节点、`?selftest=1` 自检逻辑），再重新生成并校验；不要删掉自检钩子。

## 自检逻辑

`validate_page.py` 先确认占位符已替换、数据块是合法 JSON、schema 校验通过、`#selftest` 存在；然后启动无头 Chrome 打开 `file://…/page.html?selftest=1`，页面会逐题验证：
- 标准答案被判定为正确；故意构造的错误答案被判定为错误；
- 渲染出的题目卡片数与数据一致；单选/数值/填空关键字段有效；
- 无页面运行时错误（`window.onerror` / `unhandledrejection` 会被捕获并让自检失败）。

如 Chrome 超时（默认 30s）或找不到可执行文件，会报 `FAIL` 并退出非零；不要忽略超时或跳过校验。
