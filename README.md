# PaperTranslator

**English** | [简体中文](README.zh-CN.md)

> A portable **agent skill** for translating academic PDF papers *without breaking them* — a layout-faithful PDF, an editable DOCX with **native Word equations**, and Markdown / HTML with **real LaTeX math**. Works with **Claude Code, OpenAI Codex, Cursor**, or as a **plain Python CLI**.

Created by [@qingmuhe](https://github.com/qingmuhe).

---

## Why

Most "translate this PDF" tools wreck the parts that matter: equations turn to gibberish, figures/tables shift, terminology drifts, and paragraphs cut by page breaks stay split. PaperTranslator treats a paper as a *scientific document*, not plain text:

- **Meaning preserved** — faithful academic translation; conditions, numbers and claims are not dropped.
- **Terminology resolved, not transliterated** — a machine-checked glossary fixes the rendering of every technical term; method / dataset names stay in English.
- **Formulas untouched** — equations keep their exact original glyphs in the PDF, become **native editable OMML** in DOCX, and render as **LaTeX** in Markdown/HTML.
- **Layout preserved** — the PDF output overlays translated text on the original page, so figures, tables, equations and line numbers keep their exact position.
- **Cross-page paragraphs rejoined** — a paragraph split by a page break is stitched back into one continuous paragraph in DOCX/Markdown/HTML.

## Features

| | |
|---|---|
| Outputs | `PDF` (layout-faithful overlay) · `DOCX` (native OMML equations) · `Markdown` (LaTeX math + footnotes) · self-contained `HTML` (MathJax) |
| Equations | display **and** inline math detected automatically; PDF keeps original glyphs, DOCX native OMML, MD/HTML LaTeX |
| Terminology | `glossary.json` (strict / keep / blacklist) + `pt_check_terms.py` consistency checker (fails on drift) |
| Method/dataset names | kept in English (Concept Bottleneck Model, Hybrid CBM, CEM, CUB, …) |
| Uncertain terms | margin notes (PDF) / Markdown footnotes / inline notes (DOCX) |
| Page breaks | paragraphs split across pages are automatically rejoined |
| Agents | Claude Code, OpenAI Codex, Cursor, or plain CLI |

## Supported agents & installation

The skill lives in [`​.claude/skills/paper-translator/`](.claude/skills/paper-translator/) — a Claude Code skill that is also fully usable by any other agent (the scripts are plain Python CLIs).

### Claude Code
Auto-discovered when this repo is your project. Just ask *“把这篇 PDF 论文翻译成中文”* (or run the `/paper-translator` skill). To install globally:
```bash
cp -r .claude/skills/paper-translator ~/.claude/skills/
```

### OpenAI Codex / Cursor / other agents
Point the agent at [`AGENTS.md`](AGENTS.md) and [`​.claude/skills/paper-translator/SKILL.md`](.claude/skills/paper-translator/SKILL.md). The `scripts/*.py` are ordinary CLIs an agent (or you) can call directly. The workflow is agent-agnostic: **extract → glossary → translate → check → render**.

### Plain CLI
```bash
S=.claude/skills/paper-translator/scripts
python $S/pt_extract.py paper.pdf -o work/blocks.json --pages 1-10
python $S/pt_make_template.py --blocks work/blocks.json --out work/translations.template.json --source-list work/source.txt
#   ...fill work/translations.json (text per item + equations[i].latex)...
python $S/pt_check_terms.py --blocks work/blocks.json --translations work/translations.json --glossary work/glossary.json
python $S/pt_render.py --blocks work/blocks.json --translations work/translations.json --source paper.pdf --outdir out --formats pdf,docx,md,html
```

## Requirements

```bash
pip install pymupdf python-docx reportlab fonttools
pip install latex2mathml mathml2omml        # optional: native editable Word equations
```
- A CJK font (e.g. `fonts-noto-cjk`) — auto-extracted and subset by the scripts.
- HTML output loads **MathJax** from the jsDelivr CDN at view time.

## Outputs

| File | What you get |
|---|---|
| `*.translated.pdf` | Translated text overlaid on the original page — formulas, figures, tables and line numbers stay pixel-identical. |
| `*.translated.docx` | Editable document; **display + inline equations are native Word equations (OMML)**; figures/tables are exact crops. |
| `*.translated.md` | Markdown with real LaTeX math (`$$…$$` + `$…$`) and 译注 as `[^n]` footnotes. |
| `*.translated.html` | Single self-contained page (images embedded), MathJax renders all math, footnotes linked. |

## How it works

1. **Extract** a layout-aware block model (title / heading / body / caption / equation / figure / table).
2. **Resolve terminology** into `glossary.json` (the field meaning of each term; names kept in English).
3. **Translate** every block (display equations transcribed to LaTeX).
4. **Check** terminology consistency — `pt_check_terms.py` must report 0 errors (catches drift across page batches too).
5. **Render** PDF / DOCX / Markdown / HTML from the same model.

## Repository layout

```
.claude/skills/paper-translator/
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

## Limitations

- The extractor is heuristic — tuned for single-column LaTeX papers; two-column or scanned PDFs may need tuning (review `blocks.json` first).
- Cross-page rejoining uses English case/punctuation signals (falls back to punctuation-only for non-cased source languages).
- PDF overlay may break CJK lines mid-word (acceptable for "roughly identical" layout); DOCX/Markdown are cleaner for editing.

## License

[MIT](LICENSE) © 2026 qingmuhe
