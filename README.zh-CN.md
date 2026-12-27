<div align="center">

# PaperTranslator · 论文 PDF 优雅转译

**忠实转译论文 PDF，公式、排版、术语全保真。**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Agents](https://img.shields.io/badge/Agents-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Cursor-7a5cff)](#-快速开始)
[![Outputs](https://img.shields.io/badge/Outputs-PDF%20%C2%B7%20DOCX%20%C2%B7%20Markdown%20%C2%B7%20HTML-2ea44f)](#-输出一览)
[![Math](https://img.shields.io/badge/Math-原生%20OMML%20%C2%B7%20LaTeX-orange)](#-为什么需要它)

[English](README.md) · **简体中文**

</div>

---

一个面向 **Claude Code** 的可移植 **agent 技能（skill）**（同时可用于 **OpenAI Codex**、**Cursor**、任意 agent，或作为纯 **Python CLI**），把学术论文 PDF 转译为译文，同时**不破坏公式、排版与术语** —— 输出排版保真的 PDF、带原生 Word 公式的可编辑 DOCX，以及渲染 LaTeX 公式的 Markdown / HTML。

作者：[@qingmuhe](https://github.com/qingmuhe)，MIT 许可。

## 🔎 为什么需要它

大多数“翻译 PDF”的工具会毁掉最关键的部分：公式变乱码、图表错位、术语前后不一、被分页切断的段落仍是断的。PaperTranslator 把论文当作**科学文档**而非纯文本。

| 保证 | 做法 |
|---|---|
| **语义不变** | 忠实学术翻译，条件、数字与结论不丢失。 |
| **术语不直译** | 用机器校验的术语表统一每个专业术语译法；方法名/数据集名保留英文。 |
| **公式不破坏** | PDF 保留原字形 · DOCX 原生可编辑 OMML · Markdown/HTML 用 LaTeX。 |
| **排版保真** | PDF 采用原文叠译，图、表、公式与行号保持原位。 |
| **跨页合段** | 被 PDF 换页切成两截的同一段，自动接回为一段。 |

## 📦 输出一览

| 文件 | 说明 |
|---|---|
| `paper.translated.pdf` | 在原文上叠加译文 —— 公式、图、表、行号像素级原位。 |
| `paper.translated.docx` | 可编辑；**显示与行内公式均为原生 Word 公式（OMML）**；图/表为精确裁图。 |
| `paper.translated.md` | 真正的 LaTeX 数学（`$$…$$` + `$…$`），译注为 `[^n]` 脚注。 |
| `paper.translated.html` | 单文件自包含页面（图片内嵌），MathJax 渲染全部公式，脚注可跳转。 |

## 🚀 快速开始

技能位于 [`​.claude/skills/paper-translator/`](.claude/skills/paper-translator/)。它是 Claude Code 技能，也可被任意其它 agent 使用（脚本均为普通 Python CLI）。

### Claude Code
把本仓库作为项目时会自动发现 —— 直接说“把这篇 PDF 论文翻译成中文”（或运行 `/paper-translator`）。全局安装：
```bash
cp -r .claude/skills/paper-translator ~/.claude/skills/
```

### Codex / Cursor / 其它 agent
让 agent 读取 [`AGENTS.md`](AGENTS.md) 与 [`SKILL.md`](.claude/skills/paper-translator/SKILL.md)。工作流与 agent 无关：**提取 → 术语表 → 翻译 → 校验 → 渲染**。

### 纯命令行
```bash
S=.claude/skills/paper-translator/scripts
python $S/pt_extract.py       paper.pdf -o work/blocks.json --pages 1-10
python $S/pt_make_template.py --blocks work/blocks.json --out work/translations.template.json --source-list work/source.txt
#      …填写 work/translations.json（每条的 text；显示公式填 equations[id].latex）…
python $S/pt_check_terms.py   --blocks work/blocks.json --translations work/translations.json --glossary work/glossary.json
python $S/pt_render.py        --blocks work/blocks.json --translations work/translations.json --source paper.pdf --outdir out --formats pdf,docx,md,html
```

## 🧩 工作原理

1. **提取** — 版面感知的块模型（标题 / 章节 / 正文 / 题注 / 公式 / 图 / 表）。
2. **术语表** — 把每个术语在该领域的实际含义固化进 `glossary.json`（方法名保留英文）。
3. **翻译** — 逐块翻译；显示公式转写为 LaTeX。
4. **校验** — `pt_check_terms.py` 必须 **0 错误**（跨页/多批次漂移也会被抓出）。
5. **渲染** — 从同一模型输出 PDF / DOCX / Markdown / HTML。

## 🛠 环境依赖

```bash
pip install pymupdf python-docx reportlab fonttools
pip install latex2mathml mathml2omml        # 可选：生成原生可编辑 Word 公式
```
- 需要 CJK 字体（如 `fonts-noto-cjk`）—— 脚本会自动抽取并做子集化。
- HTML 输出在查看时从 jsDelivr CDN 加载 **MathJax**。

## 📁 仓库结构

```
.claude/skills/paper-translator/
├── SKILL.md                 # 完整工作流（给 agent 的说明）
├── scripts/
│   ├── pt_core.py           # 提取 + PDF 叠译 + 裁图
│   ├── pt_extract.py        # PDF → 块模型
│   ├── pt_make_template.py  # 块模型 → 翻译模板
│   ├── pt_check_terms.py    # 术语一致性校验
│   └── pt_render.py         # 渲染 PDF / DOCX / Markdown / HTML
└── references/
    ├── terminology.md       # 术语判定指南 + 示例词表
    └── glossary_example.json
```

## ⚠️ 已知局限

- 提取器是启发式的 —— 针对单栏 LaTeX 论文调优；双栏或扫描版可能需微调（先审阅 `blocks.json`）。
- 跨页合段依赖英文大小写/标点信号（无大小写语言会退化为仅按句末标点判断）。
- PDF 叠译的 CJK 可能在词内断行（属“排版大致一致”可接受范围）；需要精修时用 DOCX/Markdown。

## 📄 许可

[MIT](LICENSE) © 2026 qingmuhe
