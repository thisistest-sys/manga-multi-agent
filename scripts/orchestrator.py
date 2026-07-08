#!/usr/bin/env python3
"""MangaDex Multi-Agent Orchestrator

Runs the pipeline as distinct agents-within-process:
- Resolver
- 2 parallel Download workers
- Assembler

Also suitable for manual delegation via delegate_task if desired.
"""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"


def load_config() -> dict:
    cfg = yaml.safe_load(open(ROOT / "config.yaml", encoding="utf-8"))
    cfg.setdefault("workers", 2)
    cfg.setdefault("retries", 3)
    cfg.setdefault("backoff", 2)
    cfg.setdefault("output_dir", "output")
    cfg["output_dir"] = Path(cfg["output_dir"])
    return cfg


def write_worker_contracts(cfg: dict) -> None:
    chapters = json.loads((OUT / "chapters.json").read_text(encoding="utf-8"))["chapters"]
    total = len(chapters)
    n = int(cfg["workers"])
    base, rem = divmod(total, n)
    start = 0
    for wid in range(n):
        end = start + base + (1 if wid < rem else 0)
        contract = {
            "worker_id": wid + 1,
            "slice": [start, end],
            "retries": int(cfg.get("retries", 3)),
            "backoff": int(cfg.get("backoff", 2)),
        }
        p = ROOT / "scripts" / f".worker_{wid}_contract.json"
        p.write_text(json.dumps(contract, indent=2), encoding="utf-8")
        print(f"[orchestrator] worker {wid + 1} slice [{start}:{end}) -> {p}")
        start = end


def run_worker(worker_idx: int) -> str:
    contract_path = ROOT / "scripts" / f".worker_{worker_idx}_contract.json"
    script = ROOT / "scripts" / "worker_agent.py"
    cmd = [sys.executable, str(script)]
    env = {**__import__("os").environ, "WORKER_IDX": str(worker_idx)}
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), env=env)
    out = (res.stdout or "").strip()
    err = (res.stderr or "").strip()
    key = f"[worker {worker_idx + 1}]"
    summary = [ln for ln in out.splitlines() if key in ln]
    print(f"[orchestrator] worker {worker_idx + 1} rc={res.returncode}")
    if summary:
        print("\n".join(summary))
    if err:
        print(err, file=sys.stderr)
    return out


def main() -> int:
    cfg = load_config()
    OUT.mkdir(parents=True, exist_ok=True)

    # Agent 1 — Resolver
    print("[orchestrator] resolving chapters...")
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "resolver_agent.py")],
        check=True, cwd=str(ROOT)
    )
    chapters = json.loads((OUT / "chapters.json").read_text(encoding="utf-8"))["chapters"]
    print(f"[orchestrator] resolved {len(chapters)} chapters")

    # Agent 2..N — Workers (parallel)
    write_worker_contracts(cfg)
    n = int(cfg["workers"])
    label = "worker" if n == 2 else "workers"
    print(f"[orchestrator] dispatching {n} {label}...")
    with ThreadPoolExecutor(max_workers=n) as pool:
        futures = [pool.submit(run_worker, i) for i in range(n)]
        for f in as_completed(futures):
            f.result()

    # Agent N+1 — Assembler
    dest = ROOT / "scripts" / ".assembler_contract.json"
    dest.write_text(json.dumps({"series_slug": cfg.get("series_slug", "output")}, indent=2))
    print("[orchestrator] assembling PDF...")
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "assembler_agent.py")],
        check=True, cwd=str(ROOT)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
