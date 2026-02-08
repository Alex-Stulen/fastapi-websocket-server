"""FastAPI application factory with lifespan management."""

import asyncio
import logging
import os
import signal
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from src.api.http import create_http_router
from src.api.websocket import create_websocket_router
from src.core.config import settings
from src.core.logging import configure_logging, get_logger
from src.services.broadcaster import Broadcaster
from src.services.connection_manager import ConnectionManager
from src.services.shutdown_manager import ShutdownManager

logger = get_logger(__name__)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Wires together all services and registers routes using a lifespan
    context manager for startup/shutdown logic.

    Signal handling (SIGTERM / SIGINT) is intercepted during startup so that
    graceful WebSocket shutdown runs *before* uvicorn starts its own
    connection teardown.

    Returns:
        A fully configured FastAPI application instance.
    """
    configure_logging()

    connection_manager = ConnectionManager()
    broadcaster = Broadcaster(connection_manager)
    shutdown_manager = ShutdownManager(connection_manager)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Manage application startup and graceful shutdown.

        Signal handlers are installed at startup so that SIGTERM/SIGINT
        triggers our graceful WebSocket shutdown *before* uvicorn starts
        closing connections.  The finally block below only runs for
        programmatic shutdowns (e.g. tests, hot-reload).

        Args:
            app: The FastAPI application instance (unused but required by signature).

        Yields:
            Control to the running application.
        """
        logger.info("Application starting up.")

        periodic_task = asyncio.create_task(_periodic_broadcast(broadcaster))

        loop = asyncio.get_running_loop()
        _signal_received = False

        def _on_signal() -> None:
            nonlocal _signal_received
            if _signal_received:
                logger.debug("Repeated shutdown signal ignored — graceful shutdown already in progress.")
                return
            _signal_received = True
            asyncio.create_task(
                _graceful_shutdown(shutdown_manager, periodic_task)
            )

        loop.add_signal_handler(signal.SIGTERM, _on_signal)
        loop.add_signal_handler(signal.SIGINT, _on_signal)

        try:
            yield
        finally:
            # Only reached for programmatic shutdown (no SIGTERM/SIGINT).
            if not _signal_received:
                await _perform_shutdown(shutdown_manager, periodic_task)
            logger.info("Application shut down.")

    app = FastAPI(lifespan=lifespan)
    app.include_router(create_websocket_router(connection_manager, shutdown_manager))
    app.include_router(create_http_router(broadcaster))
    _add_websocket_docs(app)

    return app


def _add_websocket_docs(app: FastAPI) -> None:
    """Inject the WebSocket endpoint into the OpenAPI schema.

    OpenAPI 3.0 does not support WebSocket natively, so the /ws path is
    documented as a GET request that upgrades to WebSocket (101 response).

    Args:
        app: The FastAPI application instance to patch.
    """

    def custom_openapi() -> dict:
        if app.openapi_schema:
            return app.openapi_schema

        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        schema["paths"]["/ws"] = {
            "get": {
                "tags": ["WebSocket"],
                "summary": "Real-time WebSocket connection",
                "description": (
                    "Establishes a persistent WebSocket connection for real-time"
                    " notifications.\n\n"
                    "**Connect:** `ws://<host>/ws`\n\n"
                    "**Server sends:**\n"
                    "- Periodic `{\"type\": \"ping\", \"timestamp\": \"...\"}` heartbeats\n"
                    "- Any message broadcast via `POST /broadcast`\n\n"
                    "**Client sends:** any text — echoed back immediately.\n\n"
                    "**Shutdown behaviour:** new connections are rejected with"
                    " close code `1001 Going Away` once shutdown is in progress."
                ),
                "responses": {
                    "101": {
                        "description": "Switching Protocols — WebSocket handshake accepted"
                    },
                    "403": {
                        "description": "Forbidden — server is shutting down"
                    },
                },
            }
        }
        app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[method-assign]


async def _perform_shutdown(
    shutdown_manager: ShutdownManager,
    periodic_task: asyncio.Task,
) -> None:
    """Stop accepting connections, cancel the broadcast task, and wait.

    Shared by both signal-triggered and programmatic shutdown paths.

    Args:
        shutdown_manager: Controls shutdown state and waits for completion.
        periodic_task: The background broadcast task to cancel.
    """
    shutdown_manager.initiate()

    periodic_task.cancel()
    try:
        await periodic_task
    except asyncio.CancelledError:
        pass

    await shutdown_manager.wait_for_completion()


async def _graceful_shutdown(
    shutdown_manager: ShutdownManager,
    periodic_task: asyncio.Task,
) -> None:
    """Handle SIGTERM/SIGINT: perform shutdown then exit the process.

    Args:
        shutdown_manager: Controls shutdown state and waits for completion.
        periodic_task: The background broadcast task to cancel.
    """
    logger.info("Shutdown signal received. Starting graceful shutdown.")
    await _perform_shutdown(shutdown_manager, periodic_task)
    logger.info("Application shut down.")
    logging.shutdown()
    os._exit(0)


async def _periodic_broadcast(broadcaster: Broadcaster) -> None:
    """Send a heartbeat ping to all clients every N seconds.

    Args:
        broadcaster: The broadcast service to use.
    """
    while True:
        await asyncio.sleep(settings.broadcast_interval_seconds)
        await broadcaster.broadcast(
            {
                "type": "ping",
                "timestamp": datetime.now(tz=timezone.utc).isoformat(),
            }
        )
