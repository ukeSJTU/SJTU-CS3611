"""Chat interface component for Streamlit UI."""

import time
from typing import TYPE_CHECKING

import streamlit as st

from src.common.models import UserId

if TYPE_CHECKING:
    from src.client.core.client import ClientCore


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
