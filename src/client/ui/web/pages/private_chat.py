import streamlit as st

from src.client.state import ApplicationState, ConversationId, ConversationMetadata
from src.client.ui.web.components.conversation_card import (
    conversation_header_component,
    conversation_list_component,
    message_input_component,
    message_list_component,
)
from src.client.ui.web.components.user_card import user_list_component
from src.common.env import DEFAULT_USERNAME
from src.common.models import UserId


def private_chat_page() -> None:
    """
    Display the private chat page with conversation list, user list, and chat interface.

    This page allows users to view and participate in private conversations with other users.
    Users can select conversations from the sidebar or start new conversations by selecting users.
    """
    st.title("Private Chat")

    app_state: ApplicationState = st.session_state.app_state

    # Check authentication status - redirect to login if not authenticated
    if not app_state.is_authenticated():
        st.error("Please log in first")
        return

    # Get current user information for message display and identification
    auth_info = app_state.get_auth_info()
    current_user_id = UserId(auth_info["user_id"])  # type: ignore

    # Initialize conversation selection state in session
    if "selected_conversation_id" not in st.session_state:
        st.session_state.selected_conversation_id = None
    if "selected_user_id" not in st.session_state:
        st.session_state.selected_user_id = None

    # Sidebar for conversation and user lists
    with st.sidebar:
        # Conversation list section
        st.subheader("💬 Conversations")
        conversations = app_state.get_conversations_list()
        user_statuses = app_state.get_user_statuses()

        def on_conversation_select(conversation_id: ConversationId):
            """
            Handle conversation selection from the conversation list.

            Args:
                conversation_id: The ID of the selected conversation
            """
            st.session_state.selected_conversation_id = conversation_id
            st.session_state.selected_user_id = (
                None  # Clear user selection when selecting conversation
            )
            st.rerun()

        selected_conv = conversation_list_component(
            conversations=conversations,
            user_statuses=user_statuses,
            on_conversation_select=on_conversation_select,
            selected_conversation_id=st.session_state.selected_conversation_id,
        )

        if selected_conv:
            st.session_state.selected_conversation_id = selected_conv

        st.divider()

        # User list section for starting new conversations
        st.subheader("👥 Users")

        def on_user_select(user_id: UserId):
            """
            Handle user selection to create or select a conversation with that user.

            Args:
                user_id: The ID of the selected user
            """
            # Create or select conversation with the selected user
            conversation_id = app_state.get_conversation_id(user_id)
            st.session_state.selected_conversation_id = conversation_id
            st.session_state.selected_user_id = user_id
            st.rerun()

        selected_user = user_list_component(
            user_statuses=user_statuses,
            on_user_select=on_user_select,
            selected_user_id=st.session_state.selected_user_id,
        )

        if selected_user:
            st.session_state.selected_user_id = selected_user

    # Main content area - display chat interface if conversation is selected
    if st.session_state.selected_conversation_id:
        conversation_id = st.session_state.selected_conversation_id

        # Get conversation metadata to display conversation information
        conversations_list = app_state.get_conversations_list()
        conversation_metadata = None
        for conv in conversations_list:
            if conv.conversation_id == conversation_id:
                conversation_metadata = conv
                break

        # If conversation metadata doesn't exist, create it for new conversations
        if not conversation_metadata:
            # This happens when starting a new conversation with a user
            if st.session_state.selected_user_id:
                peer_user_id = st.session_state.selected_user_id
                # Create new conversation metadata
                conversation_metadata = ConversationMetadata(
                    conversation_id=conversation_id,
                    peer_user_id=peer_user_id,
                    last_message=None,
                    last_message_timestamp=None,
                    unread_message_count=0,
                    conversation_type="plaintext",
                )
                # Note: The metadata will be properly stored in app_state when the first message is sent
                peer_user_status = user_statuses.get(peer_user_id)
                peer_username = (
                    peer_user_status.username if peer_user_status else DEFAULT_USERNAME
                )
                st.info(f"Starting new conversation with {peer_username}")

        if conversation_metadata:
            # Display conversation header with peer user information
            conversation_header_component(
                conversation_metadata=conversation_metadata, user_statuses=user_statuses
            )

            st.divider()

            # Message list display area with fixed height for scrolling
            messages = app_state.get_messages_for_conversation(conversation_id)

            # Create scrollable message container
            message_container = st.container(height=400)
            with message_container:
                message_list_component(
                    messages=messages,
                    current_user_id=current_user_id,
                    user_statuses=user_statuses,
                )

            # Message input and sending functionality
            def send_message(content: str) -> None:
                """
                Send a private chat message to the peer user in the current conversation.

                This function accesses the ClientCore from session state and uses its
                send_private_chat_message method to send the message through the network layer.
                Provides user feedback on success or failure.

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
                    # Send the message through ClientCore's private chat service
                    success = client_core.send_private_chat_message(
                        recipient_id=conversation_metadata.peer_user_id, message=content
                    )

                    if success:
                        # Message sending request was successfully initiated
                        peer_user_status = user_statuses.get(
                            conversation_metadata.peer_user_id
                        )
                        peer_username = (
                            peer_user_status.username
                            if peer_user_status
                            else DEFAULT_USERNAME
                        )
                        st.success(f"Message sent to {peer_username}")
                        # Note: The actual message will appear in the conversation when:
                        # 1. It's added to app_state by the private chat service (optimistic UI)
                        # 2. Server acknowledges the message (confirmation)
                        # 3. UI updates through the notification system
                    else:
                        # Failed to send message (network error, validation error, etc.)
                        st.error("Failed to send message, please try again")

                except Exception as e:
                    # Handle any unexpected errors during message sending
                    st.error(f"Error occurred while sending message: {str(e)}")

            # Message input component with send callback
            peer_user_status = user_statuses.get(conversation_metadata.peer_user_id)
            peer_username = (
                peer_user_status.username if peer_user_status else DEFAULT_USERNAME
            )
            message_input_component(
                on_send_message=send_message,
                placeholder=f"Send a message to {peer_username}...",
            )

        else:
            st.error("Could not create or find conversation information")

    else:
        # Default view when no conversation is selected - show overview statistics
        st.info(
            "Please select a conversation from the sidebar or click on a user to start chatting"
        )

        # Display useful statistics about the user's chat activity
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Total Conversations", len(conversations))

        with col2:
            # Count online users for quick reference
            online_users = sum(
                1 for user in user_statuses.values() if user.status.value == "ONLINE"
            )
            st.metric("Online Users", online_users)

        with col3:
            # Calculate total message count across all conversations
            total_messages = sum(
                len(app_state.get_messages_for_conversation(conv.conversation_id))
                for conv in conversations
            )
            st.metric("Total Messages", total_messages)
