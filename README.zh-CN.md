# PaperTranslator（论文 PDF 优雅转译）

[English](README.md) | **简体中文**

> 一个可移植的 **agent 技能（skill）**，用于把学术论文 PDF 优雅转译而*不破坏排版与公式* —— 输出**排版保真的 PDF**、**带原生 Word 公式的 DOCX**，以及**渲染 LaTeX 公式的 Markdown / HTML**。支持 **Claude Code、OpenAI Codex、Cursor** 等各类 agent，也可作为**纯 Python CLI** 使用。

作者：[@qingmuhe](https://github.com/qingmuhe)。

---

## 为什么需要它

大多数“翻译 PDF”的工具会毁掉最关键的部分：公式变乱码、图表错位、术语前后不一、被分页切断的段落仍是断的。PaperTranslator 把论文当作**科学文档**而非纯文本：

- **语义不变**：忠实学术翻译，条件、数字与结论不丢失。
- **术语不直译**：用机器校验的术语表统一每个专业术语的译法；方法名/数据集名保留英文。
- **公式不破坏**：公式在 PDF 中保留原始字形，在 DOCX 中成为**原生可编辑公式（OMML）**，在 Markdown/HTML 中按 **LaTeX** 渲染。
- **排版保真**：PDF 采用原文叠译，图、表、公式与行号保持原位。
- **跨页段落合段**：被 PDF 换页切成两截的同一段，在 DOCX/Markdown/HTML 中自动接回为一段。

## 功能特性

| | |
|---|---|
| 输出格式 | `PDF`（原位叠译，排版保真）· `DOCX`（原生 OMML 公式）· `Markdown`（LaTeX + 脚注）· 自包含 `HTML`（MathJax） |
| 公式 | **显示公式与行内公式**均自动识别；PDF 保原字形、DOCX 原生 OMML、MD/HTML 用 LaTeX |
| 术语一致性 | `glossary.json`（strict/keep/blacklist）+ `pt_check_terms.py` 全文校验（漂移即报错） |
| 方法/数据集名 | 保留英文（Concept Bottleneck Model、Hybrid CBM、CEM、CUB …） |
| 不确定术语 | 边注（PDF）/ 脚注（Markdown）/ 段后注（DOCX） |
| 分页 | 跨页被切断的段落自动合并 |
| 适用 agent | Claude Code、OpenAI Codex、Cursor，或纯 CLI |

## 支持的 Agent 与安装

技能位于 [`​.claude/skills/paper-translator/`](.claude/skills/paper-translator/)。它是 Claude Code 技能，同时可被任意其它 agent 使用（脚本均为普通 Python CLI）。

### Claude Code
把本仓库作为项目时会自动发现。直接说“把这篇 PDF 论文翻译成中文”，或使用 `/paper-translator` 技能。全局安装：
```bash
cp -r .claude/skills/paper-translator ~/.claude/skills/
```

### OpenAI Codex / Cursor / 其它 agent
让 agent 读取 [`AGENTS.md`](AGENTS.md) 与 [`​.claude/skills/paper-translator/SKILL.md`](.claude/skills/paper-translator/SKILL.md)。`scripts/*.py` 都是可直接调用的命令行工具。工作流与 agent 无关：**提取 → 术语表 → 翻译 → 校验 → 渲染**。

### 纯命令行
```bash
S=.claude/skills/paper-translator/scripts
python $S/pt_extract.py paper.pdf -o work/blocks.json --pages 1-10
python $S/pt_make_template.py --blocks work/blocks.json --out work/translations.template.json --source-list work/source.txt
#   …填写 work/translations.json（每个条目的 text，以及 equations[i].latex）…
python $S/pt_check_terms.py --blocks work/blocks.json --translations work/translations.json --glossary work/glossary.json
python $S/pt_render.py --blocks work/blocks.json --translations work/translations.json --source paper.pdf --outdir out --formats pdf,docx,md,html
```

## 环境依赖

```bash
pip install pymupdf python-docx reportlab fonttools
pip install latex2mathml mathml2omml        # 可选：生成原生可编辑 Word 公式
```
- 需要 CJK 字体（如 `fonts-noto-cjk`）——脚本会自动抽取并做子集化。
- HTML 输出在查看时从 jsDelivr CDN 加载 **MathJax**。

## 输出文件

| 文件 | 说明 |
|---|---|
| `*.translated.pdf` | 在原文上叠加译文 —— 公式、图、表、行号像素级保持原位。 |
| `*.translated.docx` | 可编辑；**显示与行内公式均为原生 Word 公式（OMML）**；图/表为精确裁图。 |
| `*.translated.md` | 真正的 LaTeX 数学（`$$…$$` + `$…$`），译注为 `[^n]` 脚注。 |
| `*.translated.html` | 单文件自包含页面（图片内嵌），MathJax 渲染全部公式，脚注可跳转。 |

## 工作原理

1. **提取**：得到版面感知的块模型（标题 / 章节 / 正文 / 题注 / 公式 / 图 / 表）。
2. **术语表**：把每个术语在该领域的实际含义固化进 `glossary.json`（方法名保留英文）。
3. **翻译**：逐块翻译（显示公式转写为 LaTeX）。
4. **校验**：`pt_check_terms.py` 必须 0 错误（跨页/多批次的术语漂移也会被抓出）。
5. **渲染**：从同一模型输出 PDF / DOCX / Markdown / HTML。

## 仓库结构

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

## 已知局限

- 提取器是启发式的 —— 针对单栏 LaTeX 论文调优；双栏或扫描版可能需微调（先审阅 `blocks.json`）。
- 跨页合段依赖英文大小写/标点信号（无大小写语言会退化为仅按句末标点判断）。
- PDF 叠译的 CJK 可能在词内断行（属“排版大致一致”可接受范围）；需要精修时用 DOCX/Markdown。

## 许可

[MIT](LICENSE) © 2026 qingmuhe
