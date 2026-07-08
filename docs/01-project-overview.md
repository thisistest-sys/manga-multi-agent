# MangaDex Multi-Agent Downloader

## Purpose
Download a full MangaDex series as a single PDF using **multiple independent subagents**
running in parallel, each responsible for its own chapter range.

## Why multi-agent?
- **Resilience**: each agent operates in its own context; one failure doesn't corrupt the entire run.
- **Throughput**: chapter downloads happen concurrently instead of sequentially.
- **Observability**: per-agent logs + manifest entries make failures debuggable.
- **Extensibility**: swap in a different model/API/strategy per agent without touching the orchestrator.

## Agent topology

```
Orchestrator (single process)
│
├── Agent 1 — Resolver
│       Input : manga title
│       Output: chapters.json  (ordered list of chapter IDs + URLs)
│
├── Agent 2..N — Download workers
│       Input : slice of chapters.json
│       Output: output/images/<chapter_slug>/page-XXXX.jpg + worker_manifest.json
│
└── Agent N+1 — Assembler
        Input : per-worker manifests + image dirs
        Output: output/<series>.pdf
```

## Configuration
Edit `scripts/config.yaml`:

```yaml
manga_title: "Worst Gaiden Guriko"
workers: 4                        # split chapters across N workers
mangadex_api: https://api.mangadex.org
output_dir: output
```

## Outputs
- `output/chapters.json` — full chapter catalog
- `output/images/<chapter_slug>/page-XXXX.jpg` — downloaded pages
- `output/manifest.json` — per-chapter status flags
- `output/<series_slug>.pdf` — final assembled PDF

## Quality gates
- Per-chapter: saved/total pages, retry count, failure pages
- Final PDF: page count, file size, first/last page spot-check
- Orchestrator: total success rate; aborts below threshold
