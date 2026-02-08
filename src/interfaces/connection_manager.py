"""Abstract interface for WebSocket connection management."""

from abc import ABC, abstractmethod

from fastapi import WebSocket


class IConnectionManager(ABC):
    """Protocol for managing active WebSocket connections.

    Defines the contract for registering, unregistering, and querying
    connected WebSocket clients.
    """

    @abstractmethod
    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a new WebSocket connection.

        Args:
            websocket: The incoming WebSocket connection to register.
        """

    @abstractmethod
    def disconnect(self, websocket: WebSocket) -> None:
        """Unregister a WebSocket connection.

        Args:
            websocket: The WebSocket connection to remove.
        """

    @abstractmethod
    def active_count(self) -> int:
        """Return the number of currently active connections.

        Returns:
            Count of registered WebSocket connections.
        """
