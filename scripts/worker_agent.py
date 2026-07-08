#!/usr/bin/env python3
"""Downloader worker: download a slice of chapters"""
from __future__ import annotations
import json, time, requests
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
import os  # noqa
CONF = json.loads((ROOT / "scripts" / f".worker_{os.environ.get('WORKER_IDX', '0')}_contract.json").read_text())
AG = "https://api.mangadex.org"


def _safe_num_sort(x: str):
    try:
        return float(x)
    except ValueError:
        return float("inf") if x.lower() == "none" else float("nan")


def run() -> None:
    worker_id = CONF["worker_id"]
    start, end = CONF["slice"]
    chapters_full = json.loads((OUT / "chapters.json").read_text(encoding="utf-8"))["chapters"]
    chapters_full = sorted(chapters_full, key=lambda c: (_safe_num_sort(c.get("volume") or "none"), _safe_num_sort(c.get("chapter") or "none")))
    slice_ch = chapters_full[start:end]
    retries = int(CONF.get("retries", 3))
    backoff = float(CONF.get("backoff", 2))
    manifest = {"worker_id": worker_id, "chapters": []}
    for ch in slice_ch:
        saved = 0
        for attempt in range(1, retries + 1):
            try:
                info = requests.get(f"{AG}/at-home/server/{ch['id']}", timeout=30)
                info.raise_for_status()
                info = info.json()
                base = info.get("baseUrl")
                child = info.get("chapter") or {}
                files = child.get("data") or []
                h = child.get("hash") or ""
                if not base or not files or not h:
                    raise ValueError("missing baseUrl/data/hash")
                safe = f"{ch.get('volume','none')}-{ch.get('chapter','none')}-{''.join(c for c in (ch.get('title') or 'chapter') if c.isalnum() or c in '-_.').strip('_')}"
                dest = OUT / "images" / safe
                dest.mkdir(parents=True, exist_ok=True)
                for idx, name in enumerate(files, 1):
                    url = f"{base}/data/{h}/{name}"
                    out_f = dest / f"page-{idx:04d}.jpg"
                    if out_f.exists() and out_f.stat().st_size > 0:
                        saved += 1
                        continue
                    r = requests.get(url, timeout=60)
                    r.raise_for_status()
                    out_f.write_bytes(r.content)
                    saved += 1
                break
            except Exception as e:
                print(f"[worker {worker_id}] ch {ch.get('chapter')} v{ch.get('volume')} attempt {attempt}/{retries} failed: {e}")
                time.sleep(backoff ** attempt)
        manifest["chapters"].append({
            "id": ch["id"],
            "volume": ch.get("volume"),
            "chapter": ch.get("chapter"),
            "title": ch.get("title"),
            "pages_saved": saved,
        })
    (OUT / f"worker_{worker_id}_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[worker {worker_id}] manifest saved")


if __name__ == "__main__":
    run()
