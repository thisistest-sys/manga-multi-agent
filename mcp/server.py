#!/usr/bin/env python3
"""MCP server for manga-multi-agent.

Start locally:
    python3 mcp/server.py

Or via Hermes stdio MCP config:
    command: "python3"
    args: ["/home/dtyubuntu/manga-multi-agent/mcp/server.py"]
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from mcp.server import Server
from mcp.types import (
    Tool,
    TextContent,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
SCRIPTS = ROOT / "scripts"

app = Server("manga-multi-agent")


def _run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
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


def _set_title(title: str | None) -> None:
    if not title:
        return
    cfg_path = ROOT / "config.yaml"
    import yaml

    cfg: dict = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg["manga_title"] = title
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="archive",
            description="Run the full resolver → workers → assembler pipeline for a manga title.",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "MangaDex series title. Uses config default if omitted.",
                    }
                },
                "additionalProperties": False,
            },
        ),
        Tool(
            name="resolve",
            description="Resolve chapters only and write chapters.json.",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "Optional title override.",
                    }
                },
                "additionalProperties": False,
            },
        ),
        Tool(
            name="status",
            description="Return pipeline status including PDF path if present.",
            inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
        ),
        Tool(
            name="list_outputs",
            description="List output files and directories.",
            inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
        ),
        Tool(
            name="clean",
            description="Remove old archived/output PDFs except the latest one, and clear manifest/cache.",
            inputSchema={
                "type": "object",
                "properties": {
                    "all": {
                        "type": "boolean",
                        "description": "If true, remove all PDFs and images.",
                        "default": False,
                    }
                },
                "additionalProperties": False,
            },
        ),
        Tool(
            name="set_title",
            description="Set the manga title in config.yaml.",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {"type": "string"}
                },
                "required": ["title"],
                "additionalProperties": False,
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: Any) -> list[TextContent]:
    if not isinstance(arguments, dict):
        arguments = {}

    # Normalize unknown arg shapes safely.
    title = arguments.get("title")
    if title not in (None, ""):
        title = str(title)

    if name == "set_title":
        if title is None:
            return [TextContent(type="text", text="Missing title")]
        _set_title(title)
        return [TextContent(type="text", text=f"Set manga_title={title}")]

    if name == "archive":
        if title:
            _set_title(title)
        res = _run([sys.executable, str(SCRIPTS / "runner.py")])
        text = (res.stdout or "") + "\n" + (res.stderr or "")
        return [TextContent(type="text", text=text.strip() or f"rc={res.returncode}")]

    if name == "resolve":
        if title:
            _set_title(title)
        res = _run([sys.executable, str(SCRIPTS / "resolver_agent.py")])
        text = (res.stdout or "") + "\n" + (res.stderr or "")
        return [TextContent(type="text", text=text.strip() or f"rc={res.returncode}")]

    if name == "status":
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
        return [TextContent(type="text", text=json.dumps(data, indent=2))]

    if name == "list_outputs":
        entries = []
        if OUT.exists():
            for p in sorted(OUT.iterdir()):
                entries.append(str(p.relative_to(ROOT)))
        return [TextContent(type="text", text="\n".join(entries) or str(OUT))]

    if name == "clean":
        remove_all = bool(arguments.get("all", False))
        cfg = _load_config()
        output_dir = cfg.get("output_dir", OUT)
        removed: list[str] = []
        try:
            if remove_all:
                for p in output_dir.glob("*.pdf"):
                    removed.append(str(p.name))
                    p.unlink()
                images_dir = output_dir / "images"
                if images_dir.exists():
                    for p in images_dir.glob("*/*.jpg"):
                        removed.append(str(p.relative_to(output_dir)))
                        p.unlink()
                    # remove empty chapter dirs
                    for d in sorted(images_dir.iterdir(), reverse=True):
                        try:
                            d.rmdir()
                        except OSError:
                            pass
            else:
                # keep latest PDF only
                pdfs = sorted(output_dir.glob("*.pdf"))
                for old in pdfs[:-1]:
                    removed.append(old.name)
                    old.unlink()
                for name in ["manifest.json", "worker_0_manifest.json", "worker_1_manifest.json",
                             "worker_2_manifest.json", "worker_3_manifest.json"]:
                    p = output_dir / name
                    if p.exists():
                        removed.append(name)
                        p.unlink()
        except Exception as e:
            return [TextContent(type="text", text=f"clean_failed={e}\nremoved={json.dumps(removed)}")]
        return [TextContent(type="text", text=f"removed={json.dumps(removed)}")]

    return [TextContent(type="text", text=f"unknown_tool={name}")]


def main(argv: list[str] | None = None) -> int:
    # Ignore stdio transport args like "--stdio".
    argv = argv or sys.argv[1:]
    filtered = [a for a in argv if a != "--stdio"]

    try:
        from mcp.server.stdio import stdio_server

        async def _run_stdio() -> None:
            async with stdio_server() as (read_stream, write_stream):
                await app.run(read_stream, write_stream, app.create_initialization_options())

        import asyncio
        asyncio.run(_run_stdio())
        return 0
    except SystemExit:
        raise
    except Exception as e:
        print(f"MCP server failed to start: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())


async def serve_http() -> None:
    # Placeholder for public HTTP hosting in a separate main entrypoint.
    # Keep stdio first for validation.
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.responses import JSONResponse, Response
    from starlette.routing import Route

    async def health(request: Request) -> Response:  # pragma: no cover
        return JSONResponse({"ok": True, "service": "manga-multi-agent-mcp"})

    web_app = Starlette(routes=[Route("/health", health)])
    raise NotImplementedError("Use mcp.server.streamable_http in a dedicated app entrypoint when going public.")


__all__ = ["app", "serve_http"]
