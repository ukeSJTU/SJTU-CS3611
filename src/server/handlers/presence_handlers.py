"""
Presence and heartbeat handlers for the chat server.

This module contains handlers for presence management including
heartbeat processing and user status queries.
"""

import time
from datetime import datetime
from typing import List

from src.common.errors import ErrorCode
from src.common.logger import logger
from src.common.models import UserId, UserStatus, UserStatusInfo
from src.utils.protocol import (
    HeartbeatRequestPayload,
    HeartbeatResponsePayload,
    MessageType,
)
from src.utils.protocol.payloads import (
    ErrorResponsePayload,
    QueryUserStatusRequestPayload,
    QueryUserStatusResponsePayload,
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


async def handle_query_user_status_request(
    payload: QueryUserStatusRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to query the status of specific users.

    When target_user_ids is empty, returns ALL currently online users.
    This enables the online user discovery flow where new users can
    discover who is already online.

    Args:
        payload: User status query request payload
        context: Handler context with storage and communication services
    """
    try:
        # Verify requestor is authenticated
        if (
            not context.current_session.is_authenticated
            or not context.current_session.user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                    error_message="User is not authenticated",
                ),
            )
            return

        # Handle empty target_user_ids - return ALL online users
        if not payload.target_user_ids or len(payload.target_user_ids) == 0:
            logger.info(
                f"User {context.current_session.username} requesting all online users"
            )

            # Get all active sessions (online users)
            all_sessions = context.session_manager.get_all_sessions()
            statuses: List[UserStatusInfo] = []

            for session in all_sessions:
                if session.is_authenticated and session.user_id and session.username:
                    # Include all online users (including the requestor themselves)
                    statuses.append(
                        UserStatusInfo(
                            user_id=UserId(session.user_id),
                            username=session.username,
                            status=UserStatus.ONLINE,
                            last_seen=datetime.now(),
                        )
                    )

            await context.communicator.send_response(
                MessageType.QUERY_USER_STATUS_RESPONSE,
                QueryUserStatusResponsePayload(
                    results=statuses,
                ),
            )

            logger.info(
                f"Returned {len(statuses)} online users to {context.current_session.username}"
            )
            return

        # Handle specific target_user_ids - original logic
        statuses: List[UserStatusInfo] = []

        for user_id in payload.target_user_ids:
            # Check if user exists
            user_data = await context.storage.get_user_by_user_id(UserId(user_id))

            if not user_data:
                # User doesn't exist
                statuses.append(
                    UserStatusInfo(
                        user_id=UserId(user_id),
                        username="Unknown User",
                        status=UserStatus.UNKNOWN,
                        last_seen=None,
                    )
                )
                continue

            # From here, we can assume that the user exists
            # Check if user has an active session
            user_session_info = context.session_manager.get_session_by_user_id(user_id)

            if user_session_info:
                # If online, add to results with ONLINE status
                statuses.append(
                    UserStatusInfo(
                        user_id=UserId(user_id),
                        username=user_data.username,
                        status=user_session_info.status or UserStatus.ONLINE,
                        last_seen=user_session_info.last_seen,
                    )
                )
            else:
                # If offline, add to results with OFFLINE status
                # Could potentially use last_login_at from user_data in the future
                statuses.append(
                    UserStatusInfo(
                        user_id=UserId(user_id),
                        username=user_data.username,
                        status=UserStatus.OFFLINE,
                        last_seen=user_data.last_login_at,
                    )
                )

        # Send QUERY_USER_STATUS_RESPONSE with results
        await context.communicator.send_response(
            MessageType.QUERY_USER_STATUS_RESPONSE,
            QueryUserStatusResponsePayload(
                results=statuses,
            ),
        )

        logger.info(
            f"User {context.current_session.username} queried status for {len(payload.target_user_ids)} users"
        )

    except Exception as e:
        logger.error(f"Error querying user statuses: {str(e)}")
        await context.communicator.send_response(
            MessageType.QUERY_USER_STATUS_RESPONSE,
            QueryUserStatusResponsePayload(
                results=[],
            ),
        )
