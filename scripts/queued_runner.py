#!/usr/bin/env python3
"""Queued manga downloader: watches output/requests.json and runs the pipeline."""
from __future__ import annotations
import json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
REQ = OUT / "requests.json"

def process(req: dict):
    raw = (req.get("title") or "").strip()
    if raw.lower().startswith("archive "):
        raw = raw[8:]
    title = raw.strip()
    if not title:
        return
    print(f"[queued_runner] processing: {title}")
    # Update config temporarily
    cfg_path = ROOT / "config.yaml"
    try:
        content = cfg_path.read_text(encoding="utf-8")
        new_content = ""
        for line in content.splitlines():
            if line.startswith("manga_title:"):
                new_content += f'manga_title: "{title}"\n'
            else:
                new_content += line + "\n"
        cfg_path.write_text(new_content, encoding="utf-8")
    except Exception as e:
        print("[queued_runner] config update failed:", e)
        return

    # Run the pipeline
    try:
        res = subprocess.run([sys.executable, str(ROOT / "scripts" / "runner.py")],
                             cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
        print(res.stdout[-1200:])
        if res.stderr:
            print(res.stderr[-500:])
        # Send result to Telegram
        status = res.stdout.strip().splitlines()[-1] if res.stdout.strip().splitlines() else "pipeline finished"
        subprocess.run(["hermes", "send", "--to", "telegram", f"Title: {title}\n{status}"], timeout=30)
    except subprocess.TimeoutExpired:
        print("[queued_runner] timeout")
        subprocess.run(["hermes", "send", "--to", "telegram", f"BLOCKER: timeout for {title}"], timeout=30)
    finally:
        # Restore original config if you want; here we keep the last title for convenience
        pass

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    processed = set()
    while True:
        try:
            if REQ.exists():
                raw = REQ.read_text(encoding="utf-8")
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    data = []
                if not isinstance(data, list):
                    data = []
                for i, req in enumerate(data):
                    req_id = i
                    if req_id not in processed and req.get("title"):
                        processed.add(req_id)
                        process(req)
                # clean up processed
                if processed:
                    REQ.write_text("[]", encoding="utf-8")
                    processed.clear()
        except Exception as e:
            print("[queued_runner] loop error:", e)
        time.sleep(5)

if __name__ == "__main__":
    main()
