import os
import subprocess
import sys
import time
from datetime import datetime
from typing import TYPE_CHECKING, Any, Callable, Optional

import streamlit as st

from src.client.args import get_config_overrides, parse_streamlit_arguments
from src.client.state import ApplicationState, NotificationType
from src.common.config import ClientConfig, load_client_config
from src.common.env import OPERATION_TIMEOUT_SECONDS, POLL_INTERVAL
from src.common.logger import logger, setup_logging
from src.common.models import UserId

if TYPE_CHECKING:
    from src.client.core.client import ClientCore
else:
    from src.client.core.client import ClientCore


def initialize_session_state() -> None:
    """Initialize session state variables."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "username" not in st.session_state:
        st.session_state.username = ""
    if "user_id" not in st.session_state:
        st.session_state.user_id = ""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "config" not in st.session_state:
        st.session_state.config = load_client_config()
    if "client_core" not in st.session_state:
        st.session_state.client_core = None
    if "app_state" not in st.session_state:
        st.session_state.app_state = ApplicationState()
    if "current_conversation" not in st.session_state:
        st.session_state.current_conversation = None
    if "selected_user_id" not in st.session_state:
        st.session_state.selected_user_id = None
    if "selected_username" not in st.session_state:
        st.session_state.selected_username = None
    if "available_users" not in st.session_state:
        st.session_state.available_users = {}
    if "registration_mode" not in st.session_state:
        st.session_state.registration_mode = False
    if "last_notification_processed" not in st.session_state:
        st.session_state.last_notification_processed = time.time()
    if "operation_pending" not in st.session_state:
        # Stores the name of the pending operation, e.g., "login", "register"
        st.session_state.operation_pending = None
    if "operation_start_time" not in st.session_state:
        st.session_state.operation_start_time = None
    if "operation_message" not in st.session_state:
        st.session_state.operation_message = ""  # For the spinner message
    if "user_status_queried" not in st.session_state:
        st.session_state.user_status_queried = False
    if "cached_user_statuses" not in st.session_state:
        st.session_state.cached_user_statuses = {}
    if "auto_refresh_status" not in st.session_state:
        st.session_state.auto_refresh_status = False
    if "last_auto_refresh" not in st.session_state:
        st.session_state.last_auto_refresh = 0
    if "view_mode" not in st.session_state:
        st.session_state.view_mode = "conversations"  # "conversations" or "chat"


def handle_operation_polling(
    # Functions to check status and get data from ApplicationState
    # These are called from the main thread but read data set by background threads
    check_success_func: Callable,  # -> bool: Returns True if operation succeeded
    get_error_func: Callable,  # -> Optional[Dict[str, Any]]: Returns error dict or None
    clear_error_func: Callable,  # -> None: Clears the error in ApplicationState
    # Callbacks to update st.session_state and UI based on polling results
    # These are called from the main thread
    on_success_callback: Callable,  # -> None: Called when check_success_func is True
    on_failure_callback: Callable,  # -> None: Called when error or timeout occurs
) -> bool:
    """
    Handles generic operation polling.
    Returns True if polling is active or has just resolved (and likely reran),
    otherwise False.
    """
    if not st.session_state.get("operation_pending"):
        return False

    current_operation = st.session_state.operation_pending
    spinner_message = st.session_state.get(
        "operation_message", f"Processing {current_operation}..."
    )

    with st.spinner(spinner_message):
        # 1. Check for success
        if check_success_func():
            st.session_state.operation_pending = None  # Clear pending state
            on_success_callback()  # This callback should handle st.rerun() if needed
            return True  # Polling resolved (success)

        # 2. Check for errors from ApplicationState
        error_info = get_error_func()
        if error_info:
            st.error(
                f"{current_operation.capitalize()} failed: {error_info.get('error_message', 'Unknown error')}"
            )
            clear_error_func()
            st.session_state.operation_pending = None  # Clear pending state
            on_failure_callback()  # This callback might call st.rerun()
            st.rerun()  # Ensure UI updates to show error and remove spinner
            return True  # Polling resolved (error)

        # 3. Check for timeout
        if st.session_state.operation_start_time and (
            time.time() - st.session_state.operation_start_time
            > OPERATION_TIMEOUT_SECONDS
        ):
            st.error(
                f"{current_operation.capitalize()} request timed out. Please try again."
            )
            st.session_state.operation_pending = None  # Clear pending state
            on_failure_callback()
            st.rerun()  # Ensure UI updates for timeout
            return True  # Polling resolved (timeout)

        # 4. If still pending, continue polling
        time.sleep(POLL_INTERVAL)
        st.rerun()  # Key: Rerun the script to poll again
        return True  # Actively polling


def setup_client_core() -> ClientCore:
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

        # Query for online users immediately after login
        # if st.session_state.client_core and hasattr(
        #     st.session_state.client_core, "presence_service"
        # ):
        #     logger.info("Querying user status after successful login")
        #     if st.session_state.client_core.presence_service.query_all_user_status():
        #         st.session_state.user_status_queried = True
        #         logger.info("User status query initiated successfully after login")
        #     else:
        #         logger.warning("Failed to query user status after login")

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


def conversation_interface() -> None:
    """Display the conversation interface after successful login."""
    st.title("💬 Chat")

    client_core = setup_client_core()

    # Check for authentication state changes
    check_authentication_state()

    # Header with user info and logout button
    col1, col2 = st.columns([3, 1])
    with col1:
        st.subheader(f"Welcome, {st.session_state.username}!")
    with col2:
        if st.button("Logout", type="secondary"):
            client_core.logout()
            st.session_state.authenticated = False
            st.session_state.username = ""
            st.session_state.user_id = ""
            st.session_state.current_conversation = None
            st.session_state.selected_user_id = None
            st.session_state.selected_username = None
            st.session_state.view_mode = "conversations"
            st.rerun()

    # Query user status immediately after login if not done yet
    if not st.session_state.get("user_status_queried", False):
        if client_core.presence_service.query_all_user_status():
            st.session_state.user_status_queried = True
            st.rerun()

    # Check for user status updates and refresh UI if needed
    check_user_status_updates()

    # Check for new messages and update UI
    check_message_updates()

    # Main interface routing
    if st.session_state.view_mode == "conversations":
        display_conversation_selection(client_core)
    elif st.session_state.view_mode == "chat":
        display_chat_interface(client_core)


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


def display_conversation_selection(client_core: "ClientCore") -> None:
    """Display the conversation selection interface."""
    st.header("Select a Conversation")

    # Refresh button to get latest user status
    col1, col2 = st.columns([1, 3])
    with col1:
        if st.button("🔄 Refresh Users", help="Update list of available users"):
            with st.spinner("Refreshing user list..."):
                if client_core.presence_service.query_all_user_status():
                    st.success("User list refreshed")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("Failed to refresh user list")

    # Get available users (exclude current user)
    user_statuses = st.session_state.app_state.get_user_statuses()
    current_user_id = st.session_state.user_id

    available_users = {
        user_status.user_id: user_status
        for user_status in user_statuses.values()
        if user_status.user_id != current_user_id
    }

    if not available_users:
        st.info("🔍 No other users found. Click 'Refresh Users' to update the list.")
        return

    # Get existing conversations
    existing_conversations = st.session_state.app_state.get_conversations_for_user(
        UserId(current_user_id)
    )

    # Display existing conversations
    if existing_conversations:
        st.subheader("💬 Recent Conversations")

        for conversation in existing_conversations:
            other_user_id = conversation["other_user_id"]
            other_user_status = available_users.get(other_user_id)

            if other_user_status:
                last_message = conversation["last_message"]
                message_preview = (
                    last_message.content.body[:50] + "..."
                    if len(last_message.content.body) > 50
                    else last_message.content.body
                )

                # Create a container for each conversation
                with st.container():
                    col1, col2, col3 = st.columns([3, 2, 1])

                    with col1:
                        # Status indicator
                        status_emoji = (
                            "🟢" if other_user_status.status.value == "ONLINE" else "🔴"
                        )
                        st.write(f"{status_emoji} **{other_user_status.username}**")
                        st.caption(f"💬 {message_preview}")

                    with col2:
                        st.caption(
                            f"📅 {conversation['last_message_time'].strftime('%m/%d %H:%M')}"
                        )
                        st.caption(f"📊 {conversation['message_count']} messages")

                    with col3:
                        if st.button("Open", key=f"open_{other_user_id}"):
                            st.session_state.selected_user_id = other_user_id
                            st.session_state.selected_username = (
                                other_user_status.username
                            )
                            st.session_state.view_mode = "chat"
                            st.rerun()

                    st.divider()

    # Display all available users to start new conversations
    st.subheader("👥 Available Users")

    # Separate online and offline users
    online_users = []
    offline_users = []

    for user_status in available_users.values():
        if user_status.status.value == "ONLINE":
            online_users.append(user_status)
        else:
            offline_users.append(user_status)

    # Sort by username
    online_users.sort(key=lambda x: x.username.lower())
    offline_users.sort(key=lambda x: x.username.lower())

    # Display online users first
    if online_users:
        st.write("**🟢 Online Users**")
        for user_status in online_users:
            with st.container():
                col1, col2, col3 = st.columns([2, 2, 1])

                with col1:
                    st.write(f"👤 {user_status.username}")

                with col2:
                    st.caption(f"ID: {user_status.user_id}")

                with col3:
                    if st.button("Chat", key=f"chat_{user_status.user_id}"):
                        st.session_state.selected_user_id = user_status.user_id
                        st.session_state.selected_username = user_status.username
                        st.session_state.view_mode = "chat"
                        st.rerun()

    # Display offline users
    if offline_users:
        st.write("**🔴 Offline Users**")
        for user_status in offline_users:
            with st.container():
                col1, col2, col3 = st.columns([2, 2, 1])

                with col1:
                    st.write(f"👤 {user_status.username}")

                with col2:
                    st.caption(f"ID: {user_status.user_id}")
                    if user_status.last_seen:
                        st.caption(
                            f"Last seen: {user_status.last_seen.strftime('%m/%d %H:%M')}"
                        )

                with col3:
                    if st.button("Chat", key=f"chat_{user_status.user_id}"):
                        st.session_state.selected_user_id = user_status.user_id
                        st.session_state.selected_username = user_status.username
                        st.session_state.view_mode = "chat"
                        st.rerun()


def display_chat_interface(client_core: "ClientCore") -> None:
    """Display the chat interface for a selected conversation."""
    if not st.session_state.selected_user_id or not st.session_state.selected_username:
        st.error("No user selected for chat")
        st.session_state.view_mode = "conversations"
        st.rerun()
        return

    # Header with back button and user info
    col1, col2, col3 = st.columns([1, 3, 1])

    with col1:
        if st.button("← Back", help="Return to conversation list"):
            st.session_state.view_mode = "conversations"
            st.rerun()

    with col2:
        st.subheader(f"💬 Chat with {st.session_state.selected_username}")

    with col3:
        # Show user status
        user_statuses = st.session_state.app_state.get_user_statuses()
        selected_user_status = user_statuses.get(
            UserId(st.session_state.selected_user_id)
        )
        if selected_user_status:
            status_emoji = (
                "🟢" if selected_user_status.status.value == "ONLINE" else "🔴"
            )
            st.write(f"{status_emoji} {selected_user_status.status.value}")

    # Get conversation messages
    current_user_id = UserId(st.session_state.user_id)
    selected_user_id = UserId(st.session_state.selected_user_id)

    messages = st.session_state.app_state.get_conversation_messages(
        current_user_id, selected_user_id
    )

    # Display messages
    st.subheader("Messages")

    # Create a container for messages with fixed height and scrolling
    message_container = st.container()

    with message_container:
        if not messages:
            st.info("No messages yet. Start the conversation!")
        else:
            for message in messages:
                is_sent = message.sender_user_id == current_user_id

                if is_sent:
                    # Sent message (align right)
                    col1, col2 = st.columns([1, 3])
                    with col2:
                        st.markdown(
                            f"""
                            <div style="background-color: #007bff; color: white; padding: 10px; 
                                      border-radius: 10px; margin: 5px 0; text-align: right;">
                                <strong>You:</strong> {message.content.body}<br>
                                <small>{message.created_at.strftime("%m/%d %H:%M:%S")}</small>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                else:
                    # Received message (align left)
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.markdown(
                            f"""
                            <div style="background-color: #f1f1f1; color: black; padding: 10px; 
                                      border-radius: 10px; margin: 5px 0;">
                                <strong>{st.session_state.selected_username}:</strong> {message.content.body}<br>
                                <small>{message.created_at.strftime("%m/%d %H:%M:%S")}</small>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

    # Message input form
    st.subheader("Send Message")

    with st.form("message_form"):
        message_text = st.text_area(
            "Type your message:", height=100, placeholder="Type your message here..."
        )

        col1, col2 = st.columns([3, 1])
        with col2:
            send_button = st.form_submit_button("Send 📤", type="primary")

        if send_button and message_text.strip():
            success = client_core.send_private_chat_message(
                st.session_state.selected_user_id, message_text.strip()
            )

            if success:
                st.success("Message sent!")
                # Clear the form and refresh
                time.sleep(0.5)
                st.rerun()
            else:
                st.warning(
                    "Message sending not yet implemented. Please wait for the send functionality to be added."
                )
        elif send_button and not message_text.strip():
            st.warning("Please enter a message before sending.")


def user_dashboard() -> None:
    """Display the main user dashboard after successful login."""
    st.title("Chat Client Dashboard")

    client_core = setup_client_core()

    # Check for authentication state changes
    check_authentication_state()

    # Header with user info and logout button
    col1, col2 = st.columns([3, 1])
    with col1:
        st.subheader(f"Welcome, {st.session_state.username}!")
    with col2:
        if st.button("Logout", type="secondary"):
            client_core.logout()
            st.session_state.authenticated = False
            st.session_state.username = ""
            st.session_state.user_id = ""
            st.session_state.current_conversation = None
            st.rerun()

    # Query user status immediately after login if not done yet
    if not st.session_state.get("user_status_queried", False):
        if client_core.presence_service.query_all_user_status():
            st.session_state.user_status_queried = True
            st.rerun()

    # Check for user status updates and refresh UI if needed
    check_user_status_updates()

    # Main content area
    tab1, tab2, tab3 = st.tabs(["User Info", "Online Users", "Server Status"])

    with tab1:
        st.header("User Information")

        # Display user metadata
        auth_info = (
            st.session_state.app_state.get_auth_info()
            if st.session_state.app_state
            else {}
        )

        col1, col2 = st.columns(2)
        with col1:
            st.metric("Username", st.session_state.username)
            st.metric("User ID", st.session_state.user_id)

        with col2:
            connection_status = (
                "Connected" if client_core.is_connected else "Disconnected"
            )
            st.metric("Connection Status", connection_status)

        # Additional auth info if available
        if auth_info:
            st.subheader("Authentication Details")
            for key, value in auth_info.items():
                if key not in ["username", "user_id"]:  # Already displayed above
                    st.text(f"{key.replace('_', ' ').title()}: {value}")

    with tab2:
        display_user_status_tab(client_core)

    with tab3:
        st.header("Server Information")

        col1, col2 = st.columns(2)
        with col1:
            st.metric("Server Host", st.session_state.config.server_host)
            st.metric("Server Port", st.session_state.config.server_port)

        with col2:
            tls_status = (
                "Enabled" if st.session_state.config.tls.enabled else "Disabled"
            )
            st.metric("TLS", tls_status)

            # Connection test button
            if st.button("Test Connection"):
                if client_core.is_connected:
                    st.success("✅ Connected to server")
                else:
                    st.error("❌ Not connected to server")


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


def display_user_status_tab(client_core: "ClientCore") -> None:
    """
    Display the user status tab with online/offline users.

    Args:
        client_core: The client core instance for user status operations.
    """
    st.header("User Status")

    # Refresh button to manually query user status
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        if st.button("🔄 Refresh Status", help="Query current user status from server"):
            with st.spinner("Querying user status..."):
                if client_core.presence_service.query_all_user_status():
                    st.success("Status query sent")
                    time.sleep(1)  # Brief pause to allow server response
                    st.rerun()
                else:
                    st.error("Failed to query user status")

    with col2:
        # Auto-refresh toggle
        auto_refresh = st.checkbox(
            "Auto-refresh",
            value=st.session_state.get("auto_refresh_status", False),
            help="Automatically refresh user status every 30 seconds",
        )
        st.session_state.auto_refresh_status = auto_refresh

    # Auto-refresh logic
    if auto_refresh:
        last_auto_refresh = st.session_state.get("last_auto_refresh", 0)
        current_time = time.time()

        if current_time - last_auto_refresh > 30:  # 30 seconds
            if client_core.presence_service.query_all_user_status():
                st.session_state.last_auto_refresh = current_time
                st.rerun()

    # Get current user statuses
    user_statuses = st.session_state.app_state.get_user_statuses()

    if not user_statuses:
        st.info(
            "🔍 No user status information available. Click 'Refresh Status' to query the server."
        )
        return

    # Separate users by status
    online_users = []
    offline_users = []
    unknown_users = []

    current_user_id = st.session_state.user_id

    for user_status in user_statuses.values():
        # Skip current user from the list
        if user_status.user_id == current_user_id:
            continue

        if user_status.status.value == "ONLINE":
            online_users.append(user_status)
        elif user_status.status.value == "OFFLINE":
            offline_users.append(user_status)
        else:
            unknown_users.append(user_status)

    # Sort users by username
    online_users.sort(key=lambda x: x.username.lower())
    offline_users.sort(key=lambda x: x.username.lower())
    unknown_users.sort(key=lambda x: x.username.lower())

    # Display user status summary
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("🟢 Online", len(online_users))
    with col2:
        st.metric("🔴 Offline", len(offline_users))
    with col3:
        st.metric("❓ Unknown", len(unknown_users))

    # Display user lists
    if online_users:
        st.subheader("🟢 Online Users")
        for user in online_users:
            with st.container():
                col1, col2, col3 = st.columns([2, 2, 1])
                with col1:
                    st.text(f"👤 {user.username}")
                with col2:
                    st.text(f"ID: {user.user_id}")
                with col3:
                    if user.last_seen:
                        st.text(f"🕐 {user.last_seen.strftime('%H:%M')}")
                    else:
                        st.text("🕐 Now")

    if offline_users:
        st.subheader("🔴 Offline Users")
        for user in offline_users:
            with st.container():
                col1, col2, col3 = st.columns([2, 2, 1])
                with col1:
                    st.text(f"👤 {user.username}")
                with col2:
                    st.text(f"ID: {user.user_id}")
                with col3:
                    if user.last_seen:
                        st.text(f"🕐 {user.last_seen.strftime('%m/%d %H:%M')}")
                    else:
                        st.text("🕐 Unknown")

    if unknown_users:
        st.subheader("❓ Unknown Status")
        for user in unknown_users:
            with st.container():
                col1, col2, col3 = st.columns([2, 2, 1])
                with col1:
                    st.text(f"👤 {user.username}")
                with col2:
                    st.text(f"ID: {user.user_id}")
                with col3:
                    st.text("🕐 N/A")

    # Last update timestamp
    if user_statuses:
        st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


def registration_page() -> None:
    """Display user registration page."""
    st.title("Register New Account")

    client_core = setup_client_core()
    app_state: ApplicationState = st.session_state.app_state

    # ---- Define callbacks for registration polling ----
    def is_registration_successful() -> bool:
        # Check if registration was successful by looking at registration result
        # instead of authentication status
        registration_result = app_state.get_registration_result()
        return registration_result is not None and registration_result.get(
            "success", False
        )

    def on_registration_success():
        # Registration successful - return to login page with username auto-filled
        st.session_state.registration_mode = False
        registration_result = app_state.get_registration_result()
        if registration_result:
            login_page()
            st.rerun()
        # Note: The registered username will be auto-filled in the login page
        # through get_registered_username_for_autofill()

    def on_registration_failure():
        # This callback is invoked on an error or timeout during registration.
        # The error message itself is already displayed by handle_operation_polling.
        # This can be used for any specific cleanup or logging for registration failures.
        pass

    # No need to check authentication state since we want to return to login page
    # after successful registration, not auto-login to dashboard

    # Handle ongoing registration polling if "register" operation is pending
    if st.session_state.get("operation_pending") == "register":
        if handle_operation_polling(
            check_success_func=is_registration_successful,
            get_error_func=app_state.get_last_error,
            clear_error_func=app_state.clear_error,
            on_success_callback=on_registration_success,
            on_failure_callback=on_registration_failure,
        ):
            return  # Polling logic is active or has resolved; stop rendering the rest of this page.

    # --- Display page content if not currently polling for registration ---

    # Connect to server if not connected
    if not client_core.is_connected:
        with st.spinner("Connecting to server..."):
            success = client_core.connect(
                st.session_state.config.server_host, st.session_state.config.server_port
            )
            if not success:
                st.error("Failed to connect to server")
                return

    with st.form("registration_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        confirm_password = st.text_input("Confirm Password", type="password")

        col1, col2 = st.columns(2)
        with col1:
            register_button = st.form_submit_button("Register", type="primary")
        with col2:
            back_button = st.form_submit_button("Back to Login")

        if back_button:
            st.session_state.registration_mode = False
            # If a registration operation was pending, cancel it
            if st.session_state.get("operation_pending") == "register":
                st.session_state.operation_pending = None
            st.rerun()

        if register_button:
            # Perform client-side validation
            valid_input = True
            if not username or not password:
                st.error("Username and password are required.")
                valid_input = False
            elif len(username) < 3 or len(username) > 50:  # Example length constraints
                st.error("Username must be between 3 and 50 characters.")
                valid_input = False
            elif len(password) < 6:  # Example length constraint
                st.error("Password must be at least 6 characters.")
                valid_input = False
            elif password != confirm_password:
                st.error("Passwords do not match.")
                valid_input = False

            if valid_input:
                # Attempt to initiate the registration process (non-blocking)
                # client_core.register() should start background work and update app_state.
                request_initiated = client_core.register(username, password)

                if request_initiated:
                    # Set session state to trigger polling on the next rerun
                    st.session_state.operation_pending = "register"
                    st.session_state.operation_start_time = time.time()
                    st.session_state.operation_message = "Submitting registration..."
                    st.rerun()  # Rerun the script to start the polling process
                else:
                    # Failed to even start the registration request (client-side issue)
                    st.error(
                        "Failed to initiate registration request. Please try again or check connection."
                    )


def login_page() -> None:
    """Display login page."""
    st.title("Chat Client Login")

    client_core = setup_client_core()

    app_state = st.session_state.app_state

    # ---- Define callbacks for login polling ----
    def is_login_successful() -> bool:
        # This is where check_authentication_state() plays its role indirectly.
        # check_authentication_state updates st.session_state.authenticated based on app_state.
        # So, we check st.session_state.authenticated here.
        # Ensure check_authentication_state() is called BEFORE this polling logic
        # if it's the one primarily responsible for updating st.session_state.authenticated.
        return st.session_state.get("authenticated", False)

    def on_login_success():
        # check_authentication_state() already handles displaying success and st.rerun()
        # to navigate to the dashboard. So, this callback might not need to do much extra
        # for login, IF check_authentication_state is robust.
        # If check_authentication_state doesn't show a success message, add it here:
        # st.success(f"Successfully logged in as {st.session_state.username}")
        # And if check_authentication_state doesn't rerun, do it here:
        # st.rerun()
        pass  # Assuming check_authentication_state handles the UI transition

    def on_login_failure():
        # Called on error or timeout to perform any cleanup if needed.
        # The error message is already displayed by handle_operation_polling.
        pass

    # Call check_authentication_state() early.
    # This function should read app_state, update st.session_state.authenticated,
    # and if authentication status *changes* to True, it should call st.rerun itself
    # to take the user to the dashboard.
    check_authentication_state()

    # If already authenticated by the call above, Streamlit would have re-run to the dashboard.
    # So, if we're still here, the user is not yet st.session_state.authenticated.

    # Handle ongoing login polling if "login" operation is pending
    if st.session_state.get("operation_pending") == "login":
        if handle_operation_polling(
            check_success_func=is_login_successful,
            get_error_func=app_state.get_last_error,
            clear_error_func=app_state.clear_error,
            on_success_callback=on_login_success,
            on_failure_callback=on_login_failure,
        ):
            return  # Polling logic is active or has just resolved and reran; stop rendering rest of page.

    # Display configuration info
    st.text_area(
        "Server Configuration",
        value=f"Host: {st.session_state.config.server_host}\n"
        f"Port: {st.session_state.config.server_port}\n"
        f"TLS: {st.session_state.config.tls.enabled}",
        height=100,
        disabled=True,
    )

    # Connect to server if not connected
    if not client_core.is_connected:
        # This connect call itself might benefit from polling if it's slow/unreliable
        # For now, keeping it simple as in your original code.
        with st.spinner("Connecting to server..."):
            success = client_core.connect(
                st.session_state.config.server_host, st.session_state.config.server_port
            )
            if not success:
                st.error("Failed to connect to server")
                return

    # Login form
    with st.form("login_form"):
        # Check for auto-fill username from successful registration
        registered_username = app_state.get_registered_username_for_autofill()
        if registered_username:
            # Use the registered username for auto-fill and clear it
            default_username = registered_username
        else:
            # Use the default username from config
            default_username = st.session_state.config.default_username

        username = st.text_input("Username", value=default_username)
        password = st.text_input("Password", type="password")

        col1, col2 = st.columns(2)
        with col1:
            login_button = st.form_submit_button("Login", type="primary")
        with col2:
            register_button = st.form_submit_button("Register New Account")

        if register_button:
            st.session_state.registration_mode = True
            st.rerun()

        if login_button:
            if not username or not password:
                st.error("Username and password are required.")
            else:
                # This call to client_core.login() should:
                # 1. Be NON-BLOCKING for the Streamlit main thread.
                # 2. Initiate the login process in a BACKGROUND THREAD.
                # 3. The background thread will update ApplicationState.
                # 4. Return True if initiation was successful, False otherwise.
                request_initiated = client_core.login(username, password)

                if request_initiated:
                    st.session_state.operation_pending = "login"
                    st.session_state.operation_start_time = time.time()
                    st.session_state.operation_message = "Attempting to log in..."
                    st.rerun()  # Start the polling by rerunning the script
                else:
                    # This means client_core.login() itself failed to even start the background task
                    st.error(
                        "Failed to initiate login request. Client-side issue or not connected."
                    )


def run_streamlit_ui(
    config: ClientConfig, host: str = "localhost", port: int = 8501
) -> None:
    """
    Run the Streamlit UI.

    Args:
        config: Client configuration.
        host: Host for Streamlit UI.
        port: Port for Streamlit UI.
    """

    # Note: below is a workaround to pass config to streamlit UI.
    env = os.environ.copy()
    env["CHAT_CLIENT_CONFIG"] = config.model_dump_json()

    # Build streamlit command with host and port
    cmd = [
        "streamlit",
        "run",
        "src/client/ui/web/main.py",
        "--server.address",
        host,
        "--server.port",
        str(port),
    ]

    logger.info(
        f"Starting Streamlit UI at http://{host}:{port} with config: {config.model_dump_json()}"
    )
    process = subprocess.Popen(cmd, env=env)
    process.wait()


def main_entry() -> None:
    """
    Entry point for the Streamlit chat client application.

    Parses command-line arguments, loads configuration, sets up logging,
    and starts the Streamlit interface.
    """
    try:
        args = parse_streamlit_arguments()

        # Create configs directory if it doesn't exist
        os.makedirs("configs", exist_ok=True)

        # Load configuration with any command-line overrides
        config_path = args.config_file
        config_overrides = get_config_overrides(args)

        config = load_client_config(config_path, config_overrides)

        # Set up logging
        setup_logging(
            console_level=config.log.level,
            file_level=config.log.level,
            file_path=config.log.file_path,
            enable_file=True,
        )

        logger.info(
            f"Streamlit Client starting with server target: {config.server_host}:{config.server_port}"
        )

        # Start the Streamlit interface
        run_streamlit_ui(config, args.host_ui, args.port_ui)

    except KeyboardInterrupt:
        logger.info("Streamlit Client shutdown by user (Ctrl+C)")
    except Exception as e:
        logger.error(f"Fatal error in Streamlit client: {e}", exc_info=True)
        sys.exit(1)


def main() -> None:
    """Main application entry point."""
    st.set_page_config(
        page_title="Chat Client",
        page_icon="💬",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # Initialize session state
    initialize_session_state()

    # Route based on authentication and mode
    if not st.session_state.authenticated:
        if st.session_state.registration_mode:
            registration_page()
        else:
            login_page()
    else:
        conversation_interface()


if __name__ == "__main__":
    main()
