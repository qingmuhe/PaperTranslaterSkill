#!/usr/bin/env python3
"""Core engine for the PaperTranslater skill.

Responsibilities
----------------
1. Extract a PDF into layout-aware *items* (title / heading / body / caption /
   equation / figure / table / header / lineno) with bounding boxes.
2. Reconstruct clean source text for translatable items (with basic
   de-hyphenation and inline-math preservation).
3. Render the translated result back out:
     - overlay_pdf(): paint translated text over the ORIGINAL pdf, so figures,
       equations and tables keep their exact original rendering & position
       (this is the "layout roughly identical to the source" deliverable).
     - build_docx() / build_md(): a clean, editable reading document where
       figures/equations/tables are embedded as exact crops of the source.

The module is intentionally dependency-light: pymupdf, python-docx, reportlab
(optional) and fonttools.
"""
from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field, asdict
from typing import Any

import pymupdf  # PyMuPDF >= 1.24 (package name `pymupdf`)


# --------------------------------------------------------------------------- #
# Font helpers
# --------------------------------------------------------------------------- #
# Fonts that belong to the *source prose* (translatable). Everything else
# (Computer Modern math, MSBM/MSAM symbols, DejaVu figure labels, NimbusSanL
# margin line numbers) is kept verbatim.
PROSE_FONT_PREFIXES = ("NimbusRomNo9L", "NimbusRoman", "Times", "NimbusRom")
MATH_FONT_MARKERS = ("CM", "MSBM", "MSAM", "MSYM", "EU", "RSFS", "STIX", "MTMI",
                     "MTSY", "MTSY", "MATH", "MATHEMATICALPI", "LATINMODERNMATH",
                     "TEX", "CMU", "SYMBOL", "EUCLID", "MSBM")
FIGURE_FONT_MARKERS = ("DejaVu",)
LINENO_FONT_MARKERS = ("NimbusSanL", "NimbusSans")

# Unicode symbols that strongly indicate mathematical content regardless of font
_MATH_SYM = set(
    "αβγδεζηθικλμνξοπρστυφχψωΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"
    "∈∉⊆⊂⊊⊇⊃∪∩∀∃≤≥≠≈∼≃∝∞∂∇∅±×÷⋅∘⊥∥∑∏∫√→←↔⇒⇔∧∨¬"
    "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺₁₂₃₄₅₆₇₈₉₊₋"
)

def _count_math_syms(s: str) -> int:
    return sum(1 for c in s if c in _MATH_SYM)


def _is_prose_font(font: str) -> bool:
    return any(font.startswith(p) for p in PROSE_FONT_PREFIXES)


def _is_math_font(font: str) -> bool:
    if _is_prose_font(font):
        return False
    return any(m in font for m in MATH_FONT_MARKERS)


def _is_figure_font(font: str) -> bool:
    return any(m in font for m in FIGURE_FONT_MARKERS)


# --------------------------------------------------------------------------- #
# CJK font provisioning (extract a single face out of a .ttc collection)
# --------------------------------------------------------------------------- #
_CJK_CANDIDATES = [
    # (regular, bold)  ttc paths common on Linux; first SC-capable wins
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
     "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", "SC"),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
     "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "SC"),
    ("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
     "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", None),
]


def ensure_cjk_fonts(cache_dir: str) -> dict[str, str]:
    """Return {'regular': path, 'bold': path} to standalone single-face fonts.

    Extracts the Simplified-Chinese face out of a system .ttc using fontTools so
    PyMuPDF/reportlab can embed it cleanly. Results are cached in cache_dir.
    """
    os.makedirs(cache_dir, exist_ok=True)
    reg_out = os.path.join(cache_dir, "cjk-regular.otf")
    bold_out = os.path.join(cache_dir, "cjk-bold.otf")
    if os.path.exists(reg_out):
        return {"regular": reg_out,
                "bold": bold_out if os.path.exists(bold_out) else reg_out}

    from fontTools.ttLib import TTCollection, TTFont  # type: ignore

    def extract(ttc_path: str, want: str | None, out: str) -> bool:
        if not os.path.exists(ttc_path):
            return False
        try:
            coll = TTCollection(ttc_path)
        except Exception:
            return False
        faces = coll.fonts
        chosen = faces[0]
        if want:
            for f in faces:
                try:
                    fam = f["name"].getDebugName(1) or ""
                except Exception:
                    fam = ""
                if want in fam:
                    chosen = f
                    break
        chosen.save(out)
        return True

    for reg, bold, want in _CJK_CANDIDATES:
        if extract(reg, want, reg_out):
            if bold != reg:
                if not extract(bold, want, bold_out):
                    bold_out = reg_out
            else:
                bold_out = reg_out
            return {"regular": reg_out, "bold": bold_out}

    raise RuntimeError(
        "No CJK font found. Install fonts-noto-cjk (or set CJK_FONT_REG/BOLD)."
    )


