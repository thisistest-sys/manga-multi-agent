# Agent Prompts

Each file below is a **self-contained prompt template** that the orchestrator
injects into a `delegate_task` call. The subagent receives only what it needs — no
side-effects on other agents.

---

## Resolver Prompt (`agent_prompt_resolver.txt`)

```
Task: MangaDex Chapter Resolver

Goal: Find the MangaDex series ID for the title below and produce a fully ordered chapters.json.

Title: "{manga_title}"

Steps:
1. Call https://api.mangadex.org/manga?title={manga_title_urlencoded}&limit=10
2. From the results, choose the best match by title + original-language/en availability.
3. Call https://api.mangadex.org/manga/{manga_id}/aggregate?translatedLanguage[]=en
4. Walk volumes in ascending float order, then chapters in ascending float order.
5. Write {output_dir}/chapters.json with JSON shape:
   {{"manga_id": "...", "manga_title": "...", "chapters": [{{"volume": "...", "chapter": "...", "id": "...", "title": "...", "url": "..."}}]}}

Constraints:
- Use HttpOnly / web tools only; no browser automation unless API is blocked.
- If the API rate-limits, wait 5 s and retry once.
- OUTPUT must be the literal path {output_dir}/chapters.json.
- Print the final count of chapters resolved to stdout.
```

---

## Download Worker Prompt (`agent_prompt_worker.txt`)

```
Task: MangaDex Download Worker (worker {worker_id} of {total_workers})

Goal: Download images for chapter indices [{start}:{end}) from {output_dir}/chapters.json.

Steps:
1. Read {output_dir}/chapters.json. Verify it exists and has at least {end} entries.
2. For each chapter index i in [{start}, {end}) (0-based, end-exclusive):
   a. Call https://api.mangadex.org/at-home/server/{chapter_id}
   b. Build URLs: {baseUrl}/data/{hash}/{filename} for `data` array
   c. Download each image to {output_dir}/images/<volume>-<chapter>-<slug>/page-XXXX.jpg
   d. Retry each failed download {retries} times with {retry_backoff}**{attempt}s backoff.
3. Write {output_dir}/worker_{worker_id}_manifest.json with per-chapter counts:
   {{"worker_id": {worker_id}, "chapters": [{{"chapter_id": "...", "pages_total": N, "pages_saved": N, "pages_failed": N}}]}}
4. Print per-chapter summary to stdout.

Constraints:
- Write ONLY to {output_dir}/images/<volume>-<chapter>-<slug>/ — never other paths.
- Do not download chapters outside your assigned range.
- Always write the manifest even if some chapters failed.
```

---

## Assembler Prompt (`agent_prompt_assembler.txt`)

```
Task: PDF Assembler

Goal: Merge all downloaded pages into a single PDF.

Input: {output_dir}/
- Manifest(s): worker_{id}_manifest.json (if present)
- Images: output/images/*/page-*.jpg
- chapters.json

Steps:
1. Confirm img2pdf is installed. If missing, run: pip install img2pdf
2. Glob output/images/*/page-*.jpg sorted.
3. Verify there is at least 1 image.
4. Convert to PDF with img2pdf.convert(list_of_bytes).
5. Write {output_dir}/{series_slug}.pdf.
6. Print PDF path + size + page count.

Constraints:
- Sort images by path so chapters stay in order.
- If fewer than 1 image, print "BLOCKER: no images found" and stop with non-zero.
```

---

## Orchestrator Prompt (`agent_prompt_orchestrator.txt`)

```
This is the top-level orchestrator. Run sequentially:

1. Write the Resolver prompt to /tmp/resolver.txt with the user's manga_title substituted.
2. Call delegate_task with goal='Run the Resolver prompt at /tmp/resolver.txt using terminal tools.'
3. Wait for resolver output; verify /home/dtyubuntu/manga-multi-agent/output/chapters.json exists and has chapters.
4. Load chapters.json; compute per-worker slices.
5. Write N worker prompts under /tmp/worker_{n}.txt, each with substituted slice.
6. Fire all N workers as parallel delegate_task calls (one per worker).
7. Wait for all workers; combine manifests into output/master_manifest.json.
8. Write Assembler prompt to /tmp/assembler.txt substituting series_slug.
9. Call delegate_task with goal='Run the Assembler prompt at /tmp/assembler.txt using terminal tools.'
10. Print final PDF path and summary.
```
