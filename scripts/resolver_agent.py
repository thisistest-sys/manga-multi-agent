#!/usr/bin/env python3
"""Resolver agent: resolve manga title → chapters.json"""
from __future__ import annotations
import json, urllib.parse, requests
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
import yaml  # noqa

with open(ROOT / "config.yaml", "r", encoding="utf-8") as _fh:
    _cfg = yaml.safe_load(_fh)
TITLE = _cfg.get("manga_title", "Worst Gaiden Guriko")

AG = "https://api.mangadex.org"

def normalize_query(title: str) -> str:
    import re
    # MangaDex search is sensitive to the pipe character and some punctuation
    title = re.sub(r"\s*\|.*$", "", title)
    return re.sub(r"[^\w\s-]", " ", title).strip()

def run(title: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    q = urllib.parse.quote_plus(normalize_query(title))
    r = requests.get(f"{AG}/manga", params={"title": q, "limit": 10}, timeout=30)
    r.raise_for_status()
    data = r.json()["data"]
    match = data[0] if data else None
    if not match:
        raise SystemExit("no manga match")
    mid = match["id"]
    mt = match["attributes"].get("title", {}).get("en") or list(match["attributes"].get("title", {}).values())[0]
    agg = requests.get(f"{AG}/manga/{mid}/aggregate", params={"translatedLanguage[]": "en"}, timeout=30).json()
    ordered = []
    for vk in sorted(agg.get("volumes", {}).keys(), key=lambda x: (x != "none", x)):
        chs = agg["volumes"][vk].get("chapters", {})
        for ck in sorted(chs.keys(), key=lambda x: (x != "none", x)):
            c = chs[ck]
            ordered.append({"volume": vk, "chapter": ck, "id": c["id"], "title": c.get("title") or f"Chapter {ck}", "url": f"https://mangadex.org/chapter/{c['id']}"})
    out = OUT / "chapters.json"
    json.dump({"manga_id": mid, "manga_title": mt, "chapters": ordered}, out.open("w"), indent=2)
    print(f"SUCCESS {out} {len(ordered)}")

if __name__ == "__main__":
    run(TITLE)
