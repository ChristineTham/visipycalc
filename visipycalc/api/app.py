"""FastAPI application factory for VisiPyCalc."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from visipycalc.api.routes import router

_FRONTEND_DIR = Path(__file__).parent.parent.parent / "frontend"


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="VisiPyCalc",
        description="A reimplementation of VisiCalc in Python with a web interface",
        version="0.1.0",
    )

    # REST API routes
    app.include_router(router, prefix="/api")

    # Serve the static frontend
    if _FRONTEND_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")

    return app


app = create_app()
