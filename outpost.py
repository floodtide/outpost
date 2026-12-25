#!/usr/bin/env python3
"""OUTPOST command-line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.common import VERSION
from src.drives import DriveError, require_drives
from src.inference import InferenceError, run_chat, run_server
from src.maintenance import (
    cmd_code,
    cmd_doctor,
    cmd_extract,
    cmd_index,
    cmd_maintenance,
    cmd_packages,
    cmd_plan,
    cmd_provision,
    cmd_status,
    cmd_sync,
    cmd_test,
    cmd_update,
    cmd_verify,
    cmd_wiki,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="outpost.py",
        description="Maintain and run the OUTPOST offline environment.",
    )
    parser.add_argument("--version", action="version", version=f"OUTPOST {VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="Inspect system capabilities, drives, and manifests")
    sub.add_parser("plan", help="Show downloads, sources, versions, and storage requirements")

    provision = sub.add_parser("provision", help="Download missing assets and build both environments")
    provision.add_argument("--dry-run", action="store_true")
    provision.add_argument("--yes", action="store_true", help="Confirm writes and downloads")
    provision.add_argument("--include-optional", action="store_true")

    sub.add_parser("status", help="Show inventory of both drives")

    verify = sub.add_parser("verify", help="Offline integrity verification")
    verify.add_argument("--quick", action="store_true", help="Check presence and size only")

    sync = sub.add_parser("sync", help="Copy verified assets from a healthy drive to the other")
    sync.add_argument("--dry-run", action="store_true")

    sub.add_parser("test", help="Run automated tests")

    update = sub.add_parser("update", help="Check or apply upstream updates")
    update.add_argument("--check", action="store_true")
    update.add_argument("--apply", action="store_true")

    sub.add_parser("maintenance", help="Run the monthly maintenance workflow")
    sub.add_parser("extract", help="Extract portable runtimes for this computer")
    packages = sub.add_parser("packages", help="Build offline Python and Node package caches")
    packages.add_argument("--dry-run", action="store_true")
    sub.add_parser("index", help="Write the local knowledge index")

    chat = sub.add_parser("chat", help="Interactive llama.cpp chat")
    chat.add_argument("model", choices=("muse", "qwen", "gemma"))
    chat.add_argument("--ctx", type=int)
    chat.add_argument("--ngl", type=int)
    chat.add_argument("--drive", help="Drive name or mount path")

    serve = sub.add_parser("serve", help="Start llama-server on localhost:8080")
    serve.add_argument("model", choices=("muse", "qwen", "gemma"))
    serve.add_argument("--ctx", type=int)
    serve.add_argument("--ngl", type=int)
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8080)
    serve.add_argument("--drive", help="Drive name or mount path")

    code = sub.add_parser("code", help="Launch OpenCode against the local model server")
    code.add_argument("--model", default="muse", choices=("muse", "qwen", "gemma"))

    wiki = sub.add_parser("wiki", help="Serve offline Wikipedia with Kiwix")
    wiki.add_argument("--drive", help="Drive name or mount path")
    return parser


def select_drive(name: str | None):
    drives = require_drives(1)
    if not name:
        return drives[0]
    for drive in drives:
        if drive.name == name or str(drive.mount) == name:
            return drive
    raise DriveError(f"Drive not found: {name}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            return cmd_doctor()
        if args.command == "plan":
            return cmd_plan()
        if args.command == "provision":
            return cmd_provision(dry_run=args.dry_run, yes=args.yes, include_optional=args.include_optional)
        if args.command == "status":
            return cmd_status()
        if args.command == "verify":
            return cmd_verify(compute_hash=not args.quick)
        if args.command == "sync":
            return cmd_sync(dry_run=args.dry_run)
        if args.command == "test":
            return cmd_test()
        if args.command == "update":
            if not args.check and not args.apply:
                parser.error("update requires --check or --apply")
            return cmd_update(check=args.check, apply=args.apply)
        if args.command == "maintenance":
            return cmd_maintenance()
        if args.command == "extract":
            return cmd_extract()
        if args.command == "packages":
            return cmd_packages(dry_run=args.dry_run)
        if args.command == "index":
            return cmd_index()
        if args.command == "chat":
            return run_chat(select_drive(args.drive), args.model, ctx=args.ctx, ngl=args.ngl)
        if args.command == "serve":
            return run_server(
                select_drive(args.drive),
                args.model,
                ctx=args.ctx,
                ngl=args.ngl,
                host=args.host,
                port=args.port,
            )
        if args.command == "code":
            return cmd_code(args.model)
        if args.command == "wiki":
            return cmd_wiki(select_drive(args.drive) if args.drive else None)
        parser.error(f"unknown command {args.command}")
        return 2
    except (DriveError, InferenceError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
