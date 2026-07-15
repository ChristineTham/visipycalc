"""Entry point for ``python -m visipycalc``."""

from __future__ import annotations

import argparse
import sys


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="visipycalc",
        description="VisiPyCalc — a VisiCalc reimplementation in Python",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000)")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload (development)")
    parser.add_argument(
        "--terminal", action="store_true", help="Run terminal UI instead of web server"
    )
    parser.add_argument(
        "--file",
        default=None,
        help="Open a .vc/.dif/.xlsx file when launching terminal mode",
    )
    args = parser.parse_args()

    if args.terminal:
        try:
            from visipycalc.cli import run_terminal
        except ImportError as exc:
            print(f"terminal mode unavailable: {exc}", file=sys.stderr)
            sys.exit(1)
        run_terminal(args.file)
        return

    try:
        import uvicorn
    except ImportError:
        print("uvicorn is required: pip install uvicorn", file=sys.stderr)
        sys.exit(1)

    uvicorn.run(
        "visipycalc.api.app:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
