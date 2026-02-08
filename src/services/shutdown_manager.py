"""Graceful shutdown manager — waits for connections or timeout."""

import asyncio
import time

from src.core.config import settings
from src.core.logging import get_logger
from src.services.connection_manager import ConnectionManager

logger = get_logger(__name__)


class ShutdownManager:
    """Coordinates graceful shutdown for a single uvicorn worker process.

    Each worker manages its own connections independently — no cross-process
    state is used.  On shutdown signal the manager:

    1. Marks the application as shutting down (new WS connections refused).
    2. Periodically logs remaining connections and time until forced exit.
    3. Resolves when either all connections close or the timeout elapses.

    Args:
        connection_manager: The manager holding this worker's active connections.
    """

    def __init__(self, connection_manager: ConnectionManager) -> None:
        self._manager = connection_manager
        self._shutting_down = False
        self._shutdown_event = asyncio.Event()

    @property
    def is_shutting_down(self) -> bool:
        """Return True if a shutdown has been initiated."""
        return self._shutting_down

    def initiate(self) -> None:
        """Mark the service as shutting down and trigger the wait loop."""
        if self._shutting_down:
            return
        self._shutting_down = True
        self._shutdown_event.set()

    async def wait_for_completion(self) -> None:
        """Block until all connections close or the timeout expires.

        Logs progress every ``SHUTDOWN_LOG_INTERVAL_SECONDS`` seconds.
        """
        await self._shutdown_event.wait()

        timeout = settings.shutdown_timeout_seconds
        log_interval = settings.shutdown_log_interval_seconds
        deadline = time.monotonic() + timeout

        logger.info(
            "Graceful shutdown started. Waiting up to %d seconds for %d "
            "active connection(s) to close.",
            timeout,
            self._manager.active_count(),
        )

        while True:
            remaining = deadline - time.monotonic()
            active = self._manager.active_count()

            if active == 0:
                logger.info("All connections closed. Shutdown complete.")
                return

            if remaining <= 0:
                logger.warning(
                    "Shutdown timeout reached with %d connection(s) still active."
                    " Forcing exit.",
                    active,
                )
                return

            logger.info(
                "Shutdown in progress — active connections: %d, "
                "time remaining: %.0f s",
                active,
                remaining,
            )

            await asyncio.sleep(min(log_interval, remaining))
