#!/usr/bin/env python3
"""Runner: manga-multi-agent end-to-end with local result delivery."""
from __future__ import annotations
import json, os, subprocess, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
CONF_PATH = ROOT / "config.yaml"
RESOLVER = ROOT / "scripts" / "resolver_agent.py"
WORKER = ROOT / "scripts" / "worker_agent.py"
ASSEMBLER = ROOT / "scripts" / "assembler_agent.py"


def load_config():
    import yaml
    cfg = yaml.safe_load(open(CONF_PATH, encoding="utf-8"))
    cfg.setdefault("workers", 2)
    cfg.setdefault("retries", 3)
    cfg.setdefault("backoff", 2)
    cfg.setdefault("output_dir", "output")
    cfg["output_dir"] = Path(cfg["output_dir"])
    return cfg


def run_resolver():
    print("[runner] resolver...")
    subprocess.run([sys.executable, str(RESOLVER)], check=True, cwd=str(ROOT))


def write_contracts(cfg):
    chapters = json.loads((OUT / "chapters.json").read_text(encoding="utf-8"))["chapters"]
    total = len(chapters)
    n = int(cfg["workers"])
    base, rem = divmod(total, n)
    start = 0
    for wid in range(n):
        end = start + base + (1 if wid < rem else 0)
        (ROOT / "scripts" / f".worker_{wid}_contract.json").write_text(
            json.dumps({"worker_id": wid + 1, "slice": [start, end], "retries": int(cfg.get("retries", 3)), "backoff": int(cfg.get("backoff", 2))}, indent=2)
        )
        print(f"[runner] worker {wid+1} contract [{start}:{end})")
        start = end


def run_worker(idx):
    env = {**os.environ, "WORKER_IDX": str(idx)}
    res = subprocess.run([sys.executable, str(WORKER)], capture_output=True, text=True, cwd=str(ROOT), env=env)
    print(f"[runner] worker {idx+1} rc={res.returncode}")
    print((res.stdout or "").strip()[-1200:])
    if res.stderr:
        print((res.stderr or "").strip()[-500:])


def run_assembler():
    print("[runner] assembler...")
    subprocess.run([sys.executable, str(ASSEMBLER)], check=True, cwd=str(ROOT))


def find_pdf():
    from glob import glob
    pdfs = sorted(OUT.glob("*.pdf"))
    return pdfs[-1] if pdfs else None


def count_pages_and_size(pdf_path: Path):
    size = pdf_path.stat().st_size
    try:
        images = list((OUT / "images").glob("*/*.jpg"))
        pages = len(images)
    except Exception:
        pages = "unknown"
    return size, pages


def main():
    cfg = load_config()
    OUT.mkdir(parents=True, exist_ok=True)

    run_resolver()
    chapters = json.loads((OUT / "chapters.json").read_text(encoding="utf-8"))["chapters"]
    print(f"[runner] resolved {len(chapters)} chapters")

    write_contracts(cfg)
    n = int(cfg["workers"])
    print(f"[runner] launching {n} workers...")
    with ThreadPoolExecutor(max_workers=n) as pool:
        [f.result() for f in as_completed([pool.submit(run_worker, i) for i in range(n)])]

    run_assembler()

    pdf = find_pdf()
    if not pdf:
        status = "BLOCKER: no PDF was created."
        print(status)
        return status, 1

    size, pages = count_pages_and_size(pdf)
    m = f"{size/1024/1024:.2f} MB"
    status = f"{pdf}  {pages} pages  {m}"
    print("[runner]", status)
    return status, 0


if __name__ == "__main__":
    status, rc = main()
    sys.exit(rc)
