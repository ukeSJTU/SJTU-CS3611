import streamlit as st

from src.client.state import ApplicationState
from src.client.ui.web.components.group_card import (
    group_header_component,
    group_list_component,
    group_message_input_component,
    group_message_list_component,
)
from src.common.models import GroupId, UserId


def group_chat_page() -> None:
    """
    Display the group chat page with group list and chat interface.

    This page allows users to view and participate in group conversations.
    Users can select groups from the sidebar or create new groups.
    """
    st.title("Group Chat")

    app_state: ApplicationState = st.session_state.app_state

    # Check authentication status - redirect to login if not authenticated
    if not app_state.is_authenticated():
        st.error("Please log in first")
        return

    # Get current user information for message display and identification
    auth_info = app_state.get_auth_info()
    current_user_id = UserId(auth_info["user_id"])  # type: ignore

    # Initialize group selection state in session
    if "selected_group_id" not in st.session_state:
        st.session_state.selected_group_id = None

    # Initialize state for all groups
    if "all_groups" not in st.session_state:
        st.session_state.all_groups = []

    # Sidebar for group list
    with st.sidebar:
        # Add a refresh button for groups
        client_core = st.session_state.get("client_core")
        col1, col2 = st.columns([3, 1])
        with col1:
            st.subheader("👥 My Groups")
        with col2:
            if st.button("Refresh", key="refresh_groups"):
                if client_core:
                    # Get user's groups
                    client_core.get_groups()
                    # Get all groups
                    client_core.get_groups(get_all=True)
                    st.success("Refreshing groups...")
                    # Sleep briefly to allow time for the response
                    import time

                    time.sleep(0.5)
                    st.rerun()

        # Get user's groups and all groups
        user_groups = app_state.get_all_group_chats_data()
        user_statuses = app_state.get_user_statuses()

        def on_group_select(group_id: GroupId):
            """
            Handle group selection from the group list.

            Args:
                group_id: The ID of the selected group
            """
            st.session_state.selected_group_id = group_id
            st.rerun()

        # Display user's groups
        selected_group = group_list_component(
            groups=user_groups,
            user_statuses=user_statuses,
            on_group_select=on_group_select,
            selected_group_id=st.session_state.selected_group_id,
        )

        if selected_group:
            st.session_state.selected_group_id = selected_group

        # Display available groups (that the user is not a member of)
        st.divider()
        st.subheader("🌐 Available Groups")

        # Fetch all groups from the server if not already loaded
        if not st.session_state.all_groups and client_core:
            client_core.get_groups(get_all=True)

        # Get all user group IDs for filtering
        user_group_ids = {group.group_info.group_id for group in user_groups}

        # Display available groups (groups the user is not a member of)
        available_groups = []
        for group in st.session_state.all_groups:
            if group.group_id not in user_group_ids:
                available_groups.append(group)

        if available_groups:
            for group in available_groups:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.write(f"**{group.group_name}**")
                    if group.group_description:
                        st.write(group.group_description)
                with col2:
                    if st.button("Join", key=f"join_{group.group_id}"):
                        if client_core:
                            success = client_core.join_group(GroupId(group.group_id))
                            if success:
                                st.success(f"Joining {group.group_name}...")
                                # Sleep briefly to allow time for the response
                                import time

                                time.sleep(0.5)
                                st.rerun()
                            else:
                                st.error("Failed to join group")
        else:
            st.info("No additional groups available to join")

        # Add a button to create a new group
        st.divider()

        with st.form("create_group_form"):
            st.subheader("Create New Group")
            group_name = st.text_input("Group Name")
            group_description = st.text_area("Description (optional)")

            submit_button = st.form_submit_button("Create Group")

            if submit_button and group_name:
                client_core = st.session_state.get("client_core")
                if client_core:
                    try:
                        success = client_core.create_group(
                            name=group_name, description=group_description
                        )
                        if success:
                            st.success(f"Group '{group_name}' created successfully!")
                            st.rerun()
                        else:
                            st.error("Failed to create group, please try again")
                    except Exception as e:
                        st.error(f"Error creating group: {str(e)}")
                else:
                    st.error("Client core not initialized")

    # Main content area - display chat interface if group is selected
    if st.session_state.selected_group_id:
        group_id = st.session_state.selected_group_id
        group_data = app_state.get_group_chat_data(group_id)

        if group_data:
            # Mark the group chat as read when viewing it
            app_state.mark_group_chat_read(group_id)

            # Display group header with information
            group_header_component(
                group_data=group_data,
                user_statuses=user_statuses,
                current_user_id=current_user_id,
            )

            st.divider()

            # Message list display area with fixed height for scrolling
            messages = app_state.get_messages_for_group_chat(group_id)

            # Create scrollable message container
            message_container = st.container(height=400)
            with message_container:
                group_message_list_component(
                    messages=messages,
                    current_user_id=current_user_id,
                    user_statuses=user_statuses,
                )

            # Message input and sending functionality
            def send_message(content: str) -> None:
                """
                Send a group chat message to the current group.

                Args:
                    content: The message content to send
                """
                # Get ClientCore instance from session state
                client_core = st.session_state.get("client_core")

                if not client_core:
                    st.error("Error: Client core not initialized")
                    return

                # Check if still connected to server
                if not client_core.is_connected:
                    st.error("Error: Not connected to server, cannot send message")
                    return

                # Check if still authenticated
                if not client_core.app_state.is_authenticated():
                    st.error("Error: User not authenticated, cannot send message")
                    return

                try:
                    # Send the message through ClientCore's group chat service
                    success = client_core.send_group_chat_message(
                        group_id=group_id, message=content
                    )

                    if success:
                        # Message sending request was successfully initiated
                        st.success(
                            f"Message sent to {group_data.group_info.group_name}"
                        )
                    else:
                        # Failed to send message (network error, validation error, etc.)
                        st.error("Failed to send message, please try again")

                except Exception as e:
                    # Handle any unexpected errors during message sending
                    st.error(f"Error occurred while sending message: {str(e)}")

            # Message input component with send callback
            group_message_input_component(
                on_send_message=send_message,
                placeholder=f"Send a message to {group_data.group_info.group_name}...",
            )

            # Show members section
            with st.expander("Group Members"):
                for member in group_data.members:
                    member_status = user_statuses.get(member.user_id)
                    member_name = (
                        member_status.username if member_status else "Unknown User"
                    )
                    status_emoji = (
                        "🟢"
                        if member_status and member_status.status.value == "ONLINE"
                        else "⚪"
                    )
                    st.write(f"{status_emoji} {member_name}")

                # Add member button
                new_member = st.selectbox(
                    "Add Member",
                    options=[
                        (uid, status.username)
                        for uid, status in user_statuses.items()
                        if uid not in [m.user_id for m in group_data.members]
                    ],
                    format_func=lambda x: x[1],
                )

                if st.button("Add Member") and new_member:
                    client_core = st.session_state.get("client_core")
                    if client_core:
                        try:
                            success = client_core.add_user_to_group(
                                group_id=group_id, user_id=new_member[0]
                            )
                            if success:
                                st.success(f"Added {new_member[1]} to the group!")
                                st.rerun()
                            else:
                                st.error("Failed to add member, please try again")
                        except Exception as e:
                            st.error(f"Error adding member: {str(e)}")

        else:
            st.error("Could not find group information")

    else:
        # Default view when no group is selected - show overview statistics
        st.info("Please select a group from the sidebar or create a new one")

        # Display useful statistics about groups
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Total Groups", len(app_state.get_all_group_chats_data()))

        with col2:
            # Count total members across all groups
            total_members = sum(
                len(group.members) for group in app_state.get_all_group_chats_data()
            )
            st.metric("Total Members", total_members)

        with col3:
            # Calculate total message count across all groups
            total_messages = sum(
                len(group.messages) for group in app_state.get_all_group_chats_data()
            )
            st.metric("Total Messages", total_messages)
