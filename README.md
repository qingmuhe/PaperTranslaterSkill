<div align="center">

# PaperTranslator

**Translate academic PDFs without breaking them.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Agents](https://img.shields.io/badge/Agents-Codex%20%C2%B7%20Cursor%20%C2%B7%20CLI-7a5cff)](#-quick-start)
[![Outputs](https://img.shields.io/badge/Outputs-PDF%20%C2%B7%20DOCX%20%C2%B7%20Markdown%20%C2%B7%20HTML-2ea44f)](#-outputs-at-a-glance)
[![Math](https://img.shields.io/badge/Math-native%20OMML%20%C2%B7%20LaTeX-orange)](#-why)

**English** · [简体中文](README.zh-CN.md)

</div>

---

A portable **agent skill** (works with **OpenAI Codex**, **Cursor**, **any agent**, or as a plain **Python CLI**) that turns a research-paper PDF into a translated paper while keeping its **math, layout and terminology intact** — a layout-faithful PDF, an editable DOCX with native Word equations, and Markdown / HTML with real LaTeX math.

Created by [@qingmuhe](https://github.com/qingmuhe). MIT licensed.

## 🔎 Why

Most "translate this PDF" tools wreck the parts that matter: equations turn to gibberish, figures shift, terminology drifts, and paragraphs cut by page breaks stay split. PaperTranslator treats a paper as a *scientific document*, not plain text.

| Guarantee | How |
|---|---|
| **Meaning preserved** | Faithful academic translation; conditions, numbers and claims are not dropped. |
| **Terminology resolved, not transliterated** | A machine-checked glossary fixes the rendering of every technical term; method / dataset names stay in English. |
| **Formulas untouched** | Original glyphs in the PDF · **native editable OMML** in DOCX · **LaTeX** in Markdown/HTML. |
| **Layout preserved** | PDF overlays translated text on the original page, so figures, tables, equations and line numbers stay put. |
| **Cross-page paragraphs rejoined** | A paragraph split by a page break is stitched back into one continuous paragraph. |

## 📦 Outputs at a glance

| File | What you get |
|---|---|
| `paper.translated.pdf` | Translated text overlaid on the original page — formulas, figures, tables, line numbers pixel-identical. |
| `paper.translated.docx` | Editable; **display + inline equations are native Word equations (OMML)**; figures/tables are exact crops. |
| `paper.translated.md` | Real LaTeX math (`$$…$$` + `$…$`) and 译注 as `[^n]` footnotes. |
| `paper.translated.html` | Single self-contained page (images embedded), MathJax renders all math, footnotes linked. |

## 🚀 Quick start

The skill lives in [`skill/`](skill/) — a self-contained folder usable by any agent, or as plain Python CLIs.

### Any agent / skill loader
Point the agent at [`AGENTS.md`](AGENTS.md) and [`skill/SKILL.md`](skill/SKILL.md), or copy the folder into your agent's skills directory:
```bash
cp -r skill/ <your-agent-skills-dir>/paper-translator/
```
The workflow is agent-agnostic: **extract → glossary → translate → check → render**.

### Plain CLI
```bash
S=skill/scripts
python $S/pt_extract.py       paper.pdf -o work/blocks.json --pages 1-10
python $S/pt_make_template.py --blocks work/blocks.json --out work/translations.template.json --source-list work/source.txt
#      …fill work/translations.json (text per item; equations[id].latex for display math)…
python $S/pt_check_terms.py   --blocks work/blocks.json --translations work/translations.json --glossary work/glossary.json
python $S/pt_render.py        --blocks work/blocks.json --translations work/translations.json --source paper.pdf --outdir out --formats pdf,docx,md,html
```

## 🧩 How it works

1. **Extract** — a layout-aware block model (title / heading / body / caption / equation / figure / table).
2. **Glossary** — resolve each technical term's *field meaning* into `glossary.json` (names kept in English).
3. **Translate** — every block; display equations transcribed to LaTeX.
4. **Check** — `pt_check_terms.py` must report **0 errors** (catches drift across page batches too).
5. **Render** — PDF / DOCX / Markdown / HTML from the same model.

## 🛠 Requirements

```bash
pip install pymupdf python-docx reportlab fonttools
pip install latex2mathml mathml2omml        # optional: native editable Word equations
```
- A CJK font (e.g. `fonts-noto-cjk`) — auto-extracted and subset by the scripts.
- HTML output loads **MathJax** from the jsDelivr CDN at view time.

## 📁 Repository layout

```
skill/
├── SKILL.md                 # full workflow (agent instructions)
├── scripts/
│   ├── pt_core.py           # extraction + PDF overlay + crops
│   ├── pt_extract.py        # PDF → block model
│   ├── pt_make_template.py  # block model → translation template
│   ├── pt_check_terms.py    # terminology consistency checker
│   └── pt_render.py         # render PDF / DOCX / Markdown / HTML
└── references/
    ├── terminology.md       # term-resolution guide + example glossary
    └── glossary_example.json
```

## ⚠️ Limitations

- The extractor is heuristic — tuned for single-column LaTeX papers; two-column or scanned PDFs may need tuning (review `blocks.json` first).
- Cross-page rejoining uses English case/punctuation signals (falls back to punctuation-only for non-cased source languages).
- PDF overlay may break CJK lines mid-word (acceptable for "roughly identical" layout); DOCX/Markdown are cleaner for editing.

## 📄 License

[MIT](LICENSE) © 2026 qingmuhe