def build_subset_fonts(fonts: dict[str, str], texts: list[str], outdir: str) -> dict[str, str]:
    """Subset the (large) CJK fonts down to only the glyphs actually used, so the
    output PDF stays small. Falls back to the full fonts on any error."""
    try:
        from fontTools import subset
        from fontTools.ttLib import TTFont
        os.makedirs(outdir, exist_ok=True)
        chars = set("".join(texts))
        chars |= {chr(c) for c in range(32, 127)}
        chars |= set("“”‘’—…、。，：；！？（）【】《》〈〉·×÷≤≥∈∪⊆⊊∅ΔλμωΩηβε∼∘")
        text = "".join(sorted(chars))
        out = {}
        for key in ("regular", "bold"):
            f = TTFont(fonts[key])
            opt = subset.Options()
            opt.layout_features = ["*"]
            opt.name_IDs = ["*"]
            opt.notdef_outline = True
            s = subset.Subsetter(options=opt)
            s.populate(text=text)
            s.subset(f)
            dst = os.path.join(outdir, f"cjk-{key}.subset.otf")
            f.save(dst)
            out[key] = dst
        return out
    except Exception:
        return fonts


# --------------------------------------------------------------------------- #
# Text reconstruction
# --------------------------------------------------------------------------- #
def _clean(s: str) -> str:
    s = s.replace("\u00ad", "")          # soft hyphen
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def block_source_text(block: dict) -> str:
    """Reconstruct a readable paragraph from a pymupdf text block."""
    lines: list[str] = []
    for line in block.get("lines", []):
        parts: list[str] = []
        prev_x1 = None
        for sp in line.get("spans", []):
            t = sp.get("text", "")
            if prev_x1 is not None and t and not t.startswith(" "):
                gap = sp["bbox"][0] - prev_x1
                # a visible inter-span gap larger than a thin space => word break
                if gap > max(1.2, sp.get("size", 10) * 0.16):
                    parts.append(" ")
            parts.append(t)
            prev_x1 = sp["bbox"][2]
        lines.append("".join(parts))

    # join lines, resolving end-of-line hyphenation
    out = ""
    for i, ln in enumerate(lines):
        ln = ln.rstrip()
        if i == 0:
            out = ln
            continue
        if out.endswith("-") and len(out) > 1 and out[-2].isalpha() and ln[:1].islower():
            out = out[:-1] + ln.lstrip()
        elif out.endswith("\u2013") or out.endswith("\u2014"):
            out = out + ln.lstrip()
        else:
            out = out + " " + ln.lstrip()
    return _clean(out)


# --------------------------------------------------------------------------- #
# Classification
# --------------------------------------------------------------------------- #
TITLE_MIN_SIZE = 14.0
HEAD_RE = re.compile(r"^(\d+(?:\.\d+)*)\s+[A-Z][A-Z0-9 ,.&/\u2013-]*$")
CAPTION_RE = re.compile(r"^(Figure|Table|Algorithm)\s+\d+[:.]", re.I)
EQNUM_RE = re.compile(r"^[+,;&\s]*\(\d+[a-z]?\)\s*$")
PAGENUM_RE = re.compile(r"^\d{1,3}$")


