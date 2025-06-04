"""
Authentication message handlers for the chat server.

This module contains handlers for authentication-related messages including
user registration, login, logout, and public key management.
"""

from datetime import UTC, datetime

from src.common.errors import ErrorCode
from src.common.logger import logger
from src.common.models import UserId, UserStatus, UserStatusInfo
from src.utils.protocol import (  # LoginRequestPayload,; LoginResponsePayload,; LogoutRequestPayload,; LogoutResponsePayload,
    ErrorResponsePayload,
    MessageType,
    RegisterRequestPayload,
    RegisterResponsePayload,
)
from src.utils.protocol.payloads import (
    LoginRequestPayload,
    LoginResponsePayload,
    LogoutRequestPayload,
    LogoutResponsePayload,
    UserStatusUpdateNotificationPayload,
)

from .base import HandlerContext


async def handle_register_request(
    payload: RegisterRequestPayload, context: HandlerContext
) -> None:
    """
    Handle user registration requests.

    Creates a new user account with the provided credentials and identity public key.

    Args:
        payload: Registration request payload containing username, password, and optional identity key
        context: Handler context with storage and communication services
    """
    try:
        # Validate username format and password strength
        result = await context.storage.create_user(
            payload.username,
            payload.password,
        )
        logger.info(f"User registration result: {result}")

        if result is not None:
            await context.communicator.send_response(
                MessageType.REGISTER_RESPONSE,
                RegisterResponsePayload(
                    success=True,
                    message="User registered successfully",
                    user_id=result.user_id,
                ),
            )
            logger.info(f"Successfully registered user: {payload.username}")
        else:
            await context.communicator.send_response(
                MessageType.REGISTER_RESPONSE,
                RegisterResponsePayload(
                    success=False,
                    message="User registration failed",
                    user_id=None,
                ),
            )
            logger.warning(f"Failed to register user: {payload.username}")

    except Exception as e:
        logger.error(f"Error during user registration for {payload.username}: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                error_message=f"Registration error: {str(e)}",
                error_details=None,
                retry_after=None,
                request_id=None,
            ),
        )


async def handle_login_request(
    payload: LoginRequestPayload, context: HandlerContext
) -> None:
    """
    Handle user login requests.

    Verifies credentials, creates session, and checks one-time pre-key count.

    Args:
        payload: Login request payload containing username, password, and optional ephemeral key
        context: Handler context with storage and communication services
    """
    try:
        # Verify credentials using storage service
        result = await context.storage.verify_user_credentials(
            payload.username, payload.password
        )

        if result is None:
            await context.communicator.send_response(
                MessageType.LOGIN_RESPONSE,
                LoginResponsePayload(
                    success=False,
                    message="Invalid credentials",
                    low_opk_count_warning=False,
                ),
            )
            logger.warning(f"Login failed for user: {payload.username}")
            return

        # Authenticate the session and store user information
        context.session_manager.authenticate_session(
            context.current_session.writer, result.user_id, result.username
        )

        # Update user's last login timestamp
        await context.storage.update_user_last_login(result.user_id)

        # Send success response with user details
        await context.communicator.send_response(
            MessageType.LOGIN_RESPONSE,
            LoginResponsePayload(
                success=True,
                message="Login successful",
                user_id=result.user_id,
                username=result.username,
                low_opk_count_warning=False,  # TODO: implement actual low OPK count warning
            ),
        )

        # Broadcast user's online status to all **other** users
        _all_sessions = context.session_manager.get_all_sessions()
        _other_online_users = [
            UserId(session.user_id) if session.user_id else None
            for session in _all_sessions
            if session.user_id != result.user_id
        ]

        if _other_online_users:
            await context.communicator.broadcast_to_specific_users(
                _other_online_users,  # type: ignore
                MessageType.USER_STATUS_UPDATE_NOTIFICATION,
                UserStatusUpdateNotificationPayload(
                    content=UserStatusInfo(
                        user_id=result.user_id,
                        username=result.username,
                        status=UserStatus.ONLINE,
                        last_seen=datetime.now(),
                    )
                ),
            )

        logger.info(f"Successfully logged in user: {payload.username}")

    except Exception as e:
        logger.error(f"Error during login for {payload.username}: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                error_message=f"Login error: {str(e)}",
                error_details=None,
                retry_after=None,
                request_id=None,
            ),
        )


async def handle_logout_request(
    payload: LogoutRequestPayload, context: HandlerContext
) -> None:
    """
    Handle user logout requests.

    Deauthenticates the session and broadcasts offline status.

    Args:
        payload: Logout request payload
        context: Handler context with storage and communication services
    """

    try:
        # Verify user is authenticated
        if (
            not context.current_session.is_authenticated
            or not context.current_session.user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                    error_message="Not authenticated",
                    error_details=None,
                    retry_after=None,
                    request_id=None,
                ),
            )
            return

        # Broadcast user's offline status to all **other** users
        # Noter that we should broadcast before actually deauthenticating the session, otherwise current_session will be None
        _all_sessions = context.session_manager.get_all_sessions()
        _other_online_users = [
            UserId(session.user_id) if session.user_id else None
            for session in _all_sessions
            if session.user_id != context.current_session.user_id
        ]

        if _other_online_users:
            await context.communicator.broadcast_to_specific_users(
                _other_online_users,  # type: ignore
                MessageType.USER_STATUS_UPDATE_NOTIFICATION,
                UserStatusUpdateNotificationPayload(
                    content=UserStatusInfo(
                        user_id=UserId(context.current_session.user_id),
                        username=context.current_session.username,  # type: ignore
                        status=UserStatus.OFFLINE,
                        last_seen=datetime.now(UTC),
                    )
                ),
            )

        user_id = context.current_session.user_id
        username = context.current_session.username or "Unknown User"

        # Deauthenticate the session using SessionManager
        deauthenticated = context.session_manager.deauthenticate_session(
            context.current_session.writer
        )

        if not deauthenticated:
            logger.warning(
                f"Failed to deauthenticate session for user {username} (ID: {user_id}). "
                "Proceeding with logout notification."
            )
            # Even if deauthentication in SessionManager failed, clear local session info
            context.current_session.user_id = None
            context.current_session.username = None
            context.current_session.is_authenticated = False
        else:
            logger.info(
                f"Session deauthenticated for user {username} (ID: {user_id}) by SessionManager."
            )

        # Send logout success response
        await context.communicator.send_response(
            MessageType.LOGOUT_RESPONSE,
            LogoutResponsePayload(
                success=True,
                message="Logged out successfully",
            ),
        )

        logger.info(f"User {username} (ID: {user_id}) logged out")

    except Exception as e:
        logger.error(f"Error during logout: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                error_message=f"Logout error: {str(e)}",
                error_details=None,
                retry_after=None,
                request_id=None,
            ),
        )
