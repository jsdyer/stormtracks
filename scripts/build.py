#!/usr/bin/env python3
"""Build a browser tool using Python's standard library; no network required."""
from html import escape
import json
import gzip
from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlsplit

from event_pages import write_events

ROOT = Path(__file__).resolve().parents[1]
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def metadata(root=ROOT):
    tool = json.loads((root / "tool.json").read_text(encoding="utf-8"))
    required = {"id", "title", "description", "category", "tags", "icon", "url", "source", "hosting", "access"}
    if not isinstance(tool, dict) or not required <= set(tool) <= required | {"data_info"}:
        raise ValueError("tool.json has missing or unknown fields")
    for key in required - {"tags"}:
        if not isinstance(tool[key], str) or not tool[key].strip():
            raise ValueError(f"tool.json: {key} must be a nonempty string")
    if not SLUG.fullmatch(tool["id"]) or tool["url"] != f'/{tool["id"]}/' or tool["hosting"] != "project":
        raise ValueError("Use a lowercase tool ID, matching /id/ URL and project hosting")
    if not isinstance(tool["tags"], list) or not all(isinstance(t, str) and t.strip() for t in tool["tags"]):
        raise ValueError("tags must be an array of nonempty strings")
    if tool["access"] != "browser":
        raise ValueError("This starter produces an immediately usable browser tool; use access: browser")
    source = urlsplit(tool["source"])
    if source.scheme != "https" or not source.hostname or source.username is not None or any(c.isspace() for c in tool["source"]) or "\\" in tool["source"]:
        raise ValueError("source must be an HTTPS URL without credentials or whitespace")
    return tool


def add_tool_navigation(site):
    """Include the shared finder on standalone pages that lack the hub header."""
    script = '<script defer src="/assets/tool-finder.js" referrerpolicy="no-referrer"></script>'
    shared = ("/assets/tool-metrics.js", "/assets/tool-layout.js", "/assets/page-views.js",
              "/assets/tool-finder.js", "data-no-coolcode-layout")
    for path in site.rglob("*.html"):
        html = path.read_text(encoding="utf-8")
        if any(marker in html for marker in shared):
            continue
        if re.search(r"""http-equiv\s*=\s*["']?refresh""", html, re.I):
            continue
        updated = re.sub(r"</head\s*>", script + "\n</head>", html, count=1, flags=re.I)
        if updated != html:
            path.write_text(updated, encoding="utf-8")


def build(root=ROOT):
    tool = metadata(root)
    output = root / "dist"
    if output.is_symlink():
        raise ValueError("dist must not be a symlink")
    web = root / "web"
    if web.is_symlink() or any(p.is_symlink() for p in web.rglob("*")):
        raise ValueError("web/ must not contain symlinks")
    with tempfile.TemporaryDirectory(prefix="coolcode-tool-") as temporary:
        stage = Path(temporary) / "site"
        shutil.copytree(web, stage)
        for archive in (stage / "data").glob("*.json.gz"):
            archive.with_suffix("").write_bytes(gzip.decompress(archive.read_bytes()))
            archive.unlink()
        data = json.loads((stage / "data/tracks.json").read_text())
        snapshot = data["retrieved"]
        seasons = [storm["year"] for storm in data["storms"]]
        harbours = json.loads((stage / "data/harbours.json").read_text())
        status = {"harboursRetrieved": harbours["retrieved"], "harbourWindows": len(harbours["storms"]),
                  "retrieved": snapshot, "tracks": len(seasons), "positions": data["positions"],
                  "firstSeason": min(seasons), "lastSeason": max(seasons), "sourceUpdated": data["source_updated"]}
        (stage / "data-status.json").write_text(json.dumps(status) + "\n", encoding="utf-8")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", snapshot):
            raise ValueError("Invalid snapshot retrieval date")
        date_label = f"Data retrieved · {snapshot}"
        (stage / "data-date.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="180" height="23" role="img">'
            f'<title>{date_label}</title><rect width="180" height="23" rx="4" fill="#e8eeeb"/>'
            f'<text x="7" y="16" fill="#254653" font-family="sans-serif" font-size="13">{date_label}</text></svg>'
        )
        index = stage / "index.html"
        page = index.read_text(encoding="utf-8")
        for token, key in {"TITLE": "title", "DESCRIPTION": "description", "TOOL_ID": "id", "SOURCE_URL": "source"}.items():
            placeholder = "{{" + token + "}}"
            if placeholder not in page:
                raise ValueError(f"Missing template placeholder: {placeholder}")
            page = page.replace(placeholder, escape(tool[key], quote=True))
        page = page.replace("{{BUILD_DATE}}", datetime.now(timezone.utc).date().isoformat())
        if re.search(r"\{\{[A-Z_]+\}\}", page):
            raise ValueError("Unresolved template placeholder in web/index.html")
        index.write_text(page, encoding="utf-8")
        write_events(stage, tool, data, harbours, page)
        (stage / ".nojekyll").touch()
        add_tool_navigation(stage)
        if output.exists():
            shutil.rmtree(output)
        shutil.copytree(stage, output)
    print(f'Built dist/ for {tool["id"]}')


if __name__ == "__main__":
    try:
        build()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Build failed: {exc}")
