"""WebSocket endpoint with connection lifecycle management."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from src.core.logging import get_logger
from src.services.connection_manager import ConnectionManager
from src.services.shutdown_manager import ShutdownManager

logger = get_logger(__name__)

router = APIRouter()


def create_websocket_router(
    connection_manager: ConnectionManager,
    shutdown_manager: ShutdownManager,
) -> APIRouter:
    """Build the WebSocket router with injected dependencies.

    Args:
        connection_manager: Manages active WebSocket connections.
        shutdown_manager: Tracks shutdown state to reject new connections.

    Returns:
        An APIRouter with the /ws endpoint registered.
    """

    @router.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        """Handle a single WebSocket connection lifecycle.

        Rejects new connections during shutdown. After acceptance, echoes
        every client message back and cleans up on disconnect.

        Args:
            websocket: The incoming WebSocket connection.
        """
        if shutdown_manager.is_shutting_down:
            logger.info("Rejected new WS connection — server is shutting down.")
            await websocket.close(code=status.WS_1001_GOING_AWAY)
            return

        await connection_manager.connect(websocket)
        try:
            while True:
                data = await websocket.receive_text()
                logger.info("Received message from client: %s", data)
                await websocket.send_text(data)  # echo back
        except WebSocketDisconnect:
            pass
        finally:
            connection_manager.disconnect(websocket)

    return router
