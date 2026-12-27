#!/usr/bin/env python3
"""Terminology-consistency checker for the PaperTranslator skill.

Enforces that every glossary term is rendered the SAME way throughout the whole
document (across all translation files), so proper nouns / technical terms never
drift. Minor part-of-speech variants are allowed via each term's `accept` list.

Glossary schema (JSON):
{
  "terms": [
    {"en": ["benign leakage"], "zh": "良性泄漏", "accept": ["良性泄漏"],
     "strict": true, "blacklist": ["善良泄漏","良性泄露"]},
    {"en": ["CUB"], "zh": "CUB", "accept": ["CUB"], "keep": true}
  ]
}

Checks
------
1. doc-level coverage: a term present in the source must appear (as one of its
   accepted Chinese forms) somewhere in the whole translation.
2. keep-terms (proper nouns kept in Latin): if the term occurs in an item's
   source, the exact form must also occur in that item's translation.
3. variant tally: for `strict` terms, more than one accepted form used in the
   document is reported (minor variants must be intentional).
4. blacklist: any forbidden rendering anywhere is an error.

Usage:
  python pt_check_terms.py --blocks work/blocks.json \
      --translations work/translations.json [more.json ...] \
      --glossary work/glossary.json [--report work/term_report.txt]
"""
import argparse
import json
import os
import re
import sys


def _term_regex(variants):
    alts = []
    for v in variants:
        esc = re.escape(v).replace(r"\ ", r"[\s\-]+")
        alts.append(esc)
    return re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(alts) + r")(?![A-Za-z0-9])",
                      re.IGNORECASE)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blocks", required=True)
    ap.add_argument("--translations", nargs="+", required=True)
    ap.add_argument("--glossary", required=True)
    ap.add_argument("--report", default=None)
    args = ap.parse_args()

    model = load(args.blocks)
    src = {}
    for page in model["pages"]:
        for it in page["items"]:
            if it.get("translatable"):
                src[it["id"]] = it["text"]

    zh = {}
    for tf in args.translations:
        for k, v in load(tf).get("items", {}).items():
            if v.get("text"):
                zh[k] = v["text"]

    terms = load(args.glossary)["terms"]

    errors, warnings, infos = [], [], []
    all_zh = "\n".join(zh.values())

    for t in terms:
        en = t["en"]
        canon = t.get("zh", "")
        accept = t.get("accept", [canon])
        blk = t.get("blacklist", [])
        strict = t.get("strict", False)
        keep = t.get("keep", False)
        rx = _term_regex(en)

        src_ids = [i for i, s in src.items() if rx.search(s)]
        # 1. doc-level coverage
        present = [a for a in accept if a in all_zh]
        if src_ids and not present:
            errors.append(f"[未译/不一致] “{en[0]}” 应统一译为『{canon}』"
                          f"（接受: {accept}），但全文中均未出现。")

        def _norm(x):  # singular/plural are the "minor POS adjustment" allowance
            x = x.strip()
            return x[:-1] if (x.endswith("s") and len(x) > 1) else x
        used = sorted({_norm(a) for a in present})
        # 3. variant tally for strict terms
        if strict and len(used) > 1:
            warnings.append(f"[多写法] “{en[0]}” 同时使用了 {used}；"
                            f"请统一为『{canon}』（仅可因词性/单复数微调）。")
        # 2. keep-terms per item
        if keep:
            for i in src_ids:
                if i in zh and not any(a in zh[i] for a in accept):
                    warnings.append(f"[专有名词缺失] 块 {i} 原文含 “{en[0]}”，"
                                    f"译文应保留『{canon}』。")
        # 4. blacklist
        for bad in blk:
            if bad in all_zh:
                errors.append(f"[禁用译法] 出现 “{bad}”，应改为『{canon}』。")
        if src_ids:
            infos.append(f"“{en[0]}”: 原文 {len(src_ids)} 块命中；"
                         f"实际采用写法 {sorted(set(present)) or '（无）'}")

    lines = []
    lines.append(f"术语 {len(terms)} 条；译文 {len(zh)} 块；源块 {len(src)}。")
    lines.append(f"错误 {len(errors)}，警告 {len(warnings)}。\n")
    if errors:
        lines.append("== 错误（必须修复）==")
        lines += ["  - " + e for e in errors]
        lines.append("")
    if warnings:
        lines.append("== 警告（建议统一）==")
        lines += ["  - " + w for w in warnings]
        lines.append("")
    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as f:
            f.write("\n".join(lines + ["", "== 明细 =="] + ["  " + x for x in infos]))
    print("\n".join(lines))
    if args.report:
        print(f"(明细已写入 {args.report})")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
