"""State management service for Streamlit UI."""

import time
from typing import TYPE_CHECKING, Any, Optional

import streamlit as st

from src.client.state import ApplicationState, NotificationType
from src.common.logger import logger
from src.common.models import UserId

if TYPE_CHECKING:
    from src.client.core.client import ClientCore
else:
    from src.client.core.client import ClientCore


def setup_client_core() -> "ClientCore":
    """
    Setup and configure the ClientCore instance.

    Returns:
        ClientCore: Configured client core instance.
    """
    if st.session_state.client_core is None:
        st.session_state.client_core = ClientCore(
            st.session_state.config, st.session_state.app_state
        )

        # TODO: # Setup UI callbacks using the new interface
        # st.session_state.client_core.set_ui_callbacks(
        #     on_connected=lambda: st.rerun(),
        #     on_disconnected=lambda reason: handle_disconnection(reason),
        #     on_error=lambda code, msg: handle_error(code, msg),
        # )

        # Setup state notification listener
        st.session_state.app_state.add_notification_listener(handle_state_notification)

    return st.session_state.client_core


def handle_disconnection(reason: str) -> None:
    """
    Handle network disconnection.

    Args:
        reason: Reason for disconnection.
    """
    st.session_state.authenticated = False
    st.error(f"Disconnected from server: {reason}")
    st.rerun()


def handle_error(code: int, message: str) -> None:
    """
    Handle client errors.

    Args:
        code: Error code.
        message: Error message.
    """
    st.error(f"Error {code}: {message}")


def handle_state_notification(
    notification_type: NotificationType, data: Optional[Any]
) -> None:
    """
    Handle application state notifications.

    Note: This function is called from background threads and cannot access
    Streamlit session state. We just log the notifications here.

    Args:
        notification_type: Type of notification.
        data: Notification data.
    """
    # Just log the notifications - we'll poll for state changes in the main thread
    if notification_type == NotificationType.AUTH_STATE_CHANGED:
        logger.info("Authentication state changed")

    elif notification_type == NotificationType.REGISTRATION_RESULT:
        logger.info(f"Registration result: {data}")

    elif notification_type == NotificationType.USER_STATUS_CHANGED:
        logger.info(f"User status changed: {data}")
        # Individual user status update

    elif notification_type == NotificationType.USER_STATUS_BATCH_UPDATE:
        logger.info(f"User status batch update: {len(data) if data else 0} users")
        # Batch user status update

    elif notification_type == NotificationType.MESSAGE_RECEIVED:
        logger.info("New message received")

    elif notification_type == NotificationType.MESSAGE_SENT:
        logger.info("Message sent successfully")

    elif notification_type == NotificationType.CONVERSATION_UPDATED:
        logger.info("Conversation updated")

    else:
        logger.debug(f"Received notification: {notification_type} with data: {data}")


def check_authentication_state() -> None:
    """
    Check for authentication state changes and update UI accordingly.
    This runs in the main thread and can safely access session state.
    """
    if not st.session_state.client_core or not st.session_state.app_state:
        return

    # Check if authentication state has changed
    is_authenticated = st.session_state.app_state.is_authenticated()

    if is_authenticated and not st.session_state.authenticated:
        # User just logged in
        auth_info = st.session_state.app_state.get_auth_info()
        st.session_state.authenticated = True
        st.session_state.username = auth_info.get("username", "")
        st.session_state.user_id = auth_info.get("user_id", "")

        st.success(f"Successfully logged in as {st.session_state.username}")
        st.rerun()

    elif not is_authenticated and st.session_state.authenticated:
        # User logged out
        st.session_state.authenticated = False
        st.session_state.username = ""
        st.session_state.user_id = ""
        st.session_state.current_conversation = None
        # Reset user status related session state
        st.session_state.user_status_queried = False
        st.session_state.cached_user_statuses = {}
        st.session_state.auto_refresh_status = False
        st.rerun()


def check_user_status_updates() -> None:
    """
    Check for user status updates and refresh UI if needed.
    This function monitors user status changes and triggers UI updates.
    """
    if not st.session_state.app_state:
        return

    # Check if we have new user status data
    current_statuses = st.session_state.app_state.get_user_statuses()

    # Compare with cached statuses to detect changes
    cached_statuses = st.session_state.get("cached_user_statuses", {})

    if current_statuses != cached_statuses:
        # User statuses have changed, update cache and potentially refresh UI
        st.session_state.cached_user_statuses = current_statuses
        logger.info(f"User status update detected: {len(current_statuses)} users")


def check_message_updates() -> None:
    """Check for new messages and update UI accordingly."""
    if not st.session_state.app_state:
        return

    # Get current conversation count
    current_count = st.session_state.app_state.get_total_message_count()
    last_count = st.session_state.get("last_message_count", 0)

    if current_count != last_count:
        st.session_state.last_message_count = current_count
        logger.info(f"Message count changed: {current_count}")
        # If we're in chat view, refresh to show new messages
        if st.session_state.view_mode == "chat":
            st.rerun()
