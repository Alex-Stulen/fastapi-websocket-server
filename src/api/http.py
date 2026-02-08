"""HTTP endpoints — manual broadcast trigger."""

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from src.core.logging import get_logger
from src.services.broadcaster import Broadcaster

logger = get_logger(__name__)

router = APIRouter()


class BroadcastRequest(BaseModel):
    """Payload for the /broadcast endpoint.

    Attributes:
        message: Arbitrary JSON-serialisable data to send to all clients.
    """

    message: dict[str, Any]


def create_http_router(broadcaster: Broadcaster) -> APIRouter:
    """Build the HTTP router with injected dependencies.

    Args:
        broadcaster: Service used to fan-out messages to WS clients.

    Returns:
        An APIRouter with the POST /broadcast endpoint registered.
    """

    @router.post("/broadcast")
    async def broadcast(payload: BroadcastRequest) -> dict[str, str]:
        """Broadcast a JSON message to all connected WebSocket clients.

        Args:
            payload: Request body containing the message dictionary.

        Returns:
            A status confirmation dictionary.
        """
        await broadcaster.broadcast(payload.message)
        logger.info("Manual broadcast triggered via HTTP: %s", payload.message)
        return {"status": "ok"}

    return router
