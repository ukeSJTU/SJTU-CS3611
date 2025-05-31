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
    col1, col2, col3 = st.columns([1, 4, 1])

    with col1:
        if st.button("← Back", help="Return to conversation list"):
            st.session_state.view_mode = "conversations"
            st.rerun()

    with col2:
        # Show user status
        user_statuses = st.session_state.app_state.get_user_statuses()
        selected_user_status = user_statuses.get(
            UserId(st.session_state.selected_user_id)
        )
        if selected_user_status:
            status_emoji = (
                "🟢" if selected_user_status.status.value == "ONLINE" else "🔴"
            )
            st.markdown(f"### {status_emoji} {st.session_state.selected_username}")
            st.caption(f"Status: {selected_user_status.status.value}")
        else:
            st.markdown(f"### 💬 {st.session_state.selected_username}")

    # Get conversation messages
    current_user_id = UserId(st.session_state.user_id)
    selected_user_id = UserId(st.session_state.selected_user_id)

    messages = st.session_state.app_state.get_conversation_messages(
        current_user_id, selected_user_id
    )

    # Create CSS for chat styling
    st.markdown(
        """
        <style>
        .chat-container {
            height: 400px;
            overflow-y: auto;
            padding: 20px;
            border: 1px solid #e0e0e0;
            border-radius: 10px;
            background-color: #f8f9fa;
            margin-bottom: 20px;
        }
        
        .message-bubble {
            margin: 10px 0;
            padding: 12px 16px;
            border-radius: 18px;
            max-width: 70%;
            word-wrap: break-word;
            position: relative;
        }
        
        .message-sent {
            background-color: #007bff;
            color: white;
            margin-left: auto;
            margin-right: 0;
            text-align: right;
        }
        
        .message-received {
            background-color: #ffffff;
            color: #333333;
            margin-left: 0;
            margin-right: auto;
            border: 1px solid #e0e0e0;
        }
        
        .message-time {
            font-size: 0.75em;
            opacity: 0.7;
            margin-top: 5px;
        }
        
        .message-sender {
            font-size: 0.8em;
            font-weight: bold;
            margin-bottom: 3px;
        }
        
        .no-messages {
            text-align: center;
            color: #666;
            font-style: italic;
            margin-top: 100px;
        }
        </style>
    """,
        unsafe_allow_html=True,
    )

    # Display messages in a chat container
    st.markdown("---")

    if not messages:
        st.markdown(
            '<div class="chat-container"><div class="no-messages">No messages yet. Start the conversation! 💬</div></div>',
            unsafe_allow_html=True,
        )
    else:
        # Build the chat HTML
        chat_html = '<div class="chat-container">'

        # Sort messages by creation time (chronological order)
        sorted_messages = sorted(messages, key=lambda x: x.created_at)

        for message in sorted_messages:
            is_sent = message.sender_user_id == current_user_id

            if is_sent:
                # User's message (right side)
                chat_html += f"""
                <div class="message-bubble message-sent">
                    <div class="message-sender">You</div>
                    <div>{message.content.body}</div>
                    <div class="message-time">{message.created_at.strftime("%m/%d %H:%M")}</div>
                </div>
                """
            else:
                # Peer's message (left side)
                chat_html += f"""
                <div class="message-bubble message-received">
                    <div class="message-sender">{st.session_state.selected_username}</div>
                    <div>{message.content.body}</div>
                    <div class="message-time">{message.created_at.strftime("%m/%d %H:%M")}</div>
                </div>
                """

        chat_html += "</div>"

        # Display the chat
        st.markdown(chat_html, unsafe_allow_html=True)

    # Message input form at the bottom
    st.markdown("### Send Message")

    with st.form("message_form", clear_on_submit=True):
        # Use columns for better layout
        col1, col2 = st.columns([4, 1])

        with col1:
            message_text = st.text_input(
                "Type your message:",
                placeholder="Type your message here...",
                label_visibility="collapsed",
            )

        with col2:
            send_button = st.form_submit_button(
                "Send 📤", type="primary", use_container_width=True
            )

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

    # Auto-refresh for new messages
    if st.button("🔄 Refresh Messages", help="Check for new messages"):
        st.rerun()
