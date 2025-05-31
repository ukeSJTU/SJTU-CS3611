"""Conversation page for Streamlit UI."""

import streamlit as st

from src.client.ui.web.components.chat_interface import display_chat_interface
from src.client.ui.web.components.conversation_list import (
    display_conversation_selection,
)
from src.client.ui.web.services.state_manager import (
    check_authentication_state,
    check_message_updates,
    check_user_status_updates,
    setup_client_core,
)
from src.client.ui.web.utils.session import clear_auth_session_state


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
            clear_auth_session_state()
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
