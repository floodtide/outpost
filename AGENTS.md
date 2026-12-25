# AGENTS.md

This repository maintains OUTPOST, an offline environment stored as two redundant USB copies.

## Rules

- Inspect real mounts before writing. Never create a missing `/Volumes` directory.
- Never format, repartition, or erase a drive.
- Do not download large assets onto the local disk. Download to the primary USB drive.
- Do not commit models, ZIMs, runtimes, caches, logs, or credentials.
- Do not silently substitute models, filenames, or quantizations.
- Do not claim Windows or Linux tests passed unless they were actually run there.
- Keep the implementation simple: Python standard library and small shell scripts.
- Prefer one model loaded at a time. Bind inference to localhost.
- Treat AI output as untrusted for medical, electrical, water, and mechanical safety decisions.

## Layout

- `outpost.py` — CLI
- `src/` — drive, download, verify, sync, inference, maintenance
- `manifests/` — pinned sources, sizes, and hashes
- `scripts/` — bootstrap without assuming Python is already installed
- `docs/` — operator documentation
