# AGENTS.md

This repository ships **PaperTranslator**, an agent-agnostic skill for translating
academic PDF papers while preserving semantics, layout and equations.

Author: qingmuhe.

## What it does

Given a paper PDF, produce:
- a **layout-faithful PDF** (translated text overlaid on the original page; formulas / figures / tables / line numbers keep their exact original rendering),
- an editable **DOCX** with **native Word equations (OMML)** for display *and* inline math,
- a **Markdown** file with real **LaTeX** math and footnotes,
- a self-contained **HTML** page (MathJax), images embedded.

It also enforces **terminology consistency** (a machine-checked glossary), keeps
method/dataset names in English, attaches notes for uncertain terms, and rejoins
paragraphs split by page breaks.

## Where things are

- Full workflow / skill spec: [`​.claude/skills/paper-translator/SKILL.md`](.claude/skills/paper-translator/SKILL.md)
- Scripts (plain Python CLIs): [`​.claude/skills/paper-translator/scripts/`](.claude/skills/paper-translator/scripts/)
- Terminology guide + example glossary: [`​.claude/skills/paper-translator/references/`](.claude/skills/paper-translator/references/)

## Agent workflow (any agent)

1. `python .claude/skills/paper-translator/scripts/pt_extract.py paper.pdf -o work/blocks.json [--pages 1-10]`
2. `python .claude/skills/paper-translator/scripts/pt_make_template.py --blocks work/blocks.json --out work/translations.template.json --source-list work/source.txt`
3. Read `work/source.txt`; build `work/glossary.json` (start from `.claude/skills/paper-translator/references/glossary_example.json`); fill `work/translations.json` (`text` per item, `equations[id].latex` for display equations).
4. `python .claude/skills/paper-translator/scripts/pt_check_terms.py --blocks work/blocks.json --translations work/translations.json --glossary work/glossary.json` — must report **0 errors**.
5. `python .claude/skills/paper-translator/scripts/pt_render.py --blocks work/blocks.json --translations work/translations.json --source paper.pdf --outdir out --formats pdf,docx,md,html`

Rules of thumb: keep citations/variable names/numbers verbatim; keep method,
architecture and dataset names in English; preserve inline math tokens; translate
section titles but keep their numbers; label captions as `图 1：` / `表 1：`.

## Claude Code

If this repo is opened in Claude Code, the skill at
`.claude/skills/paper-translator/` is auto-discovered — invoke it with
`/paper-translator` or just ask to translate a paper.

## Other agents

Copy the skill folder into whatever directory your agent loads skills from, then
invoke it (or just ask the agent to translate a paper):

```bash
cp -r .claude/skills/paper-translator <your-agent-skills-dir>/paper-translator/
```

## Dependencies

```bash
pip install pymupdf python-docx reportlab fonttools
pip install latex2mathml mathml2omml   # optional: native Word equations
```
A CJK font is required (e.g. `fonts-noto-cjk`). HTML uses MathJax from CDN.
