"""Entry point — exposes the FastAPI app instance for uvicorn."""

from src.app import create_app

app = create_app()
