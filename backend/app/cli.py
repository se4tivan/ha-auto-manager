"""Command line entry point for the backend.

Usage::

    python -m app.cli serve --host 0.0.0.0 --port 8650
    auto-manager serve --reload
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

import uvicorn

from app.config import settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="auto-manager", description="HA Auto Manager backend")
    subparsers = parser.add_subparsers(dest="command")

    serve = subparsers.add_parser("serve", help="Run the FastAPI backend with uvicorn")
    serve.add_argument("--host", default=settings.host, help="Bind address")
    serve.add_argument("--port", type=int, default=settings.port, help="Bind port")
    serve.add_argument("--reload", action="store_true", help="Reload on code changes")
    serve.add_argument("--log-level", default="info", help="Uvicorn log level")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command in (None, "serve"):
        uvicorn.run(
            "app.main:app",
            host=getattr(args, "host", settings.host),
            port=getattr(args, "port", settings.port),
            reload=getattr(args, "reload", False),
            log_level=getattr(args, "log_level", "info"),
        )
        return 0
    parser.print_help()
    return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
