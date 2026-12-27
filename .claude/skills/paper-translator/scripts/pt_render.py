#!/usr/bin/env python3
"""Render translated outputs from a block model + translations.

Usage:
    python pt_render.py --blocks work/blocks_main.json \
        --translations work/translations_main.json \
        --source paper.pdf --outdir out --formats pdf,docx,md

The block model comes from pt_extract.py; the translations file is authored by
the translator (the model) as JSON: {"items": {"<id>": {"text": "...", "note": "..."}}}.
Missing items fall back to the source text.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pt_core

# ---------------------------------------------------------------------------
# Inline math: detect unicode/notation math runs embedded in translated text and
# wrap them in $...$ (LaTeX). The SAME marked-up text feeds Markdown (rendered
# as $...$ by the viewer) and DOCX (each $...$ converted to a native OMML run).
# ---------------------------------------------------------------------------
_GREEK = {
    'α': r'\alpha', 'β': r'\beta', 'γ': r'\gamma', 'δ': r'\delta',
    'ε': r'\varepsilon', 'ζ': r'\zeta', 'η': r'\eta', 'θ': r'\theta',
    'ι': r'\iota', 'κ': r'\kappa', 'λ': r'\lambda', 'μ': r'\mu', 'µ': r'\mu',
    'ν': r'\nu', 'ξ': r'\xi', 'π': r'\pi', 'ρ': r'\rho', 'σ': r'\sigma',
    'τ': r'\tau', 'υ': r'\upsilon', 'φ': r'\varphi', 'χ': r'\chi', 'ψ': r'\psi',
    'ω': r'\omega', 'Γ': r'\Gamma', 'Δ': r'\Delta', 'Θ': r'\Theta',
    'Λ': r'\Lambda', 'Ξ': r'\Xi', 'Π': r'\Pi', 'Σ': r'\Sigma',
    'Υ': r'\Upsilon', 'Φ': r'\Phi', 'Ψ': r'\Psi', 'Ω': r'\Omega',
}
_SYM = {
    '∈': r'\in ', '∉': r'\notin ', '⊆': r'\subseteq ', '⊊': r'\subsetneq ',
    '⊂': r'\subset ', '⊃': r'\supset ', '⊇': r'\supseteq ', '∪': r'\cup ',
    '∩': r'\cap ', '∖': r'\setminus ', '≥': r'\geq ', '≤': r'\leq ',
    '≠': r'\neq ', '≈': r'\approx ', '∼': r'\sim ', '≃': r'\simeq ',
    '∝': r'\propto ', '∞': r'\infty ', '∂': r'\partial ', '∇': r'\nabla ',
    '∅': r'\varnothing', '±': r'\pm ', '×': r'\times ', '÷': r'\div ',
    '·': r'\cdot ', '∘': r'\circ ', '→': r'\to ', '←': r'\leftarrow ',
    '↔': r'\leftrightarrow ', '⇒': r'\Rightarrow ', '⇔': r'\Leftrightarrow ',
    '−': '-', '∑': r'\sum ', '∏': r'\prod ', '∫': r'\int ',
    'ĉ': r'\hat{c}', 'Ĉ': r'\hat{C}', 'ŷ': r'\hat{y}', 'ℓ': r'\ell ',
    '′': "'",
}
_SUPS = {c: str(i) for i, c in enumerate("⁰¹²³⁴⁵⁶⁷⁸⁹")}
_SUPS.update({'⁻': '-', '⁺': '+', 'ᵏ': 'k', 'ⁿ': 'n'})
_SUP_RE = re.compile("[" + "".join(_SUPS) + "]+")

_MATH_CHARS = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "
    "∈∉⊆⊊⊂⊃⊇∪∩∖≥≤≠≈∼≃∝∞∂∇∅±×÷·∘→←↔⇒⇔−+*/=<>^_{}[]()|,.:′'!%ĉĈŷℓ"
    + "".join(_GREEK) + "".join(_SUPS))
_STRONG = set("∈∉⊆⊊⊂⊃⊇∪∩∖≥≤≠≈∼≃∝∞∂∇∅±×÷·∘→←↔⇒⇔^_=<>" + "".join(_GREEK))
_PROTECT = ["r.v.", "et al.", "i.e.", "e.g.", "cf.", "vs.",
            "Fig.", "Figs.", "Tab.", "Sec.", "App."]
_SUB_WORDS = ["int", "mono", "MI", "pre", "sg", "task", "concept", "label"]


def _to_latex(expr: str) -> str:
    s = expr
    for tok in _PROTECT:
        s = s.replace(tok, tok + "\u0000")
    s = s.replace("{", r"\{").replace("}", r"\}")
    s = _SUP_RE.sub(lambda m: "^{" + "".join(_SUPS[c] for c in m.group(0)) + "}", s)
    s = re.sub(r"\^\(([^()]*)\)", r"^{\1}", s)
    s = re.sub(r"_\(([^()]*)\)", r"_{\1}", s)
    s = re.sub(r"\^([+\-]?[A-Za-z0-9]+)", r"^{\1}", s)
    s = re.sub(r"_([+\-]?[A-Za-z0-9]+)", r"_{\1}", s)
    s = re.sub(r"_(?![{\w])([^\s])", r"_{\1}", s)
    s = re.sub(r"(?<=[A-Za-z])\*", r"^{*}", s)
    for u, l in _GREEK.items():
        s = s.replace(u, l)
    for u, l in _SYM.items():
        s = s.replace(u, l)
    for w in ["log", "exp", "max", "min", "sup", "inf", "lim"]:
        s = re.sub(r"(?<![A-Za-z\\])" + w + r"(?![A-Za-z])", r"\\" + w, s)
    s = re.sub(r"(?<![A-Za-z\\])Uniform(?![A-Za-z])", r"\\mathrm{Uniform}", s)
    s = re.sub(r"(?<![A-Za-z\\])sg(?![A-Za-z])", r"\\mathrm{sg}", s)
    for w in _SUB_WORDS:
        s = s.replace("_{" + w + "}", "_{\\mathrm{" + w + "}}")
    s = re.sub(r"(?<=\s)\|(?=\s)", r"\\mid", s)
    s = s.replace("\u0000", "")
    s = re.sub(r" {2,}", " ", s)
    return s.strip()


def _wrap_runs(text: str) -> str:
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] in _MATH_CHARS:
            j = i
            while j < n and text[j] in _MATH_CHARS:
                j += 1
            run = text[i:j]
            core = run.strip()
            if core and any(c in _STRONG for c in core) and len(core) <= 140:
                lead = run[:len(run) - len(run.lstrip())]
                trail = run[len(run.rstrip()):]
                out.append(lead + "$" + _to_latex(core) + "$" + trail)
            else:
                out.append(run)
            i = j
        else:
            out.append(text[i]); i += 1
    return "".join(out)


def mark_inline_math(text: str) -> str:
    """Wrap inline math runs in $...$ for Markdown AND DOCX."""
    if " \\ " in text:                    # "C \\ S" set difference
        text = re.sub(r"\s*\\\s*", " \u2216 ", text)
    # protect abbreviations so they are not absorbed into a math run
    for tok in _PROTECT:
        text = text.replace(tok, tok + "\u0001")
    marked = _wrap_runs(text)
    return marked.replace("\u0001", "")


def _normalize_latex_for_omml(s: str) -> str:
    s = re.sub(r"\\tag\{[^}]*\}", "", s)
    for a, b in [(r"\bigl|", r"\left|"), (r"\bigr|", r"\right|"),
                 (r"\bigl", r"\left"), (r"\bigr", r"\right"),
                 (r"\!", ""), (r"\;", r"\ "), (r"\quad", r"\ "),
                 (r"\qquad", r"\ \ \ ")]:
        s = s.replace(a, b)
    return s


def latex_to_omml_element(latex: str):
    """Convert a LaTeX string to an OMML (native Word equation) XML element.
    Returns None if the optional converter libraries are unavailable or fail."""
    try:
        from latex2mathml.converter import convert as latex2mathml
        import mathml2omml
        from docx.oxml import parse_xml
    except Exception:
        return None
    try:
        omml = mathml2omml.convert(latex2mathml(_normalize_latex_for_omml(latex)))
        if isinstance(omml, (bytes, bytearray)):
            omml = omml.decode("utf-8", "ignore")
        if "xmlns:m" not in omml:
            omml = omml.replace(
                "<m:oMath",
                '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"',
                1)
        return parse_xml(omml)
    except Exception:
        return None


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def tr_of(item, trans):
    t = trans.get("items", {}).get(item["id"])
    if t and t.get("text"):
        return t
    return {"text": item.get("text", ""), "note": t.get("note") if t else None}


# ---------------------------------------------------------------------------
# Cross-page paragraph stitching (for DOCX / Markdown / HTML only; PDF keeps the
# original pagination). A paragraph cut by a page break is detected from the
# ORIGINAL English text: the fragment at the bottom of a page has no terminal
# punctuation, and the next page's first body fragment starts lowercase; we then
# concatenate the two TRANSLATIONS into a single continuous paragraph.
# ---------------------------------------------------------------------------
_TERMINAL = re.compile(r'[.?!:;]["\u201d\u2019)\]]?\s*$')


def _en_open(src: str) -> bool:
    """True if an English fragment does not end a sentence/paragraph."""
    return not _TERMINAL.search((src or "").strip())


def _starts_lower_or_symbol(src: str) -> bool:
    s = (src or "").strip()
    return bool(s) and not ("A" <= s[0] <= "Z")


def _join_zh(a: str, b: str) -> str:
    a = (a or "").rstrip()
    b = (b or "").lstrip()
    if a and b and a[-1].isascii() and a[-1].isalnum() and b[0].isascii() and b[0].isalnum():
        return a + " " + b
    return a + b


def _join_en(a: str, b: str) -> str:
    a = (a or "").rstrip()
    b = (b or "").lstrip()
    if a.endswith("-"):
        return a[:-1] + b
    return a + " " + b


def prepare_items(model, trans):
    """Flatten pages into one ordered list with translations resolved, then
    stitch paragraphs broken across page boundaries (and caption continuations)."""
    items = []
    for p in model["pages"]:
        for it in p["items"]:
            if it["kind"] in ("lineno", "header", "footer"):
                continue
            d = dict(it)
            d["_page"] = p["page"]
            if it.get("translatable"):
                t = tr_of(it, trans)
                d["_zh"] = t["text"]
                d["_note"] = t.get("note")
            items.append(d)

    # (a) caption continuation: e.g. "Figure 2: … Ω_pre" + "C ). …" on same page
    res = []
    for it in items:
        if res and res[-1]["kind"] == "caption" and it["kind"] == "body":
            cap = res[-1]
            if _en_open(cap["text"]) and (
                    it["text"].strip()[:1].islower()
                    or re.match(r'^[A-Z]\s*[\)\],]', it["text"].strip())):
                cap["_zh"] = _join_zh(cap.get("_zh", ""), it.get("_zh", ""))
                cap["text"] = _join_en(cap["text"], it["text"])
                if it.get("_note"):
                    cap["_note"] = ((cap.get("_note") or "") + " " + it["_note"]).strip()
                continue
        res.append(it)
    items = res

    # (b) page-boundary paragraph merge
    groups, order = {}, []
    for it in items:
        pg = it["_page"]
        if pg not in groups:
            groups[pg] = []
            order.append(pg)
        groups[pg].append(it)
    for a_i in range(len(order) - 1):
        gA, gB = groups[order[a_i]], groups[order[a_i + 1]]
        A = next((x for x in reversed(gA) if x["kind"] == "body"), None)
        # B = first body fragment on the next page before any heading; floats
        # (figure/table/caption/equation) are skipped; a heading blocks merging.
        B = None
        for x in gB:
            if x["kind"] == "heading":
                break
            if x["kind"] == "body" and _starts_lower_or_symbol(x["text"]):
                B = x
                break
        if A and B and _en_open(A["text"]):
            A["_zh"] = _join_zh(A.get("_zh", ""), B.get("_zh", ""))
            A["text"] = _join_en(A["text"], B["text"])
            if B.get("_note"):
                A["_note"] = ((A.get("_note") or "") + " " + B["_note"]).strip()
            gB.remove(B)

    flat = []
    for pg in order:
        flat.extend(groups[pg])
    return flat



# --------------------------------------------------------------------------- #
def render_pdf(source, model, trans, out_path, workdir):
    fonts = pt_core.ensure_cjk_fonts(os.path.join(workdir, "fonts"))
    items = {}
    for page in model["pages"]:
        for it in page["items"]:
            if it.get("translatable"):
                t = trans.get("items", {}).get(it["id"])
                if t:
                    items[it["id"]] = t
    # subset the CJK fonts to the characters actually used (keeps PDF small)
    all_texts = [v.get("text", "") for v in items.values()]
    fonts = pt_core.build_subset_fonts(fonts, all_texts, os.path.join(workdir, "fonts"))
    stats = pt_core.overlay_pdf(source, model, items, out_path, fonts)
    print(f"  PDF  -> {out_path}  {stats}")
    return stats


# --------------------------------------------------------------------------- #
def _setup_docx_fonts(doc):
    from docx.oxml.ns import qn
    from docx.shared import Pt
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(10.5)
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), "Noto Serif CJK SC")


def _heading_level(text):
    m = text.strip()
    if m[:1].isdigit():
        # count dot-separated numeric parts before the title
        num = m.split(" ")[0]
        depth = num.count(".") + 1
        return min(depth + 1, 4)   # top section -> level 2
    return 2


def render_docx(source, model, trans, out_path, workdir):
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()
    _setup_docx_fonts(doc)
    img_dir = os.path.join(workdir, "docx_images")
    os.makedirs(img_dir, exist_ok=True)

    def add_note(par, note):
        if not note:
            return
        r = par.add_run(f"  〔译注：{note}〕")
        r.italic = True
        r.font.size = Pt(8.5)
        r.font.color.rgb = RGBColor(0xB0, 0x30, 0x30)

    def add_marked(par, marked, italic=False, size=None):
        """Append text with inline $...$ math converted to native OMML runs."""
        parts = marked.split("$")
        for idx, part in enumerate(parts):
            if idx % 2 == 1:                       # math segment
                el = latex_to_omml_element(part)
                if el is not None:
                    par._p.append(el)
                elif part:
                    r = par.add_run(part)
                    if italic:
                        r.italic = True
                    if size:
                        r.font.size = Pt(size)
            elif part:
                r = par.add_run(part)
                if italic:
                    r.italic = True
                if size:
                    r.font.size = Pt(size)

    for it in prepare_items(model, trans):
            kind = it["kind"]
            if kind in ("figure", "table", "equation"):
                # Equations: prefer a NATIVE, editable Word equation (OMML).
                if kind == "equation":
                    eq = trans.get("equations", {}).get(it["id"])
                    if eq and eq.get("latex"):
                        el = latex_to_omml_element(eq["latex"])
                        if el is not None:
                            par = doc.add_paragraph()
                            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                            par._p.append(el)
                            if eq.get("tag"):
                                r = par.add_run(f"\u2003({eq['tag']})")
                                r.font.size = Pt(9)
                            continue
                # Fallback (figures/tables, or equation with no/omml-failed latex)
                png = os.path.join(img_dir, f"{it['id']}.png")
                pt_core.crop_region(source, it["_page"], it["bbox"], png)
                par = doc.add_paragraph()
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                wpt = it["bbox"][2] - it["bbox"][0]
                width_in = min(wpt / 72.0, 6.3)
                try:
                    par.add_run().add_picture(png, width=Inches(width_in))
                except Exception:
                    par.add_run(f"[{kind}]")
                continue
            if not it.get("translatable"):
                continue
            text = it.get("_zh", "")
            if kind == "title":
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = p.add_run(text)
                r.bold = True
                r.font.size = Pt(16)
            elif kind == "heading":
                p = doc.add_heading(level=_heading_level(text))
                p.text = text
            elif kind == "caption":
                p = doc.add_paragraph()
                add_marked(p, mark_inline_math(text), italic=True, size=9.5)
            else:
                p = doc.add_paragraph()
                p.paragraph_format.first_line_indent = Pt(0)
                add_marked(p, mark_inline_math(text))
            add_note(p, it.get("_note"))
    doc.save(out_path)
    print(f"  DOCX -> {out_path}")


# --------------------------------------------------------------------------- #
def render_md(source, model, trans, out_path, workdir):
    img_dir = os.path.join(workdir, "md_images")
    os.makedirs(img_dir, exist_ok=True)
    lines = []
    meta = trans.get("meta", {})
    lines.append("---")
    lines.append(f"source: {os.path.basename(source)}")
    if meta.get("target_lang"):
        lines.append(f"target_lang: {meta['target_lang']}")
    lines.append("generator: paper-translator")
    lines.append("---\n")
    if meta.get("title"):
        lines.append(f"# {meta['title']}\n")
    notes = []   # (index, note_text) collected as Markdown footnotes

    for it in prepare_items(model, trans):
            kind = it["kind"]
            if kind in ("figure", "table", "equation"):
                # Display equations -> real LaTeX math (rendered by the Markdown
                # viewer) when available; otherwise (and for figures/tables)
                # fall back to an exact crop of the source page.
                if kind == "equation":
                    eq = trans.get("equations", {}).get(it["id"])
                    if eq and eq.get("latex"):
                        tag = eq.get("tag")
                        body = eq["latex"]
                        block = "$$\n" + body + ("\n\\tag{" + str(tag) + "}" if tag else "") + "\n$$"
                        lines.append(block + "\n")
                        continue
                png = os.path.join(img_dir, f"{it['id']}.png")
                pt_core.crop_region(source, it["_page"], it["bbox"], png)
                rel = os.path.relpath(png, os.path.dirname(out_path))
                alt = {"figure": "figure", "table": "table", "equation": "equation"}[kind]
                lines.append(f"![{alt}]({rel})\n")
                continue
            if not it.get("translatable"):
                continue
            text = it.get("_zh", "").strip()
            note = it.get("_note")
            if kind == "title":
                if not meta.get("title"):
                    lines.append(f"# {text}\n")
            elif kind == "heading":
                level = _heading_level(text)
                lines.append(f"{'#' * level} {text}\n")
            elif kind == "caption":
                lines.append(f"*{mark_inline_math(text)}*\n")
            else:
                text = mark_inline_math(text)
                if note:
                    notes.append((len(notes) + 1, note))
                    text = f"{text}[^{len(notes)}]"
                lines.append(f"{text}\n")

    if notes:
        lines.append("\n## 译注\n")
        for idx, n in notes:
            lines.append(f"[^{idx}]: 〔译注〕{n}")
        lines.append("")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"  MD   -> {out_path}")


# --------------------------------------------------------------------------- #
_MATHJAX = """<script>
window.MathJax = {
  tex: {inlineMath: [['$','$']], displayMath: [['$$','$$']], processEscapes: true},
  options: {skipHtmlTags: ['script','noscript','style','textarea','pre','code']}
};
</script>
<script async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>"""

_HTML_CSS = """
:root{--fg:#1a1a1a;--muted:#666;--line:#e6e6ee;--accent:#7a5cff;--bg:#fff}
@media (prefers-color-scheme:dark){:root{--fg:#e8e8ea;--muted:#a8a8b3;--line:#33333d;--bg:#141418}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
 font:16px/1.75 "Noto Serif CJK SC","Songti SC",Georgia,"Times New Roman",serif}
main{max-width:820px;margin:0 auto;padding:48px 20px 96px}
h1{font-size:1.7em;line-height:1.3;text-align:center;margin:.2em 0 1em}
h2,h3,h4{line-height:1.35;margin:1.6em 0 .5em}
p{margin:.6em 0;text-align:justify}
.caption{color:var(--muted);font-size:.92em;border-left:3px solid var(--line);padding:.2em 0 .2em .8em}
.eq{overflow-x:auto;margin:1em 0;text-align:center}
img{max-width:100%;height:auto;display:block;margin:.8em auto}
.meta{color:var(--muted);font-size:.85em;text-align:center;margin-bottom:2em}
sup.fn{font-size:.7em}
sup.fn a{color:var(--accent);text-decoration:none}
.notes{border-top:1px solid var(--line);margin-top:3em;padding-top:1em;font-size:.9em;color:var(--muted)}
.notes li{margin:.3em 0}
.notes li:target{background:rgba(122,92,255,.12)}
"""


def render_html(source, model, trans, out_path, workdir):
    """Self-contained HTML: MathJax-rendered math, footnotes, embedded images."""
    import base64
    import html as _html
    img_dir = os.path.join(workdir, "html_images")
    os.makedirs(img_dir, exist_ok=True)
    meta = trans.get("meta", {})
    notes = []
    body = []

    def esc(s):
        return _html.escape(s, quote=False)

    for it in prepare_items(model, trans):
            kind = it["kind"]
            if kind in ("figure", "table", "equation"):
                if kind == "equation":
                    eq = trans.get("equations", {}).get(it["id"])
                    if eq and eq.get("latex"):
                        tag = ("\\tag{" + str(eq["tag"]) + "}") if eq.get("tag") else ""
                        body.append(f'<div class="eq">$$\n{eq["latex"]}\n{tag}\n$$</div>')
                        continue
                # crop -> base64 embedded image
                png = os.path.join(img_dir, f"{it['id']}.png")
                pt_core.crop_region(source, it["_page"], it["bbox"], png)
                with open(png, "rb") as fh:
                    b64 = base64.b64encode(fh.read()).decode("ascii")
                body.append(f'<img alt="{kind}" src="data:image/png;base64,{b64}">')
                continue
            if not it.get("translatable"):
                continue
            text = it.get("_zh", "")
            note = it.get("_note")
            if kind == "title":
                if not meta.get("title"):
                    body.append(f"<h1>{esc(text)}</h1>")
            elif kind == "heading":
                lvl = min(_heading_level(text) + 0, 4)   # 2..4
                body.append(f'<h{lvl}>{esc(text)}</h{lvl}>')
            elif kind == "caption":
                body.append(f'<p class="caption"><em>{esc(mark_inline_math(text))}</em></p>')
            else:
                marked = esc(mark_inline_math(text))
                if note:
                    notes.append((len(notes) + 1, note))
                    marked += f'<sup class="fn"><a href="#fn{len(notes)}">[{len(notes)}]</a></sup>'
                body.append(f"<p>{marked}</p>")

    title = meta.get("title") or os.path.basename(source)
    parts = ['<!doctype html><html lang="zh"><head><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             f"<title>{esc(title)}</title>", _MATHJAX, f"<style>{_HTML_CSS}</style></head><body><main>",
             f'<div class="meta">译文 · 源文件：{esc(os.path.basename(source))}'
             + (f" · 目标语言：{esc(meta['target_lang'])}" if meta.get("target_lang") else "") + "</div>"]
    if meta.get("title"):
        parts.append(f"<h1>{esc(meta['title'])}</h1>")
    parts += body
    if notes:
        parts.append('<div class="notes"><h3>译注</h3><ol>')
        for idx, n in notes:
            parts.append(f'<li id="fn{idx}">{esc(n)}</li>')
        parts.append("</ol></div>")
    parts.append("</main></body></html>")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    print(f"  HTML -> {out_path}")


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blocks", required=True)
    ap.add_argument("--translations", required=True)
    ap.add_argument("--source", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--formats", default="pdf,docx,md,html")
    args = ap.parse_args()

    model = load(args.blocks)
    trans = load(args.translations)
    os.makedirs(args.outdir, exist_ok=True)
    workdir = args.workdir or args.outdir
    os.makedirs(workdir, exist_ok=True)
    base = os.path.splitext(os.path.basename(args.source))[0]

    fmts = {f.strip() for f in args.formats.split(",")}
    if "pdf" in fmts:
        render_pdf(args.source, model, trans,
                   os.path.join(args.outdir, base + ".translated.pdf"), workdir)
    if "docx" in fmts:
        render_docx(args.source, model, trans,
                    os.path.join(args.outdir, base + ".translated.docx"), workdir)
    if "md" in fmts:
        render_md(args.source, model, trans,
                  os.path.join(args.outdir, base + ".translated.md"), workdir)
    if "html" in fmts:
        render_html(args.source, model, trans,
                    os.path.join(args.outdir, base + ".translated.html"), workdir)


if __name__ == "__main__":
    main()
