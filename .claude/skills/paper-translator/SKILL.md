---
name: paper-translator
description: Translate an academic paper PDF into another language while preserving meaning, layout, and every equation/figure/table. Produces a layout-faithful PDF (translated text overlaid on the original page, so formulas, figures and tables keep their exact original rendering), plus editable DOCX (native OMML equations), Markdown and a self-contained HTML preview (MathJax-rendered math). Use when the user asks to "translate this paper/PDF", "把论文翻译成中文", "转译 PDF 论文", or wants a translated paper keeping the original typesetting and symbols. Handles domain terminology carefully (no literal translation of technical terms) and can attach margin notes for uncertain terms.
---

# Paper Translator

Translate a scholarly PDF into a target language without breaking its scientific
content. Three qualities are non-negotiable:

1. **Meaning preserved** — faithful academic translation, not paraphrase that
   drops claims, conditions, or numbers.
2. **Terminology resolved, not transliterated** — proper nouns and abstract
   technical terms are translated according to their *actual meaning in the
   field*, via a glossary, never by naive literal substitution. Uncertain terms
   get a margin note instead of a guess embedded in the body.
3. **Symbols untouched** — equations, inline math, variable names and citations
   keep their original form. We never re-typeset math.

> **Agent-agnostic.** This skill is not tied to Claude Code. It is a portable
> `SKILL.md` + plain-Python CLI toolkit usable by **Claude Code, OpenAI Codex,
> Cursor, or any agent** (see `AGENTS.md` at the repo root). The workflow —
> extract → glossary → translate → check → render — is the same everywhere.

## How it achieves layout fidelity

The **PDF output is an overlay**: the skill extracts the original page, blanks
only the *prose* text of each translatable block, and writes the translation into
the same rectangle in a CJK-capable serif font (auto-shrinking to fit). Everything
that is not prose — displayed equations (Computer-Modern / STIX / Symbol glyphs),
raster figures, tabular bodies, margin line numbers, running headers — is left
pixel-identical and exactly where it was. That is why the result "排版与源 PDF 大致一致"
while formulas and figures look untouched.

The **DOCX / Markdown** outputs are clean, editable reading documents built from
the same block model. Figures and tables are embedded as exact crops of the
source page. **Markdown renders ALL math as real LaTeX** — display equations as
`$$ … $$`, and inline symbols/expressions as `$…$` — and renders 译注 as Markdown
**footnotes**. **DOCX emits NATIVE, editable Word equations (OMML) for both
display and inline math** when `latex2mathml`+`mathml2omml` are installed
(otherwise it falls back to exact crops for display equations and plain text for
inline), and its 译注 appear as inline notes.

The **HTML** output is a single self-contained page (images base64-embedded) that
loads MathJax (jsDelivr CDN) to render every display and inline equation, with
译注 as a linked footnote list — a one-file preview that "just works" in a browser
and needs no editor plugins.

