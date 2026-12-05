"""FastAPI entry point. Phase 1: health check only."""

from fastapi import FastAPI

from app import __version__

app = FastAPI(title="GridWise-X API", version=__version__)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check: confirms the server is running."""
    return {"status": "ok", "version": __version__}
