from datetime import UTC, datetime
from typing import Callable, Dict, List, Optional

import streamlit as st

from src.client.state import ConversationMetadata, PrivateChatID
from src.client.ui.web.components.user_card import render_user_status_indicator
from src.common.models import PrivateChatMessage, UserId, UserStatusInfo


def format_message_time(timestamp: datetime) -> str:
    """Format message timestamp"""
    now = datetime.now(UTC)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)
    diff = now - timestamp

    if diff.days > 0:
        return timestamp.strftime("%m/%d")
    elif diff.seconds > 3600:
        return timestamp.strftime("%H:%M")
    else:
        minutes = diff.seconds // 60
        return f"{minutes} min ago" if minutes > 0 else "just now"


def truncate_message(content: str, max_length: int = 30) -> str:
    """Truncate message content"""
    if len(content) <= max_length:
        return content
    return content[:max_length] + "..."


def conversation_list_component(
    conversations: List[ConversationMetadata],
    user_statuses: Dict[UserId, UserStatusInfo],
    on_conversation_select: Optional[Callable[[PrivateChatID], None]] = None,
    selected_conversation_id: Optional[PrivateChatID] = None,
) -> Optional[PrivateChatID]:
    """
    Conversation list component

    Args:
        conversations: List of conversation metadata
        user_statuses: Dictionary of user statuses
        on_conversation_select: Callback function for conversation selection
        selected_conversation_id: Currently selected conversation ID

    Returns:
        Selected conversation ID
    """
    if not conversations:
        st.info("No conversations yet")
        return None

    # Sort by last message time
    sorted_conversations = sorted(
        conversations,
        key=lambda c: c.last_message_timestamp or datetime.min,
        reverse=True,
    )

    selected_conversation = None

    for conv in sorted_conversations:
        # Get peer information
        peer_info = user_statuses.get(conv.peer_user_id)
        peer_name = peer_info.username if peer_info else f"User {conv.peer_user_id}"

        # Create conversation container
        with st.container():
            # Check if selected
            is_selected = selected_conversation_id == conv.conversation_id

            # Create conversation button
            button_label = f"💬 {peer_name}"
            if conv.unread_message_count > 0:
                button_label += f" ({conv.unread_message_count})"

            button_type = "primary" if is_selected else "secondary"

            if st.button(
                button_label,
                key=f"conv_{conv.conversation_id}",
                type=button_type,
                use_container_width=True,
            ):
                selected_conversation = conv.conversation_id
                if on_conversation_select:
                    on_conversation_select(conv.conversation_id)

            # Show last message preview
            if conv.last_message:
                col1, col2 = st.columns([3, 1])

                with col1:
                    preview = truncate_message(conv.last_message.content.body)
                    st.caption(preview)

                with col2:
                    if conv.last_message_timestamp:
                        time_str = format_message_time(conv.last_message_timestamp)
                        st.caption(time_str)

            # Divider
            st.divider()

    return selected_conversation


def conversation_header_component(
    conversation_metadata: ConversationMetadata,
    user_statuses: Dict[UserId, UserStatusInfo],
) -> None:
    """
    Conversation header component

    Args:
        conversation_metadata: Conversation metadata
        user_statuses: Dictionary of user statuses
    """
    peer_info = user_statuses.get(conversation_metadata.peer_user_id)
    peer_name = (
        peer_info.username
        if peer_info
        else f"User {conversation_metadata.peer_user_id}"
    )

    col1, col2, col3 = st.columns([2, 1, 1])

    with col1:
        st.subheader(f"💬 {peer_name}")

    with col2:
        if peer_info:
            status_indicator = render_user_status_indicator(peer_info.status)
            st.write(f"{status_indicator} {peer_info.status.value}")

    with col3:
        # Conversation type indicator
        type_indicator = (
            "🔒" if conversation_metadata.conversation_type == "e2ee" else "📝"
        )
        type_text = (
            "End-to-End Encrypted"
            if conversation_metadata.conversation_type == "e2ee"
            else "Plaintext"
        )
        st.write(f"{type_indicator} {type_text}")


def message_list_component(
    messages: List[PrivateChatMessage],
    current_user_id: UserId,
    user_statuses: Dict[UserId, UserStatusInfo],
) -> None:
    """
    Message list component

    Args:
        messages: List of messages
        current_user_id: Current user ID
        user_statuses: Dictionary of user statuses
    """
    if not messages:
        st.info("No messages yet")
        return

    # Sort messages by timestamp (oldest first for display)
    sorted_messages = sorted(messages, key=lambda m: m.created_at)

    # Create message container
    message_container = st.container()

    with message_container:
        for message in sorted_messages:
            is_sent = message.sender_user_id == current_user_id

            # Get sender information
            sender_info = user_statuses.get(message.sender_user_id)
            sender_name = (
                sender_info.username
                if sender_info
                else f"User {message.sender_user_id}"
            )

            # Create message bubble
            if is_sent:
                # Sent message - right aligned
                col1, col2 = st.columns([1, 2])
                with col2:
                    with st.container():
                        st.markdown(
                            f"""
                            <div style="
                                background-color: #007bff;
                                color: white;
                                padding: 10px;
                                border-radius: 10px;
                                margin: 5px 0;
                                text-align: right;
                            ">
                                {message.content.body}
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        st.caption(f"You • {format_message_time(message.created_at)}")
            else:
                # Received message - left aligned
                col1, col2 = st.columns([2, 1])
                with col1:
                    with st.container():
                        st.markdown(
                            f"""
                            <div style="
                                background-color: #f1f3f4;
                                color: black;
                                padding: 10px;
                                border-radius: 10px;
                                margin: 5px 0;
                            ">
                                {message.content.body}
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        st.caption(
                            f"{sender_name} • {format_message_time(message.created_at)}"
                        )


def message_input_component(
    on_send_message: Callable[[str], None], placeholder: str = "Type a message..."
) -> None:
    """
    Message input component

    Args:
        on_send_message: Callback function for sending messages
        placeholder: Input placeholder text
    """
    with st.form("private_chat_message_form", clear_on_submit=True):
        col1, col2 = st.columns([4, 1])

        with col1:
            message_text = st.text_input(
                "Message",
                placeholder=placeholder,
                label_visibility="collapsed",
            )

        with col2:
            submit_button = st.form_submit_button("Send", use_container_width=True)

        if submit_button and message_text and message_text.strip():
            # Call the send message callback
            on_send_message(message_text.strip())
