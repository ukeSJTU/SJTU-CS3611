"""Conversation list component for Streamlit UI."""

import time
from typing import TYPE_CHECKING

import streamlit as st

from src.common.models import UserId

if TYPE_CHECKING:
    from src.client.core.client import ClientCore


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
