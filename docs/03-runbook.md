# Runbook — Multi-Agent MangaDex Download

## Prerequisites
```bash
pip install requests img2pdf pyyaml
```

## Step 1 — Resolve chapters
Spawn the resolver agent. It writes `output/chapters.json`.

```
delegate_task(
  goal='Run scripts/resolver_agent.py and verify output/chapters.json exists and has chapters.',
  toolsets=['terminal','file','web']
)
```

## Step 2 — Launch 2 download workers in parallel

First compute the split. If the series has 100 chapters and `workers=2`,
slices are `[0:50)` and `[50:100)`.

Run BOTH of these in the same turn:

```
delegate_task(
  goal='Worker 1: run scripts/worker_agent.py with a JSON contract at scripts/.worker_0_contract.json covering chapters indices [0, 50).',
  toolsets=['terminal','file']
)
```

```
delegate_task(
  goal='Worker 2: run scripts/worker_agent.py with a JSON contract at scripts/.worker_1_contract.json covering chapters indices [50, 100).',
  toolsets=['terminal','file']
)
```

Each worker writes:
- `output/images/<volume>-<chapter>-<slug>/page-XXXX.jpg`
- `output/worker_0_manifest.json`
- `output/worker_1_manifest.json`

## Step 3 — Assemble PDF
Run the assembler:

```
delegate_task(
  goal='Run scripts/assembler_agent.py which reads images from output/images/* and writes the PDF.',
  toolsets=['terminal','file']
)
```

## Step 4 — QA
```bash
python3 -c "import json; d=json.load(open('output/manifest.json')); print('total saved:', sum(w['pages_saved'] for w in d['workers'].values()))"
ls -lh output/*.pdf
```
