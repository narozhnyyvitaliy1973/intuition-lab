"""`il` command line entry point."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from .config import find_project_root
from .device_cli import add_device_parser
from .scan import scan_repository
from .version import __version__


def cmd_scan_secrets(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve() if args.root else find_project_root()
    denylist = Path(args.denylist) if args.denylist else None
    findings = scan_repository(root, denylist)
    for finding in findings:
        print(finding)  # file:line: rule only - never the matched text
    if findings:
        print(f"scan-secrets: {len(findings)} finding(s)")
        return 1
    print("scan-secrets: clean")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .api.app import create_app
    from .config import load_settings

    settings = load_settings(env_file=Path(args.env_file) if args.env_file else None)
    # The data folder is explicit: an IL_DATA_DIR left over in the environment must never
    # redirect real measurements to a temporary folder.
    data_dir = Path(args.data_dir) if args.data_dir else settings.project_root / "data"
    settings = replace(settings, data_dir=data_dir)
    static = settings.project_root / "frontend" / "dist" / "lab"
    if args.time_scale != 1.0 and args.source != "simulated":
        print("--time-scale is only allowed with --source simulated")
        return 2
    app = create_app(settings, args.source, static_dir=static, time_scale=args.time_scale)
    print(f"Intuition Lab: http://127.0.0.1:{args.port}  (source: {args.source}, data: {data_dir})")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


LAB_ONLY_SENTINEL = "IL_LAB_ONLY"
SHOWCASE_FORBIDDEN = (LAB_ONLY_SENTINEL, "/api/")


def cmd_showcase_guard(args: argparse.Namespace) -> int:
    """Fail if the static showcase build contains lab-only code or API calls (requirement 1.3)."""
    dist = Path(args.dist)
    if not dist.is_dir():
        print(f"showcase-guard: build directory not found: {dist}")
        return 2
    problems = 0
    for path in sorted(dist.rglob("*")):
        if not path.is_file() or path.suffix not in {".js", ".html", ".css", ".json", ".map"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for token in SHOWCASE_FORBIDDEN:
            if token in text:
                print(f"{path.relative_to(dist).as_posix()}: forbidden token {token!r}")
                problems += 1
    if problems:
        print(f"showcase-guard: {problems} problem(s)")
        return 1
    print("showcase-guard: clean")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="il", description="Intuition Lab command line")
    parser.add_argument("--version", action="version", version=f"intuition-lab {__version__}")
    subparsers = parser.add_subparsers(dest="command")

    scan = subparsers.add_parser("scan-secrets", help="scan the project for secrets and leaks")
    scan.add_argument("--root", help="project root (default: auto-detected)")
    scan.add_argument("--denylist", help="deny-list file (default: <project>/data/denylist.txt)")
    scan.set_defaults(func=cmd_scan_secrets)

    serve = subparsers.add_parser("serve", help="start the local laboratory web application")
    serve.add_argument("--source", choices=["esp32", "simulated"], default="esp32")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--env-file", help="path of an env file")
    serve.add_argument("--data-dir", help="data folder (default: <project>/data)")
    serve.add_argument("--time-scale", type=float, default=1.0,
                       help="simulation only: scale waits (ITI, display, stabilization)")
    serve.set_defaults(func=cmd_serve)

    guard = subparsers.add_parser("showcase-guard", help="check the static showcase build")
    guard.add_argument("--dist", required=True, help="showcase build directory")
    guard.set_defaults(func=cmd_showcase_guard)

    add_device_parser(subparsers)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        return 0
    result: int = func(args)
    return result