def _block_features(block: dict) -> dict:
    chars_total = 0
    chars_math = 0
    chars_fig = 0
    chars_sym = 0
    sizes: list[float] = []
    fonts: set[str] = set()
    for line in block.get("lines", []):
        for sp in line.get("spans", []):
            t = sp.get("text", "")
            n = len(t)
            if not n:
                continue
            chars_total += n
            chars_sym += _count_math_syms(t)
            sizes.append(sp.get("size", 10.0))
            f = sp.get("font", "")
            fonts.add(f)
            if _is_math_font(f):
                chars_math += n
            if _is_figure_font(f):
                chars_fig += n
    sizes.sort()
    med = sizes[len(sizes) // 2] if sizes else 10.0
    mx = sizes[-1] if sizes else 10.0
    return {
        "n": chars_total,
        "math_ratio": (chars_math / chars_total) if chars_total else 0.0,
        "fig_ratio": (chars_fig / chars_total) if chars_total else 0.0,
        "sym_ratio": (chars_sym / chars_total) if chars_total else 0.0,
        "median": med,
        "max": mx,
        "fonts": sorted(fonts),
        "text": block_source_text(block),
    }


def _union(rects: list) -> tuple:
    x0 = min(r[0] for r in rects); y0 = min(r[1] for r in rects)
    x1 = max(r[2] for r in rects); y1 = max(r[3] for r in rects)
    return (x0, y0, x1, y1)


def _overlap_v(a: tuple, b: tuple, tol: float = 3.0) -> bool:
    return not (a[3] < b[1] - tol or b[3] < a[1] - tol)


def classify_page(page: "pymupdf.Page", pno: int, header_max_y: float = 45.0) -> list[dict]:
    """Return ordered content *items* for one page."""
    d = page.get_text("dict")
    raw = []
    images = []
    for b in d.get("blocks", []):
        bb = tuple(b["bbox"])
        if b.get("type") == 1:              # raster image
            images.append(bb)
            continue
        feat = _block_features(b)
        if not feat["text"]:
            continue
        raw.append({"bbox": bb, "feat": feat})

    items: list[dict] = []
    consumed: set[int] = set()

    # ---- margin line numbers & running header -----------------------------
    for i, r in enumerate(raw):
        bb = r["bbox"]; feat = r["feat"]
        if bb[2] < 100 and feat["max"] <= 9.5 and all(
                any(m in f for m in LINENO_FONT_MARKERS) for f in feat["fonts"]):
            items.append({"kind": "lineno", "bbox": bb, "text": feat["text"],
                          "translatable": False, "size": feat["median"]})
            consumed.add(i)
        elif bb[3] < header_max_y:
            items.append({"kind": "header", "bbox": bb, "text": feat["text"],
                          "translatable": False, "size": feat["median"]})
            consumed.add(i)

    # ---- footer page numbers ----------------------------------------------
    for i, r in enumerate(raw):
        if i in consumed:
            continue
        bb = r["bbox"]; feat = r["feat"]
        if PAGENUM_RE.match(feat["text"].strip()) and bb[1] > 740 and (bb[2] - bb[0]) < 22:
            items.append({"kind": "footer", "bbox": bb, "text": feat["text"],
                          "translatable": False, "size": feat["median"]})
            consumed.add(i)

    # ---- figure cluster (raster images + the DejaVu labels of the figure) --
    fig_blocks = [i for i, r in enumerate(raw)
                  if i not in consumed and r["feat"]["fig_ratio"] > 0.5]
    if images or fig_blocks:
        rects = list(images)
        for i in fig_blocks:
            rects.append(raw[i]["bbox"]); consumed.add(i)
        if rects:
            items.append({"kind": "figure", "bbox": _union(rects),
                          "text": "", "translatable": False})

    # ---- table regions FIRST: tall clusters of small-font (7pt) rows --------
    # (skip on pages that hold raster figures, where small text is figure labels)
    small = [i for i, r in enumerate(raw)
             if i not in consumed and r["feat"]["median"] < 8.6] if not images else []
    tclusters: list[list[int]] = []
    for i in sorted(small, key=lambda k: raw[k]["bbox"][1]):
        placed = False
        for cl in tclusters:
            by1 = max(raw[j]["bbox"][3] for j in cl)
            if raw[i]["bbox"][1] <= by1 + 14:      # vertically adjacent rows
                cl.append(i); placed = True; break
        if not placed:
            tclusters.append([i])
    for cl in tclusters:
        bb = _union([raw[i]["bbox"] for i in cl])
        if (bb[3] - bb[1]) <= 45:                  # single-line math, not a table
            continue
        for i in cl:
            consumed.add(i)
        items.append({"kind": "table", "bbox": bb, "text": "", "translatable": False})

    # ---- equation clusters (math text; font OR unicode-symbol evidence) ----
    def _is_math_block(feat):
        if feat["math_ratio"] > 0.45:
            return True
        # font-agnostic fallback: symbol-dense, non-tiny line
        if feat["median"] >= 8.5 and feat["sym_ratio"] > 0.35 and feat["n"] < 900:
            return True
        return False

    math_blocks = [i for i, r in enumerate(raw)
                   if i not in consumed and _is_math_block(r["feat"])]
    eq_clusters: list[list[int]] = []
    for i in sorted(math_blocks, key=lambda k: raw[k]["bbox"][1]):
        placed = False
        for cl in eq_clusters:
            if any(_overlap_v(raw[j]["bbox"], raw[i]["bbox"]) for j in cl):
                cl.append(i); placed = True; break
        if not placed:
            eq_clusters.append([i])
    # absorb stray equation numbers like ", (3)" or "+ (8)" into their equation
    for i, r in enumerate(raw):
        if i in consumed:
            continue
        if EQNUM_RE.match(r["feat"]["text"].strip()):
            for cl in eq_clusters:
                if any(_overlap_v(raw[j]["bbox"], r["bbox"], tol=6.0) for j in cl):
                    cl.append(i); consumed.add(i); break
            else:
                eq_clusters.append([i]); consumed.add(i)
    eq_boxes: list[tuple] = []
    for cl in eq_clusters:
        for i in cl:
            consumed.add(i)
        bb = _union([raw[i]["bbox"] for i in cl])
        eq_boxes.append(bb)
        items.append({"kind": "equation", "bbox": bb,
                      "text": "", "translatable": False})

    # ---- translatable text -------------------------------------------------
    for i, r in enumerate(raw):
        if i in consumed:
            continue
        feat = r["feat"]; bb = r["bbox"]; txt = feat["text"]
        if _is_math_block(feat):
            continue
        if any(_area_ratio(bb, e) > 0.4 for e in eq_boxes):
            continue                        # piece of a kept equation
        if _looks_heading(txt):
            kind = "heading"
        elif CAPTION_RE.match(txt):
            kind = "caption"
        elif feat["max"] >= TITLE_MIN_SIZE and bb[1] < 150:
            kind = "title"
        else:
            kind = "body"
        items.append({"kind": kind, "bbox": bb, "text": txt,
                      "translatable": True, "size": feat["max"] if kind == "title" else feat["median"],
                      "fonts": feat["fonts"]})

    # ---- merge overlapping body fragments (inline math splits a paragraph
    #      into several blocks whose bboxes overlap) -------------------------
    items = _merge_overlapping_body(items)
    items = _merge_adjacent_body(items)

    # ---- reading order -----------------------------------------------------
    items.sort(key=lambda it: (round(it["bbox"][1] / 4.0), it["bbox"][0]))
    for k, it in enumerate(items):
        it["id"] = f"p{pno+1}_{k:02d}"
    return items


def _x_overlap_ratio(a, b):
    inter = min(a[2], b[2]) - max(a[0], b[0])
    if inter <= 0:
        return 0.0
    return inter / max(1e-6, min(a[2] - a[0], b[2] - b[0]))


def _area_ratio(inner, outer):
    ix = min(inner[2], outer[2]) - max(inner[0], outer[0])
    iy = min(inner[3], outer[3]) - max(inner[1], outer[1])
    if ix <= 0 or iy <= 0:
        return 0.0
    a_in = max(1e-6, (inner[2] - inner[0]) * (inner[3] - inner[1]))
    return (ix * iy) / a_in


def _looks_heading(txt: str) -> bool:
    """Section headings in this layout look like '3.4 TITLE IN CAPS' (the space
    after the number is sometimes swallowed by the extractor)."""
    m = re.match(r"^(\d+(?:\.\d+)*)\s*(\S.*)$", txt)
    if not m or len(txt) > 130:
        return False
    rest = m.group(2)
    letters = [c for c in rest if c.isalpha()]
    if len(letters) < 3:
        return False
    upper = sum(1 for c in letters if c.isupper()) / len(letters)
    return upper > 0.7


def _merge_overlapping_body(items: list[dict]) -> list[dict]:
    """Union translatable 'body' items whose boxes overlap (paragraph split by
    inline math). Merge transitively, preserving reading order of fragments."""
    body_idx = [k for k, it in enumerate(items)
                if it.get("translatable") and it["kind"] == "body"]
    parent = {k: k for k in body_idx}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for a_pos in range(len(body_idx)):
        for b_pos in range(a_pos + 1, len(body_idx)):
            a = items[body_idx[a_pos]]["bbox"]; b = items[body_idx[b_pos]]["bbox"]
            vo = min(a[3], b[3]) - max(a[1], b[1])
            if vo > 3.0 and _x_overlap_ratio(a, b) > 0.5:
                union(body_idx[a_pos], body_idx[b_pos])

    groups: dict[int, list[int]] = {}
    for k in body_idx:
        groups.setdefault(find(k), []).append(k)

    out = []
    merged_roots = set()
    for k, it in enumerate(items):
        if k not in parent:
            out.append(it)
            continue
        root = find(k)
        if root != k:
            continue                      # emitted when we reach the root
        fused = sorted(groups[root], key=lambda z: (items[z]["bbox"][1], items[z]["bbox"][0]))
        if len(fused) == 1:
            out.append(items[k]); continue
        bbox = _union([items[z]["bbox"] for z in fused])
        text = _clean(" ".join(items[z]["text"].strip() for z in fused))
        big = max(fused, key=lambda z: (items[z]["bbox"][2] - items[z]["bbox"][0]) *
                  (items[z]["bbox"][3] - items[z]["bbox"][1]))
        out.append({"kind": "body", "bbox": bbox, "text": text,
                    "translatable": True, "size": items[big].get("size", 10.0),
                    "merged": True})
    return out


def _merge_adjacent_body(items: list[dict]) -> list[dict]:
    """Join consecutive body items that are obviously one paragraph continuing
    across a block boundary (tiny vertical gap, and no terminal punctuation)."""
    skip = [it for it in items if it["kind"] in ("lineno", "header", "footer")]
    seq = sorted([it for it in items if it["kind"] not in ("lineno", "header", "footer")],
                 key=lambda it: (it["bbox"][1], it["bbox"][0]))
    out: list[dict] = []
    for it in seq:
        if out and it["kind"] == "body" and out[-1]["kind"] == "body":
            prev = out[-1]
            gap = it["bbox"][1] - prev["bbox"][3]
            same_x = _x_overlap_ratio(prev["bbox"], it["bbox"]) > 0.5
            tail = prev["text"].rstrip()
            ended = tail[-1:] in '.?!:;"\u201d\u2019'
            starts_lower = it["text"][:1].islower()
            if gap <= 5.5 and same_x and ((not ended) or starts_lower):
                prev["bbox"] = _union([prev["bbox"], it["bbox"]])
                prev["text"] = _clean(prev["text"] + " " + it["text"])
                continue
        out.append(dict(it))
    return out + skip


# --------------------------------------------------------------------------- #
# Extraction entry point
# --------------------------------------------------------------------------- #
def extract(pdf_path: str, pages: list[int] | None = None) -> dict:
    doc = pymupdf.open(pdf_path)
    total = doc.page_count
    sel = pages if pages else list(range(1, total + 1))
    out = {"source": os.path.abspath(pdf_path), "page_count": total, "pages": []}
    for pno in sel:
        page = doc[pno - 1]
        items = classify_page(page, pno - 1)
        out["pages"].append({
            "page": pno,
            "width": page.rect.width,
            "height": page.rect.height,
            "items": items,
        })
    doc.close()
    return out


# --------------------------------------------------------------------------- #
# Rendering: overlay PDF
# --------------------------------------------------------------------------- #
_SUP_MAP = {"\u2070": "0", "\u00b9": "1", "\u00b2": "2", "\u00b3": "3", "\u2074": "4",
            "\u2075": "5", "\u2076": "6", "\u2077": "7", "\u2078": "8", "\u2079": "9",
            "\u207b": "-", "\u207a": "+"}
_SUP_RE = re.compile("[" + "".join(_SUP_MAP) + "]+")


def _pdf_safe_text(s: str) -> str:
    """Substitute the handful of glyphs the embedded CJK font lacks with
    equivalent ASCII forms so nothing renders as a blank box. The DOCX/Markdown
    outputs keep the original Unicode."""
    def repl(m):
        return "^" + "".join(_SUP_MAP[c] for c in m.group(0))
    s = _SUP_RE.sub(repl, s)
    return (s.replace("\u0109", "c^").replace("\u0108", "C^")   # ĉ Ĉ
             .replace("\u0177", "y^")                            # ŷ
             .replace("\u2218", "o").replace("\u223c", "~"))     # ∘ ∼


def _pick_size_for_fit(page, rect, text, fontname, fontfile, size, align, min_size=5.5):
    """Try sizes from `size` downward until the text fits in rect."""
    cur = size
    while cur >= min_size:
        rc = page.insert_textbox(rect, text, fontname=fontname, fontfile=fontfile,
                                 fontsize=cur, align=align, color=(0, 0, 0))
        if rc >= 0:
            return cur
        cur -= 0.4
    return max(cur, min_size)


def overlay_pdf(pdf_path: str, doc_model: dict, translations: dict,
                out_path: str, fonts: dict[str, str],
                annotate_notes: bool = True) -> dict:
    """Paint translated text over the original PDF.

    translations: { item_id: {"text": str, "note": Optional[str], "keep": bool} }
    Items absent from `translations` are left untouched.
    """
    doc = pymupdf.open(pdf_path)
    stats = {"translated": 0, "kept": 0, "notes": 0, "overflow": []}

    by_page = {p["page"]: p for p in doc_model["pages"]}
    for page_obj in doc:
        pno = page_obj.number + 1
        pm = by_page.get(pno)
        if not pm:
            continue

        # Pass 1: redact source text for every item we will replace
        to_place = []
        for it in pm["items"]:
            if not it.get("translatable"):
                continue
            tr = translations.get(it["id"])
            if not tr or tr.get("keep"):
                continue
            rect = pymupdf.Rect(it["bbox"])
            page_obj.add_redact_annot(rect)
            to_place.append((it, tr, rect))
        try:
            page_obj.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE)
        except TypeError:
            page_obj.apply_redactions()

        # Pass 2: insert translations
        for it, tr, rect in to_place:
            text = _pdf_safe_text(tr.get("text", "").strip())
            if not text:
                continue
            kind = it["kind"]
            size = float(it.get("size", 10.0))
            if kind == "title":
                size = min(max(size, 15.0), 19.0)
                align = pymupdf.TEXT_ALIGN_CENTER
                fontname, fontfile = "PTbold", fonts["bold"]
            elif kind == "heading":
                size = min(max(size, 10.5), 13.0)
                align = pymupdf.TEXT_ALIGN_LEFT
                fontname, fontfile = "PTbold", fonts["bold"]
            elif kind == "caption":
                size = max(size, 9.0)
                align = pymupdf.TEXT_ALIGN_LEFT
                fontname, fontfile = "PTreg", fonts["regular"]
            else:
                align = pymupdf.TEXT_ALIGN_LEFT
                fontname, fontfile = "PTreg", fonts["regular"]
            # grow the rect slightly so CJK line-height fits; keep top tight
            fit_rect = pymupdf.Rect(rect.x0 - 1, rect.y0 - 0.5,
                                    rect.x1 + 1, rect.y1 + 2)
            used = _pick_size_for_fit(page_obj, fit_rect, text, fontname,
                                      fontfile, size, align)
            if used <= 6.0 and kind == "body":
                stats["overflow"].append(it["id"])
            stats["translated"] += 1

            if annotate_notes and tr.get("note"):
                stats["notes"] += 1
                _add_margin_note(page_obj, rect, tr["note"])

    doc.save(out_path, garbage=4, deflate=True)
    doc.close()
    return stats


