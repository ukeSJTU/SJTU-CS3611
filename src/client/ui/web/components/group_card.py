from datetime import datetime
from typing import TYPE_CHECKING, Callable, Dict, List, Optional

import streamlit as st

if TYPE_CHECKING:
    from src.client.state import ApplicationState

from src.client.state import GroupChatStateData
from src.common.env import DEFAULT_USERNAME
from src.common.models import GroupChatMessage, GroupId, UserId, UserStatusInfo


def group_list_component(
    groups: List[GroupChatStateData],
    user_statuses: Dict[UserId, UserStatusInfo],
    on_group_select: Callable[[GroupId], None],
    selected_group_id: Optional[GroupId] = None,
    current_user_id: Optional[UserId] = None,
) -> Optional[GroupId]:
    """
    Display a list of group chats with preview of the last message.

    Args:
        groups: List of GroupChatStateData objects
        user_statuses: Dictionary mapping user IDs to their status
        on_group_select: Callback function for when a group is selected
        selected_group_id: Currently selected group ID
        current_user_id: ID of the current user to show role badge

    Returns:
        The ID of the selected group, if any
    """
    if not groups:
        st.info("No group chats yet")
        return None

    # Sort groups by last message timestamp (most recent first)
    sorted_groups = sorted(
        groups,
        key=lambda g: (
            g.client_metadata.last_message_timestamp or datetime.min,
            g.group_info.group_name,
        ),
        reverse=True,
    )

    clicked_group_id = None

    for group in sorted_groups:
        group_id = group.group_info.group_id
        group_name = group.group_info.group_name
        unread_count = group.client_metadata.unread_count
        last_message_preview = group.client_metadata.last_message_preview or ""

        # Get user role if current_user_id is provided
        role_badge = ""
        if current_user_id:
            for member in group.members:
                if member.user_id == current_user_id:
                    role_badge = " 👑" if member.role.value == "ADMIN" else ""
                    break

        # Limit message preview length
        if last_message_preview and len(last_message_preview) > 30:
            last_message_preview = last_message_preview[:27] + "..."

        # Style for the group card
        is_selected = selected_group_id == group_id
        bg_color = "#f0f7ff" if is_selected else "#ffffff"
        border_color = "#007bff" if is_selected else "#e0e0e0"

        # Create a container for the group card
        with st.container(border=True):
            st.markdown(
                f"""
                <div style="
                    background-color: {bg_color}; 
                    border: 1px solid {border_color}; 
                    border-radius: 5px; 
                    padding: 10px; 
                    margin-bottom: 5px;
                    cursor: pointer;
                ">
                    <div style="display: flex; justify-content: space-between;">
                        <div><strong>{group_name}{role_badge}</strong></div>
                        {"<span style='color: #ff4b4b; font-weight: bold;'>" + str(unread_count) + "</span>" if unread_count > 0 else ""}
                    </div>
                    <div style="color: #666; font-size: 0.9em; margin-top: 5px;">{last_message_preview}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # Invisible button to make the whole card clickable
            if st.button(
                "Select",
                key=f"group_{group_id}",
                use_container_width=True,
                help=f"Select group {group_name}",
            ):
                clicked_group_id = group_id

    # If a group was clicked, call the selection callback
    if clicked_group_id:
        on_group_select(clicked_group_id)

    return clicked_group_id


def group_header_component(
    group_data: GroupChatStateData,
    user_statuses: Dict[UserId, UserStatusInfo],
    current_user_id: UserId,
    app_state: Optional["ApplicationState"] = None,
) -> None:
    """
    Display a header for a group chat with group information.

    Args:
        group_data: The GroupChatStateData for the group
        user_statuses: Dictionary mapping user IDs to their status
        current_user_id: ID of the current user
        app_state: Application state instance for role checks
    """
    group_name = group_data.group_info.group_name
    group_description = group_data.group_info.group_description or ""
    member_count = len(group_data.members)

    # Get creator information
    creator_id = group_data.group_info.creator_user_id
    creator_status = user_statuses.get(creator_id)
    creator_name = creator_status.username if creator_status else "Unknown User"

    # Get current user's role in the group
    user_role = "Member"
    is_admin = False

    if app_state:
        # Use app_state method if available
        role = app_state.get_user_role_in_group(
            group_data.group_info.group_id, current_user_id
        )
        if role:
            user_role = "Admin" if role.value == "ADMIN" else "Member"
            is_admin = role.value == "ADMIN"
    else:
        # Fallback to direct check
        for member in group_data.members:
            if member.user_id == current_user_id:
                user_role = "Admin" if member.role.value == "ADMIN" else "Member"
                is_admin = member.role.value == "ADMIN"
                break

    # Display header with group information
    col1, col2 = st.columns([3, 1])
    with col1:
        st.markdown(f"## {group_name}")
        if group_description:
            st.markdown(f"*{group_description}*")

        st.markdown(
            f"Created by: {creator_name} • {member_count} members • Your role: {user_role}"
        )

    with col2:
        # Display group actions (could add more functionality later)
        st.markdown(
            "<div style='text-align: right;'>Group Actions</div>",
            unsafe_allow_html=True,
        )

        # Admin options
        if is_admin:
            with st.expander("Admin Options"):
                # Edit group name
                with st.form("edit_group_form"):
                    new_name = st.text_input("Group Name", value=group_name)
                    new_description = st.text_area(
                        "Description", value=group_description or ""
                    )

                    if st.form_submit_button("Update Group"):
                        if st.session_state.get("client_core"):
                            try:
                                success = (
                                    st.session_state.client_core.update_group_info(
                                        group_id=group_data.group_info.group_id,
                                        group_name=new_name,
                                        group_description=new_description,
                                    )
                                )
                                if success:
                                    st.success("Group information updated!")
                                    st.rerun()
                                else:
                                    st.error("Failed to update group information")
                            except Exception as e:
                                st.error(f"Error updating group: {str(e)}")

        # Leave group button
        if st.button("Leave Group", key="leave_group_btn"):
            if st.session_state.get("client_core"):
                try:
                    success = st.session_state.client_core.leave_group(
                        group_id=group_data.group_info.group_id
                    )
                    if success:
                        st.success(f"Left group {group_name}")
                        # Clear selected group
                        st.session_state.selected_group_id = None
                        st.rerun()
                    else:
                        st.error("Failed to leave group")
                except Exception as e:
                    st.error(f"Error leaving group: {str(e)}")


def group_message_list_component(
    messages: List[GroupChatMessage],
    current_user_id: UserId,
    user_statuses: Dict[UserId, UserStatusInfo],
) -> None:
    """
    Display a list of group chat messages.

    Args:
        messages: List of GroupChatMessage objects to display
        current_user_id: ID of the current user
        user_statuses: Dictionary mapping user IDs to their status info
    """
    if not messages:
        st.info("No messages in this group chat yet. Be the first to say something!")
        return

    # Sort messages by timestamp (oldest first for display)
    sorted_messages = sorted(messages, key=lambda m: m.created_at)

    for message in sorted_messages:
        is_current_user = message.sender_user_id == current_user_id
        sender_status = user_statuses.get(message.sender_user_id)
        sender_username = sender_status.username if sender_status else DEFAULT_USERNAME

        # Format timestamp in a more readable way
        timestamp = message.created_at.strftime("%I:%M %p")

        # Different styling for current user's messages vs others
        if is_current_user:
            with st.container():
                # Right-aligned for current user's messages
                st.markdown(
                    f"""
                    <div style="display: flex; justify-content: flex-end; margin-bottom: 12px;">
                        <div style="max-width: 80%; background-color: #dcf8c6; padding: 8px 12px; border-radius: 15px;">
                            <div style="color: #343a40; word-wrap: break-word;">{message.content}</div>
                            <div style="color: #6c757d; font-size: 0.7em; text-align: right;">{timestamp}</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            with st.container():
                # Left-aligned for other users' messages with username
                st.markdown(
                    f"""
                    <div style="display: flex; justify-content: flex-start; margin-bottom: 12px;">
                        <div style="max-width: 80%; background-color: #f1f0f0; padding: 8px 12px; border-radius: 15px;">
                            <div style="color: #007bff; font-weight: bold; margin-bottom: 2px;">{sender_username}</div>
                            <div style="color: #343a40; word-wrap: break-word;">{message.content}</div>
                            <div style="color: #6c757d; font-size: 0.7em; text-align: right;">{timestamp}</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def group_message_input_component(
    on_send_message: Callable[[str], None],
    placeholder: str = "Type a message...",
) -> None:
    """
    Display an input field for typing and sending group chat messages.

    Args:
        on_send_message: Callback function for when a message is sent
        placeholder: Placeholder text for the input field
    """
    with st.container():
        col1, col2 = st.columns([5, 1])

        with col1:
            # Create a key for the text input to clear it after sending
            if "group_message_input" not in st.session_state:
                st.session_state.group_message_input = ""

            message = st.text_input(
                "Message",
                value=st.session_state.group_message_input,
                placeholder=placeholder,
                label_visibility="collapsed",
                key="group_message_text",
            )

        with col2:
            # Send button
            if st.button("Send", use_container_width=True, key="group_send_button"):
                if message and message.strip():
                    # Call the provided callback with the message content
                    on_send_message(message.strip())
                    # Clear the input field after sending
                    st.session_state.group_message_input = ""
                    st.rerun()
                else:
                    st.warning("Please enter a message to send", icon="⚠️")
