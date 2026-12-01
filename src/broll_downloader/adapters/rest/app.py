"""FastAPI application factory and CLI entry point."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from broll_downloader.adapters.rest.routes import create_router
from broll_downloader.application.use_cases import BrollService
from broll_downloader.composition import PROJECT_ROOT, build_service

STATIC_DIR = Path(__file__).resolve().parent.parent / "web" / "static"
FIXTURES_DIR = PROJECT_ROOT / "fixtures"


def create_app(service: BrollService | None = None) -> FastAPI:
    svc = service or build_service()
    app = FastAPI(title="B-roll Downloader", version="0.1.0")
    app.state.service = svc
    app.include_router(create_router())

    if FIXTURES_DIR.exists():
        app.mount(
            "/fixtures",
            StaticFiles(directory=str(FIXTURES_DIR)),
            name="fixtures",
        )

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

        @app.get("/")
        def index() -> FileResponse:
            return FileResponse(STATIC_DIR / "index.html")

    return app


def main() -> None:
    import uvicorn

    uvicorn.run(
        "broll_downloader.adapters.rest.app:create_app",
        factory=True,
        host="127.0.0.1",
        port=8000,
        reload=False,
    )


if __name__ == "__main__":
    main()
