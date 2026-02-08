"""Concrete WebSocket connection manager."""

import asyncio
from collections.abc import Iterator

from fastapi import WebSocket

from src.core.logging import get_logger
from src.interfaces.connection_manager import IConnectionManager

logger = get_logger(__name__)


class ConnectionManager(IConnectionManager):
    """Thread-safe async manager for active WebSocket connections.

    Uses an asyncio.Lock to protect the internal connection set so that
    concurrent coroutines can safely register and unregister clients.
    """

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a new WebSocket connection.

        Args:
            websocket: The incoming WebSocket connection to register.
        """
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)
        logger.info(
            "Client connected. Active connections: %d", len(self._connections)
        )

    def disconnect(self, websocket: WebSocket) -> None:
        """Unregister a WebSocket connection.

        Args:
            websocket: The WebSocket connection to remove.
        """
        self._connections.discard(websocket)
        logger.info(
            "Client disconnected. Active connections: %d", len(self._connections)
        )

    def active_count(self) -> int:
        """Return the number of currently active connections.

        Returns:
            Count of registered WebSocket connections.
        """
        return len(self._connections)

    def __iter__(self) -> Iterator[WebSocket]:
        """Iterate over a snapshot of active connections.

        Returns:
            An iterator over the current set of WebSocket connections.
        """
        return iter(set(self._connections))
