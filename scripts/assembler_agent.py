#!/usr/bin/env python3
"""Assembler agent: merge images -> PDF + QA"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"

def run() -> None:
    import img2pdf  # lazy import for clearer error
    image_bytes = []
    for p in sorted((OUT / "images").glob("*/*.jpg")):
        image_bytes.append(p.read_bytes())
    sl = json.loads((OUT / "chapters.json").read_text(encoding="utf-8")).get("manga_title", "manga")
    slug = "".join(c for c in sl.strip().replace(" ", "_").lower() if c.isalnum() or c in "-_")
    pdf_out = OUT / f"{slug}.pdf"
    if not image_bytes:
        print("BLOCKER: no images found")
        raise SystemExit(1)
    pdf_out.write_bytes(img2pdf.convert(image_bytes))
    mb = pdf_out.stat().st_size / 1024 / 1024
    print(f"PDF {pdf_out} size={mb:.2f}MB pages={len(image_bytes)}")

if __name__ == "__main__":
    run()
