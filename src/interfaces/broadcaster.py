"""Abstract interface for broadcasting messages to WebSocket clients."""

from abc import ABC, abstractmethod
from typing import Any


class IBroadcaster(ABC):
    """Protocol for broadcasting messages to all connected clients."""

    @abstractmethod
    async def broadcast(self, message: dict[str, Any]) -> None:
        """Send a JSON message to every active WebSocket connection.

        Args:
            message: A JSON-serialisable dictionary to send.
        """