def _add_margin_note(page_obj, rect, note):
    """Add a small asterisk marker by the term + a margin text annotation
    (never disturbs the main text flow)."""
    try:
        page_obj.insert_text((rect.x1 + 1, rect.y0 + 7), "*", fontname="helv",
                             fontsize=6, color=(0.75, 0.1, 0.1))
        p = pymupdf.Point(min(rect.x1 + 6, page_obj.rect.width - 8), rect.y0 + 4)
        annot = page_obj.add_text_annot(p, note)
        annot.set_colors(stroke=(0.75, 0.1, 0.1))
        annot.set_info(title="译注")
        annot.update()
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# Crops for docx / markdown
# --------------------------------------------------------------------------- #
def crop_region(pdf_path: str, pno: int, bbox, out_png: str, dpi: int = 260,
                pad: float = 4.0):
    doc = pymupdf.open(pdf_path)
    page = doc[pno - 1]
    r = pymupdf.Rect(bbox)
    r = pymupdf.Rect(max(0, r.x0 - pad), max(0, r.y0 - pad),
                     min(page.rect.width, r.x1 + pad),
                     min(page.rect.height, r.y1 + pad))
    pix = page.get_pixmap(clip=r, dpi=dpi, alpha=False)
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    pix.save(out_png)
    doc.close()
    return out_png
