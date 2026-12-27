#!/usr/bin/env python3
"""Extract a PDF into a layout-aware block model (JSON).

Usage:
    python pt_extract.py INPUT.pdf -o work/blocks.json [--pages 1-10]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pt_core


def parse_pages(spec: str) -> list[int]:
    out = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            out.extend(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--pages", default=None, help="e.g. 1-10 or 1,3,5")
    args = ap.parse_args()

    pages = parse_pages(args.pages) if args.pages else None
    model = pt_core.extract(args.pdf, pages)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(model, f, ensure_ascii=False, indent=1)

    # summary
    kinds = {}
    n_tr = 0
    for p in model["pages"]:
        for it in p["items"]:
            kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
            if it.get("translatable"):
                n_tr += 1
    print(f"Extracted {len(model['pages'])} pages, {n_tr} translatable items -> {args.out}")
    print("Kinds:", dict(sorted(kinds.items())))


if __name__ == "__main__":
    main()
