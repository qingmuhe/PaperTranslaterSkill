#!/usr/bin/env python3
"""Turn a block model into a translation *template* the translator fills in.

Usage:
    python pt_make_template.py --blocks work/blocks.json \
        --out work/translations.template.json --source-list work/source.txt

The output JSON has one entry per translatable item:
    {"source": "<original text>", "text": "", "note": null}
Fill "text" with the translation; optional "note" becomes a margin annotation.
"""
import argparse
import json
import os
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blocks", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--source-list", default=None)
    ap.add_argument("--target-lang", default="zh-CN")
    args = ap.parse_args()

    model = json.load(open(args.blocks, encoding="utf-8"))
    items = {}
    equations = {}
    lines = []
    for page in model["pages"]:
        if args.source_list:
            lines.append(f"\n################ PAGE {page['page']} ################")
        for it in page["items"]:
            if it.get("kind") == "equation":
                equations[it["id"]] = {"latex": "", "tag": ""}
            if not it.get("translatable"):
                continue
            items[it["id"]] = {"source": it["text"], "text": "", "note": None,
                               "kind": it["kind"]}
            if args.source_list:
                lines.append(f"\n[{it['id']}] ({it['kind']})\n"
                             + textwrap.fill(it["text"], 118))

    tpl = {"meta": {"target_lang": args.target_lang, "title": ""},
           "items": items, "equations": equations}
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(tpl, f, ensure_ascii=False, indent=1)
    if args.source_list:
        with open(args.source_list, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    print(f"Wrote template with {len(items)} items -> {args.out}")


if __name__ == "__main__":
    main()
