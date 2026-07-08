#!/usr/bin/env python3
"""Public StreamableHTTP server for manga-multi-agent.

Local:
    python mcp/http_app.py

Render / generic host:
    python mcp/http_app.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from starlette.responses import JSONResponse

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
SCRIPTS = ROOT / "scripts"

mcp = FastMCP(
    "manga-multi-agent",
    streamable_http_path="/mcp",
    stateless_http=True,
    host=os.environ.get("HOST", "0.0.0.0"),
    port=int(os.environ.get("PORT", "8000")),
)


@mcp.custom_route("/health", methods=["GET"])
def _health(request) -> JSONResponse:  # type: ignore[name-defined]
    return JSONResponse({"status": "ok"})


def _run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), **kwargs)


def _load_config() -> dict:
    import yaml

    cfg_path = ROOT / "config.yaml"
    if not cfg_path.exists():
        return {}
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg.setdefault("workers", 2)
    cfg.setdefault("retries", 3)
    cfg.setdefault("backoff", 2)
    cfg.setdefault("output_dir", "output")
    cfg["output_dir"] = Path(cfg["output_dir"])
    return cfg


def _set_title(title: str) -> None:
    import yaml

    cfg_path = ROOT / "config.yaml"
    cfg: dict = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg["manga_title"] = title
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")


@mcp.tool()
def archive(title: str = "") -> str:
    """Run the full resolver -> workers -> assembler pipeline for a manga title."""
    if title:
        _set_title(title)
    res = _run([sys.executable, str(SCRIPTS / "runner.py")])
    text = (res.stdout or "") + "\n" + (res.stderr or "")
    return text.strip() or f"rc={res.returncode}"


@mcp.tool()
def resolve(title: str = "") -> str:
    """Resolve chapters only and write chapters.json."""
    if title:
        _set_title(title)
    res = _run([sys.executable, str(SCRIPTS / "resolver_agent.py")])
    text = (res.stdout or "") + "\n" + (res.stderr or "")
    return text.strip() or f"rc={res.returncode}"


@mcp.tool()
def status() -> str:
    """Return pipeline status including PDF path if present."""
    try:
        chapters = json.loads((OUT / "chapters.json").read_text(encoding="utf-8"))
        chapter_count = len(chapters.get("chapters", []))
    except Exception:
        chapter_count = -1

    pdfs = sorted(OUT.glob("*.pdf"))
    latest = str(pdfs[-1]) if pdfs else None
    size = pdfs[-1].stat().st_size if pdfs else None
    images = list((OUT / "images").glob("*/*.jpg")) if (OUT / "images").exists() else []
    data = {
        "title": _load_config().get("manga_title"),
        "output_dir": str(OUT),
        "chapters": chapter_count,
        "latest_pdf": latest,
        "pdf_bytes": size,
        "image_count": len(images),
    }
    return json.dumps(data, indent=2)


@mcp.tool()
def list_outputs() -> str:
    """List output files and directories."""
    entries = []
    if OUT.exists():
        for p in sorted(OUT.iterdir()):
            entries.append(str(p.relative_to(ROOT)))
    return "\n".join(entries) if entries else str(OUT)


@mcp.tool()
def clean(all: bool = False) -> str:
    """Remove old archived/output PDFs except the latest one, and clear manifest/cache."""
    remove_all = bool(all)
    cfg = _load_config()
    output_dir = cfg.get("output_dir", OUT)
    removed: list[str] = []
    try:
        if remove_all:
            for p in output_dir.glob("*.pdf"):
                removed.append(p.name)
                p.unlink()
            images_dir = output_dir / "images"
            if images_dir.exists():
                for p in images_dir.glob("*/*.jpg"):
                    removed.append(str(p.relative_to(output_dir)))
                    p.unlink()
                for d in sorted(images_dir.iterdir(), reverse=True):
                    try:
                        d.rmdir()
                    except OSError:
                        pass
        else:
            pdfs = sorted(output_dir.glob("*.pdf"))
            for old in pdfs[:-1]:
                removed.append(old.name)
                old.unlink()
            for name in [
                "manifest.json",
                "worker_0_manifest.json",
                "worker_1_manifest.json",
                "worker_2_manifest.json",
                "worker_3_manifest.json",
            ]:
                p = output_dir / name
                if p.exists():
                    removed.append(name)
                    p.unlink()
    except Exception as e:
        return f"clean_failed={e}\nremoved={json.dumps(removed)}"
    return json.dumps(removed)


@mcp.tool()
def set_title(title: str) -> str:
    """Set the manga title in config.yaml."""
    if not title:
        return "Missing title"
    _set_title(title)
    return f"Set manga_title={title}"


def main() -> None:
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
