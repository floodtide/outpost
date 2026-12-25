"""Build a simple local index of offline reference files."""

from __future__ import annotations

import html
from pathlib import Path

from .drives import Drive
from .manifests import load_manifest


SAFETY_NOTE = (
    "Authoritative references are preferred over AI-generated guidance. "
    "Do not treat model output as a substitute for manuals on medical, "
    "electrical, water, fuel, or structural work."
)


def build_index(drive: Drive) -> Path:
    knowledge = load_manifest("knowledge.json")
    root = drive.outpost_root / "knowledge"
    rows = []
    for asset in knowledge.get("assets", []):
        if asset.get("enabled") is False:
            continue
        path = drive.outpost_root / asset["dest"] / asset["filename"]
        rows.append(
            {
                "id": asset["id"],
                "filename": asset["filename"],
                "present": path.is_file(),
                "license": asset.get("license", ""),
                "version": asset.get("version", ""),
                "path": str(path),
            }
        )
    index_dir = root
    index_dir.mkdir(parents=True, exist_ok=True)
    html_path = index_dir / "INDEX.html"
    lines = [
        "<!DOCTYPE html>",
        "<html lang='en'><head><meta charset='utf-8'><title>OUTPOST knowledge index</title>",
        "<style>body{font-family:sans-serif;max-width:960px;margin:2rem auto;line-height:1.4}"
        "table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:.4rem;text-align:left}"
        ".missing{color:#a00}</style></head><body>",
        "<h1>OUTPOST knowledge index</h1>",
        f"<p>{html.escape(SAFETY_NOTE)}</p>",
        "<p>Open Wikipedia and other ZIM files with <code>python3 outpost.py wiki</code> "
        "or Kiwix. HTML documentation archives can be unpacked locally.</p>",
        "<table><tr><th>ID</th><th>File</th><th>Version</th><th>License</th><th>Status</th></tr>",
    ]
    for row in rows:
        status = "present" if row["present"] else "missing"
        cls = "" if row["present"] else " class='missing'"
        lines.append(
            "<tr{cls}><td>{id}</td><td>{file}</td><td>{ver}</td><td>{lic}</td><td>{status}</td></tr>".format(
                cls=cls,
                id=html.escape(row["id"]),
                file=html.escape(row["filename"]),
                ver=html.escape(str(row["version"])),
                lic=html.escape(str(row["license"])),
                status=status,
            )
        )
    lines.extend(["</table></body></html>", ""])
    html_path.write_text("\n".join(lines), encoding="utf-8")
    txt = index_dir / "INDEX.txt"
    txt_lines = ["OUTPOST knowledge index", SAFETY_NOTE, ""]
    for row in rows:
        txt_lines.append(
            f"{row['id']}: {row['filename']} version={row['version']} "
            f"license={row['license']} {'present' if row['present'] else 'MISSING'}"
        )
    txt.write_text("\n".join(txt_lines) + "\n", encoding="utf-8")
    return html_path
