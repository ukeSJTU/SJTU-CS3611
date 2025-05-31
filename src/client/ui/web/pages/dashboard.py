"""Dashboard page for Streamlit UI (kept for reference but not used)."""

import time
from datetime import datetime
from typing import TYPE_CHECKING

import streamlit as st

from src.client.ui.web.services.state_manager import (
    check_authentication_state,
    check_user_status_updates,
    setup_client_core,
)

if TYPE_CHECKING:
    from src.client.core.client import ClientCore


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
