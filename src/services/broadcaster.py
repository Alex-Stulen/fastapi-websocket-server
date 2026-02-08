"""Broadcast service for sending JSON messages to all connected clients."""

import asyncio
import traceback
from typing import Any

from fastapi import WebSocket
from fastapi.websockets import WebSocketState

from src.core.logging import get_logger
from src.interfaces.broadcaster import IBroadcaster
from src.services.connection_manager import ConnectionManager

logger = get_logger(__name__)


class Broadcaster(IBroadcaster):
    """Sends JSON messages to every active WebSocket connection.

    Disconnected sockets are cleaned up automatically when a send fails.

    Args:
        connection_manager: The manager holding active connections.
    """

    def __init__(self, connection_manager: ConnectionManager) -> None:
        self._manager = connection_manager

    async def broadcast(self, message: dict[str, Any]) -> None:
        """Send a JSON message to all connected clients concurrently.

        Connections that raise an error during send are silently removed.

        Args:
            message: A JSON-serialisable dictionary to broadcast.
        """
        dead: list[WebSocket] = []

        async def _send(ws: WebSocket) -> None:
            try:
                if ws.client_state == WebSocketState.CONNECTED:
                    await ws.send_json(message)
            except (Exception, ):
                logger.error(traceback.format_exc())
                dead.append(ws)

        await asyncio.gather(*(_send(ws) for ws in self._manager))

        for ws in dead:
            self._manager.disconnect(ws)

        if self._manager.active_count() > 0:
            logger.info(
                "Broadcast sent to %d client(s): %s",
                self._manager.active_count(),
                message,
            )
