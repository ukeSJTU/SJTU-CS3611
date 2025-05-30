"""
Presence and heartbeat handlers for the chat server.

This module contains handlers for presence management including
heartbeat processing and user status queries.
"""

import time
from datetime import datetime

from src.common.logger import logger
from src.utils.protocol import (
    HeartbeatRequestPayload,
    HeartbeatResponsePayload,
    MessageType,
)

from .base import HandlerContext


async def handle_heartbeat_request(
    payload: HeartbeatRequestPayload, context: HandlerContext
) -> None:
    """
    Handle heartbeat messages from clients.

    Heartbeats are used to maintain connection state and detect client availability.
    The session's last heartbeat time is automatically updated by the server core.

    Args:
        payload: Heartbeat request payload
        context: Handler context with storage and communication services
    """
    try:
        # Send heartbeat response with server timestamp
        await context.communicator.send_response(
            MessageType.HEARTBEAT_RESPONSE,
            HeartbeatResponsePayload(server_timestamp=datetime.now()),
        )
        context.current_session.last_heartbeat_time = time.time()

        logger.info(
            f"Heartbeat from authenticated user {context.current_session.user_id} at {payload.client_timestamp}"
        )
        context.current_session.last_seen = payload.client_timestamp

    except Exception as e:
        logger.error(f"Error handling heartbeat request: {str(e)}")
        # Note: We don't send error responses for heartbeat failures
        # as this could cause communication loops
