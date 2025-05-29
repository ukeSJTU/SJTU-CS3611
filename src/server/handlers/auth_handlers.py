"""
Authentication message handlers for the chat server.

This module contains handlers for authentication-related messages including
user registration, login, logout, and public key management.
"""

from src.common.errors import ErrorCode
from src.common.logger import logger
from src.utils.protocol import (  # LoginRequestPayload,; LoginResponsePayload,; LogoutRequestPayload,; LogoutResponsePayload,
    ErrorResponsePayload,
    MessageType,
    RegisterRequestPayload,
    RegisterResponsePayload,
)
from src.utils.protocol.payloads import LoginRequestPayload, LogoutRequestPayload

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
    return  # TODO: unimplemented
    # try:
    #     # Verify credentials using storage service
    #     result = await context.storage.verify_user_credentials(
    #         payload.username, payload.password
    #     )

    #     if result is None:
    #         await context.communicator.send_response(
    #             MessageType.LOGIN_RESPONSE,
    #             LoginResponsePayload(
    #                 success=False,
    #                 message="Invalid credentials",
    #                 low_opk_count_warning=False,
    #             ),
    #         )
    #         logger.warning(f"Login failed for user: {payload.username}")
    #         return

    #     # Authenticate the session and store user information
    #     context.session_manager.authenticate_session(
    #         context.current_session.writer, result.user_id, result.username
    #     )

    #     # Handle ephemeral public key if provided during login
    #     if payload.ephemeral_public_key:
    #         context.current_session.ephemeral_public_key = payload.ephemeral_public_key
    #         context.session_manager.update_ephemeral_public_key(
    #             result.user_id, payload.ephemeral_public_key
    #         )
    #         logger.info(
    #             f"Ephemeral public key updated for user {result.user_id} during login."
    #         )
    #     else:
    #         # If not provided, ensure any old ephemeral key for this session writer is cleared
    #         # or log that none was provided.
    #         # TODO: for now, we just log a warning. In the future, ephemeral public key should be mandatory.
    #         logger.warning(
    #             f"User {result.user_id} logged in without providing/updating an ephemeral public key."
    #         )

    #     # Check one-time pre-key count for low count warning
    #     opk_count = await context.storage.get_unused_opk_count_for_user(result.user_id)
    #     logger.debug(f"User {result.user_id} has {opk_count} unused one-time pre-keys")
    #     low_opk_warning = opk_count < MIN_OPK_THRESHOLD

    #     # Update user's last login timestamp
    #     await context.storage.update_user_last_login(result.user_id)

    #     # Send success response with user details
    #     await context.communicator.send_response(
    #         MessageType.LOGIN_RESPONSE,
    #         LoginResponsePayload(
    #             success=True,
    #             message="Login successful",
    #             user_id=result.user_id,
    #             username=result.username,
    #             low_opk_count_warning=low_opk_warning,
    #         ),
    #     )

    #     # Broadcast user's online status to other users
    #     await _broadcast_user_status_change(context, result, online=True)

    #     logger.info(f"Successfully logged in user: {payload.username}")

    # except Exception as e:
    #     logger.error(f"Error during login for {payload.username}: {str(e)}")
    #     await context.communicator.send_response(
    #         MessageType.LOGIN_RESPONSE,
    #         LoginResponsePayload(
    #             success=False,
    #             message=f"Login error: {str(e)}",
    #             low_opk_count_warning=False,
    #         ),
    #     )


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

    return  # TODO: unimplemented
    # try:
    #     # Verify user is authenticated
    #     if (
    #         not context.current_session.is_authenticated
    #         or not context.current_session.user_id
    #     ):
    #         await context.communicator.send_response(
    #             MessageType.ERROR_RESPONSE,
    #             ErrorResponsePayload(
    #                 error_category=ErrorCategory.AUTHENTICATION,
    #                 error_code=2001,
    #                 error_message="Not authenticated",
    #             ),
    #         )
    #         return

    #     user_id = context.current_session.user_id
    #     username = context.current_session.username or "Unknown User"

    #     # Deauthenticate the session using SessionManager
    #     deauthenticated = context.session_manager.deauthenticate_session(
    #         context.current_session.writer
    #     )

    #     if not deauthenticated:
    #         logger.warning(
    #             f"Failed to deauthenticate session for user {username} (ID: {user_id}). "
    #             "Proceeding with logout notification."
    #         )
    #         # Even if deauthentication in SessionManager failed, clear local session info
    #         context.current_session.user_id = None
    #         context.current_session.username = None
    #         context.current_session.is_authenticated = False
    #     else:
    #         logger.info(
    #             f"Session deauthenticated for user {username} (ID: {user_id}) by SessionManager."
    #         )

    #     # Broadcast offline status to other users
    #     await _broadcast_user_status_change_by_id(
    #         context, user_id, username, online=False
    #     )

    #     # Send logout success response
    #     await context.communicator.send_response(
    #         MessageType.LOGOUT_RESPONSE,
    #         LogoutResponsePayload(
    #             success=True,
    #             message="Logged out successfully",
    #         ),
    #     )

    #     logger.info(f"User {username} (ID: {user_id}) logged out")

    # except Exception as e:
    #     logger.error(f"Error during logout: {str(e)}")
    #     await context.communicator.send_response(
    #         MessageType.LOGOUT_RESPONSE,
    #         LogoutResponsePayload(
    #             success=False,
    #             message=f"Logout error: {str(e)}",
    #         ),
    #     )