**Cross-page paragraphs are rejoined** in DOCX/Markdown/HTML (not PDF, which
keeps its pagination): the fragment at a page bottom is detected from the English
source (no terminal punctuation + next page's first body starts lowercase), and
the two translations are concatenated into one continuous paragraph; split figure
captions are reattached too.

## Requirements

```
pip install pymupdf python-docx reportlab fonttools
# optional, to emit NATIVE editable Word equations in the DOCX (OMML):
pip install latex2mathml mathml2omml
```
A CJK font must exist (e.g. `fonts-noto-cjk`). The scripts auto-extract a
Simplified-Chinese face from a system `.ttc` and subset it to the glyphs used.

## Workflow

All commands assume `SKILL_DIR` = this skill's directory and a work dir `work/`.

### 1. Extract a layout-aware block model
```bash
python "$SKILL_DIR/scripts/pt_extract.py" paper.pdf -o work/blocks.json --pages 1-10
```
`--pages` is optional (default: whole document). Output classifies every block as
`title / heading / body / caption / equation / figure / table / header / lineno /
footer` and decides `translatable`. **Review the summary** — if a paper uses an
unusual layout, inspect `blocks.json` and adjust heuristics in `pt_core.py`
(`PROSE_FONT_PREFIXES`, `MATH_FONT_MARKERS`, size thresholds) or add per-item
overrides.

### 2. Build a translation template + readable source list
```bash
python "$SKILL_DIR/scripts/pt_make_template.py" --blocks work/blocks.json \
    --out work/translations.template.json --source-list work/source.txt
```

### 3. Resolve terminology into a glossary first (requirement 2)
Read `work/source.txt`. Identify the paper's domain and every technical term.
For each, decide the accepted translation **in that field** (see
`references/terminology.md`). Record a glossary. Do not translate term-by-term;
understand each term's meaning in context. Examples from an ML/interpretability
paper:

| source term | do NOT write | write | why |
|---|---|---|---|
| benign leakage | 善良的漏水 | 良性泄漏 | "leakage" = information leakage (信息泄漏), benign = 不损害性能的 |
| localisation | 本地化/定位 | 局部化 | means assigning information to the matching concept dimension |
| intervenability | 可插入性 | 可干预性 | ability to improve via concept intervention |
| sufficiency | 充足 | 充分性 | information-theoretic sufficiency |
| residual pathway | 剩余小路 | 残差通路 | standard DL term |

If a term is genuinely ambiguous, choose the best rendering **and** add a
`"note"` so it appears as a margin annotation (PDF) / superscript note (MD) /
inline note (DOCX) — never invent meaning silently.

**Save the glossary as `work/glossary.json`** — start from
`references/glossary_example.json`. It is the *single source of truth* for
renderings and is machine-checked in step 5. Use **one** glossary for the whole
paper, even when you translate it in several page batches: that is what
guarantees a term is rendered identically everywhere. Fields per entry:
`en` (source variants), `zh` (canonical), `accept` (allowed variants, incl. minor
part-of-speech forms such as 干预/干预性), `strict` (forbid drift),
`keep` (keep the Latin name — datasets/methods like `CUB`, `CEM`, `D-CRM`),
`blacklist` (forbidden renderings such as 本地化 for localisation).

### 4. Fill the translations
Copy `translations.template.json` to `work/translations.json` and fill `"text"`
for every item. Rules:
- Keep citations `(Author et al., 2020)` verbatim; keep Latin variable names,
  numbers, units, % and statistical values verbatim.
- Preserve inline math tokens roughly as extracted (`L_int`, `R_S`, `Δ_S`,
  `ĉ_i`, `C × R^μ`). They need not be beautified; the displayed equations are
  kept as original glyphs anyway.
- Section headings: keep the number, translate the title (`3.2 ...` → `3.2 …`).
- Captions: prefix with the translated label (`Figure 1:` → `图 1：`).
- **Method / architecture / dataset / metric names stay in English — do NOT
  translate them**: `Concept Bottleneck Model (CBM)`, `Hybrid CBM`,
  `Concept Embedding Model (CEM)`, `IntCEM`, `D-CRM`, `CUB`, `AwA2`, `CIFAR10`,
  `ROC-AUC`, `top-1`. Keep the acronym after first mention. (These are the
  glossary entries with `"keep": true`; the checker enforces they are not dropped
  or translated.) Generic category/technical words (concept-based models,
  sufficiency, localisation, residual pathway, …) *are* translated.
- Any item left blank falls back to the source text (so push coverage to 100%).
- **Display equations → real LaTeX for Markdown.** The template pre-lists every
  equation id under `"equations"`. Fill
  `translations["equations"][id] = {"latex": "...", "tag": "1"}` (omit `tag` for
  unnumbered display equations). The Markdown output then emits `$$ … $$` that
  the viewer renders as typeset math; PDF keeps the original equation glyphs;
  DOCX emits a native OMML equation (crop only if converters are missing).
  Transcribe LaTeX from the rendered equations (or, if `pix2tex`/LaTeX-OCR is
  installed, auto-OCR then correct). **Inline math is detected automatically**:
  runs containing symbols/subscripts/superscripts are wrapped in `$…$` for
  Markdown and converted to native OMML runs in DOCX (abbreviations such as
  `r.v.`, `et al.` and method names are protected from being absorbed).

### 5. Enforce terminology consistency (mandatory)
```bash
python "$SKILL_DIR/scripts/pt_check_terms.py" \
    --blocks work/blocks.json \
    --translations work/translations.json [more_batches.json ...] \
    --glossary work/glossary.json --report work/term_report.txt
```
This fails (exit 1) if any glossary term is missing or uses a forbidden rendering,
and warns if a `strict` term drifts between variants or a `keep` proper noun is
dropped in some item. **Do not render until it reports 0 errors and you have
resolved the warnings.** Pass every translation file here when you translate in
several page batches, so cross-batch drift is also caught.

### 6. Render all output formats
```bash
python "$SKILL_DIR/scripts/pt_render.py" --blocks work/blocks.json \
    --translations work/translations.json --source paper.pdf \
    --outdir out --formats pdf,docx,md,html
```
Produces:
- `*.translated.pdf` — overlay, layout-faithful.
- `*.translated.docx` — editable; native OMML equations, images for figures/tables.
- `*.translated.md` — LaTeX math (`$$…$$` + `$…$`) + footnotes (`mirrors md_images/`).
- `*.translated.html` — **self-contained HTML** (images base64-embedded), MathJax
  renders all display + inline math and notes as footnotes; open in any browser.
  (MathJax loads from the jsDelivr CDN at view time.)
Any subset of formats is allowed.

### 7. QA before delivering
- `pdftotext` a few pages of the PDF: confirm Chinese is present and the prose
  English is gone, while equation glyphs and table numbers remain.
- Rasterise a few pages (`pdftoppm -png`) and eyeball the PDF: title, a formula
  page, a figure page, a table page.
- Check `stats` from rendering: `overflow` should be empty (non-empty ⇒ a block
  was shrunk below ~6pt; widen its bbox or shorten the translation).
- Open the DOCX/MD and confirm equations/figures appear and notes are placed.
- Re-run the term checker after any edit; keep `work/term_report.txt` with the
  deliverable as evidence of consistency.

## Design notes / limitations
- The extractor is heuristic. It works well on single-column LaTeX papers
  (the common case). Two-column layouts, scanned PDFs, or exotic fonts may need
  heuristic tuning; always run step 1 and review before trusting step 6.
- Overlay text may break CJK lines mid-word — acceptable for "roughly identical"
  layout; the reading-oriented DOCX/MD are cleaner for editing.
- Default outputs are generated for the pages you extracted; run the pipeline on
  the remaining page ranges (e.g. appendix) to translate the whole paper.
