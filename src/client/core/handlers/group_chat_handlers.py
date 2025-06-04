"""
Group chat handlers.

This module contains handlers for group chat-related operations.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Union

from src.common.logger import logger
from src.common.models import (
    Group,
    GroupChatMessage,
    GroupChatMessageStatus,
    GroupId,
    GroupMember,
    GroupUserRole,
    UserId,
)
from src.utils.protocol.messages import (
    AddUserToGroupResponseMessage,
    CreateGroupResponseMessage,
    GetGroupsResponseMessage,
    GroupChatMessageRecallNotificationMessage,
    GroupInfoUpdatedNotificationMessage,
    JoinGroupResponseMessage,
    LeaveGroupResponseMessage,
    ReceiveGroupChatMessageNotificationMessage,
    RemoveUserFromGroupResponseMessage,
    SendGroupChatMessageAckMessage,
    UpdateGroupInfoResponseMessage,
    UserAddedToGroupNotificationMessage,
    UserJoinedGroupNotificationMessage,
    UserLeftGroupNotificationMessage,
    UserRemovedFromGroupNotificationMessage,
)
from src.utils.protocol.payloads import (
    AddUserToGroupResponsePayload,
    CreateGroupResponsePayload,
    GetGroupsResponsePayload,
    GroupChatMessageRecallNotificationPayload,
    GroupInfo,
    GroupInfoUpdatedNotificationPayload,
    JoinGroupResponsePayload,
    LeaveGroupResponsePayload,
    ReceiveGroupChatMessageNotificationPayload,
    RemoveUserFromGroupResponsePayload,
    SendGroupChatMessageAckPayload,
    UpdateGroupInfoResponsePayload,
    UserAddedToGroupNotificationPayload,
    UserJoinedGroupNotificationPayload,
    UserLeftGroupNotificationPayload,
    UserRemovedFromGroupNotificationPayload,
)

if TYPE_CHECKING:
    from ...state import ApplicationState


# Helper function to ensure we have a valid datetime object
def ensure_datetime(timestamp: Union[str, datetime]) -> datetime:
    """
    Convert string timestamp to datetime if needed.

    Args:
        timestamp: String timestamp or datetime object

    Returns:
        datetime: Valid datetime object
    """
    if isinstance(timestamp, str):
        # Convert string to datetime
        # Assuming ISO format from server
        try:
            return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError:
            # Fallback to current time if conversion fails
            logger.warning(
                f"Failed to convert timestamp {timestamp} to datetime, using current time"
            )
            return datetime.now(UTC)
    return timestamp


class GroupChatHandler:
    """Handler for group chat-related operations."""

    def __init__(self, app_state: "ApplicationState") -> None:
        """
        Initialize the GroupChatHandler.

        Args:
            app_state: Application state instance.
        """
        self.app_state = app_state

    def handle_create_group_response(self, message: CreateGroupResponseMessage) -> None:
        """
        Process group creation response.

        Args:
            message: The create group response message.
        """
        payload: CreateGroupResponsePayload = message.payload

        if payload.success and payload.group_id and payload.group_name:
            logger.info(
                f"Successfully created group: {payload.group_name} (ID: {payload.group_id})"
            )

            # Create a Group object
            group = Group(
                group_id=GroupId(payload.group_id),
                group_name=payload.group_name,
                group_description=payload.group_description,
                creator_user_id=self._get_current_user_id(),
                created_at=ensure_datetime(message.timestamp),
            )

            # Add the group to the application state
            self.app_state.add_or_update_group(group)

            logger.debug(f"Added new group to application state: {group.group_id}")
        else:
            logger.error(f"Failed to create group: {payload.message}")
            # Optionally set an error in the application state
            self.app_state.set_error(400, f"Failed to create group: {payload.message}")

    def handle_update_group_info_response(
        self, message: UpdateGroupInfoResponseMessage
    ) -> None:
        """
        Process group info update response.

        Args:
            message: The update group info response message.
        """
        payload: UpdateGroupInfoResponsePayload = message.payload

        if payload.success and payload.group_id:
            logger.info(
                f"Successfully updated group {payload.group_id}: {payload.group_name}"
            )

            # Get the existing group from state if available
            group_data = self.app_state.get_group_chat_data(GroupId(payload.group_id))

            if group_data:
                # Update group info
                updated_group = Group(
                    group_id=GroupId(payload.group_id),
                    # Use existing name if new one not provided
                    group_name=payload.group_name
                    if payload.group_name is not None
                    else group_data.group_info.group_name,
                    group_description=payload.group_description
                    or group_data.group_info.group_description,
                    creator_user_id=group_data.group_info.creator_user_id,
                    created_at=group_data.group_info.created_at,
                )

                # Update in application state
                self.app_state.add_or_update_group(updated_group, group_data.members)

                logger.debug(
                    f"Updated group in application state: {updated_group.group_id}"
                )
            else:
                logger.warning(f"Received update for unknown group: {payload.group_id}")
        else:
            logger.error(f"Failed to update group: {payload.message}")
            # Optionally set an error in the application state
            self.app_state.set_error(400, f"Failed to update group: {payload.message}")

    def handle_group_info_updated_notification(
        self, message: GroupInfoUpdatedNotificationMessage
    ) -> None:
        """
        Process notification about group info updates.

        Args:
            message: The group info updated notification message.
        """
        payload: GroupInfoUpdatedNotificationPayload = message.payload

        group_id = GroupId(payload.group_id)
        group_data = self.app_state.get_group_chat_data(group_id)

        if group_data:
            # Update group info with new values
            updated_group = Group(
                group_id=group_id,
                # Use existing name if new one not provided
                group_name=payload.new_group_name
                if payload.new_group_name is not None
                else group_data.group_info.group_name,
                group_description=payload.new_group_description
                or group_data.group_info.group_description,
                creator_user_id=group_data.group_info.creator_user_id,
                created_at=group_data.group_info.created_at,
            )

            # Update in application state
            self.app_state.add_or_update_group(updated_group, group_data.members)

            logger.info(
                f"Group {group_id} updated by {payload.updated_by_username} "
                f"(ID: {payload.updated_by_user_id})"
            )
        else:
            logger.warning(
                f"Received update notification for unknown group: {group_id}"
            )

    def handle_join_group_response(self, message: JoinGroupResponseMessage) -> None:
        """
        Process join group response.

        Args:
            message: The join group response message.
        """
        payload: JoinGroupResponsePayload = message.payload

        if payload.success and payload.group_id and payload.group_name:
            logger.info(
                f"Successfully joined group: {payload.group_name} (ID: {payload.group_id})"
            )

            # Check if we already have this group in state
            group_id = GroupId(payload.group_id)
            existing_group_data = self.app_state.get_group_chat_data(group_id)

            if not existing_group_data:
                # Create a basic Group object from the join response
                group = Group(
                    group_id=group_id,
                    group_name=payload.group_name,
                    group_description=None,  # We might not have this info from the join response
                    creator_user_id=UserId(
                        "unknown"
                    ),  # Will be updated when we get more group info
                    created_at=ensure_datetime(message.timestamp),
                )

                # Add the current user as a member
                current_user_id = self._get_current_user_id()
                members = [
                    GroupMember(
                        group_id=group_id,
                        user_id=current_user_id,
                        joined_at=ensure_datetime(message.timestamp),
                        role=GroupUserRole.MEMBER,  # Default role when joining a group
                    )
                ]

                # Add the group to the application state
                self.app_state.add_or_update_group(group, members)

                logger.debug(f"Added joined group to application state: {group_id}")
            else:
                logger.debug(
                    f"Already have group {group_id} in state, not updating from join response"
                )
        else:
            logger.error(f"Failed to join group: {payload.message}")
            # Optionally set an error in the application state
            self.app_state.set_error(400, f"Failed to join group: {payload.message}")

    def handle_user_joined_group_notification(
        self, message: UserJoinedGroupNotificationMessage
    ) -> None:
        """
        Process notification about a user joining a group.

        Args:
            message: The user joined group notification message.
        """
        payload: UserJoinedGroupNotificationPayload = message.payload

        group_id = GroupId(payload.group_id)
        group_data = self.app_state.get_group_chat_data(group_id)

        if group_data:
            # Check if the user is already in the members list
            if not any(
                m.user_id == UserId(payload.joined_user_id) for m in group_data.members
            ):
                # Create a new member entry
                new_member = GroupMember(
                    group_id=group_id,
                    user_id=UserId(payload.joined_user_id),
                    joined_at=ensure_datetime(message.timestamp),
                    role=GroupUserRole.MEMBER,  # Default role for joining users
                )

                # Add to the members list
                updated_members = list(group_data.members)
                updated_members.append(new_member)

                # Update the group in application state
                self.app_state.add_or_update_group(
                    group_data.group_info, updated_members
                )

                logger.info(
                    f"User {payload.joined_username} (ID: {payload.joined_user_id}) "
                    f"joined group {group_id}"
                )
            else:
                logger.debug(
                    f"User {payload.joined_user_id} already in members list for group {group_id}"
                )
        else:
            logger.warning(f"Received join notification for unknown group: {group_id}")

    def handle_leave_group_response(self, message: LeaveGroupResponseMessage) -> None:
        """
        Process leave group response.

        Args:
            message: The leave group response message.
        """
        payload: LeaveGroupResponsePayload = message.payload

        if payload.success and payload.group_id:
            logger.info(f"Successfully left group: {payload.group_id}")

            # Remove the group from application state
            # TODO: Decide whether to completely remove or just mark as inactive
            # For now, we'll just log the success but keep the group data

            logger.debug(f"Left group {payload.group_id}, group data remains in state")
        else:
            logger.error(f"Failed to leave group: {payload.message}")
            # Optionally set an error in the application state
            self.app_state.set_error(400, f"Failed to leave group: {payload.message}")

    def handle_user_left_group_notification(
        self, message: UserLeftGroupNotificationMessage
    ) -> None:
        """
        Process notification about a user leaving a group.

        Args:
            message: The user left group notification message.
        """
        payload: UserLeftGroupNotificationPayload = message.payload

        group_id = GroupId(payload.group_id)
        group_data = self.app_state.get_group_chat_data(group_id)

        if group_data:
            # Remove the user from the members list
            updated_members = [
                m
                for m in group_data.members
                if m.user_id != UserId(payload.left_user_id)
            ]

            # Update the group in application state
            self.app_state.add_or_update_group(group_data.group_info, updated_members)

            logger.info(
                f"User {payload.left_username} (ID: {payload.left_user_id}) "
                f"left group {group_id}"
            )
        else:
            logger.warning(f"Received leave notification for unknown group: {group_id}")

    def handle_get_groups_response(self, message: GetGroupsResponseMessage) -> None:
        """
        Process response with groups list (either user's groups or all groups).

        Args:
            message: The get groups response message.
        """
        payload: GetGroupsResponsePayload = message.payload

        if payload.success:
            logger.info(f"Received list of {len(payload.groups)} groups")

            # Check if this is a response for all groups or user's groups
            # User's groups have either unread_count or total_message_count attribute set

            all_groups = []  # refer to the available groups that user can see and join

            for group_info in payload.groups:
                # First check if the user is already a member of the group
                group_id = GroupId(group_info.group_id)
                is_already_member = self.app_state.is_user_member_of_group(
                    group_id, self._get_current_user_id()
                )

                if group_info.user_role is None and not is_already_member:
                    # If the user is not a member of the group, add it to the all_groups list
                    logger.debug(
                        f"User {self._get_current_user_id()} is not a member of group: {group_info.group_id}. Add to all_groups"
                    )
                    all_groups.append(group_info)
                else:
                    # If user is a member of the group, process the group info
                    logger.debug(
                        f"User {self._get_current_user_id()} is a member of group: {group_info.group_id}. Process group info"
                    )
                    self._process_group_info(group_info, message.timestamp)

            if len(all_groups) > 0:
                # Process all groups - store them for UI display
                all_groups = [
                    {
                        "group_id": group.group_id,
                        "group_name": group.group_name,
                        "group_description": group.group_description,
                        "last_message_snippet": group.last_message_snippet
                        if hasattr(group, "last_message_snippet")
                        else "",
                    }
                    for group in all_groups
                ]
                self.app_state.update_all_available_groups(all_groups)
                logger.debug("Updated application state with all available groups list")
        else:
            logger.error("Failed to get groups list")
            # Set an error in the application state
            self.app_state.set_error(400, "Failed to get groups list")

    def handle_group_chat_message_sent_ack(
        self, message: SendGroupChatMessageAckMessage
    ) -> None:
        """
        Process group message sent acknowledgment.

        Args:
            message: The message sent acknowledgment.
        """
        payload: SendGroupChatMessageAckPayload = message.payload
        logger.debug(f"Received group message sent ack: {payload.server_message_id}")

        if payload.client_message_id and payload.server_message_id:
            updated_message = self.app_state.confirm_sent_group_message(
                client_message_id=payload.client_message_id,
                server_message_id=payload.server_message_id,
                message_timestamp=payload.message_server_timestamp,
            )

            if updated_message:
                logger.info(
                    f"Successfully confirmed and updated group message: client_id={payload.client_message_id} "
                    f"to server_id={payload.server_message_id}"
                )
            else:
                logger.warning(
                    f"Failed to confirm group message with client_id={payload.client_message_id}. "
                    f"It might have already been processed or not found."
                )
        else:
            logger.warning(
                f"Received ack for unknown group message: {payload.server_message_id}"
            )

    def handle_group_message_notification(
        self, message: ReceiveGroupChatMessageNotificationMessage
    ) -> None:
        """
        Process incoming group message notification.

        Args:
            message: The group message notification.
        """
        payload: ReceiveGroupChatMessageNotificationPayload = message.payload

        logger.info(
            f"Received group message from {payload.sender_username} in group {payload.group_id}: "
            f"{payload.content[:20]}..."
        )

        # Create a GroupChatMessage object from the notification
        try:
            # Get the current user's ID from auth state
            _current_user_id = self._get_current_user_id()

            # Create the GroupChatMessage object
            group_message = GroupChatMessage(
                message_id=payload.server_message_id,
                group_id=GroupId(payload.group_id),
                sender_user_id=UserId(payload.sender_user_id),
                content=payload.content,
                created_at=payload.message_timestamp,
                status=GroupChatMessageStatus.ACTIVE,  # Use proper enum
            )

            # Add the message to application state as a received message
            self.app_state.add_group_message(group_message, is_sent=False)

            logger.debug(
                f"Added received group message {payload.server_message_id} to application state"
            )

        except Exception as e:
            logger.error(
                f"Error processing received group message notification: {str(e)}"
            )
            import traceback

            logger.error(traceback.format_exc())

    def handle_group_chat_message_recall_notification(
        self, message: GroupChatMessageRecallNotificationMessage
    ) -> None:
        """
        Process incoming group chat message recall notification.

        Args:
            message: The group message recall notification.
        """
        payload: GroupChatMessageRecallNotificationPayload = message.payload

        logger.info(
            f"Received group chat message recall notification: "
            f"{payload.recalled_server_message_id} in group {payload.group_id}"
        )

        # Mark the message as recalled in the application state
        recalled_message = self.app_state.mark_group_message_recalled(
            GroupId(payload.group_id), payload.recalled_server_message_id
        )

        if recalled_message:
            logger.info(
                f"Successfully marked message {payload.recalled_server_message_id} as recalled in group {payload.group_id}"
            )
        else:
            logger.warning(
                f"Failed to mark message {payload.recalled_server_message_id} as recalled in group {payload.group_id}: message not found"
            )

    def _get_current_user_id(self) -> UserId:
        """
        Get the current user's ID from auth info.

        Returns:
            The current user's ID.

        Raises:
            ValueError: If the user is not authenticated.
        """
        auth_info = self.app_state.get_auth_info()
        user_id = auth_info.get("user_id")

        if not user_id:
            logger.error("Cannot get current user ID: user not authenticated")
            raise ValueError("User ID not available (not authenticated)")

        return UserId(user_id)

    def _process_group_info(
        self, group_info: GroupInfo, timestamp: Union[str, datetime]
    ) -> None:
        """
        Process a GroupInfo object from the group list response.

        Args:
            group_info: The GroupInfo object from the response.
            timestamp: The timestamp of the message (can be string or datetime).
        """
        group_id = GroupId(group_info.group_id)
        timestamp_dt = ensure_datetime(timestamp)

        # Check if we already have this group in state
        existing_group_data = self.app_state.get_group_chat_data(group_id)

        if existing_group_data:
            # Update existing group if needed
            if existing_group_data.group_info.group_name != group_info.group_name:
                updated_group = Group(
                    group_id=group_id,
                    group_name=group_info.group_name,
                    group_description=existing_group_data.group_info.group_description,
                    creator_user_id=existing_group_data.group_info.creator_user_id,
                    created_at=existing_group_data.group_info.created_at,
                )

                if (
                    hasattr(group_info, "group_description")
                    and group_info.group_description
                ):
                    updated_group.group_description = group_info.group_description

                # Get current members and update the current user's role if provided
                updated_members = list(existing_group_data.members)
                current_user_id = self._get_current_user_id()

                if group_info.user_role is not None:
                    # Update the current user's role if it's in the members list
                    for i, member in enumerate(updated_members):
                        if member.user_id == current_user_id:
                            updated_members[i] = GroupMember(
                                group_id=group_id,
                                user_id=current_user_id,
                                joined_at=member.joined_at,
                                role=group_info.user_role,
                            )
                            break

                self.app_state.add_or_update_group(updated_group, updated_members)
        else:
            # Create new group
            group = Group(
                group_id=group_id,
                group_name=group_info.group_name,
                group_description=group_info.group_description,
                creator_user_id=UserId(
                    "unknown"
                ),  # This will be updated when we get group details
                created_at=timestamp_dt,
            )

            # If we have user_role, add the current user as a member with that role
            members = []
            if group_info.user_role is not None:
                current_user_id = self._get_current_user_id()
                members.append(
                    GroupMember(
                        group_id=group_id,
                        user_id=current_user_id,
                        joined_at=timestamp_dt,
                        role=group_info.user_role,
                    )
                )

            # Add the group to state
            self.app_state.add_or_update_group(group, members)

            # We should eventually get full group details when needed
            logger.debug(f"Added new group {group_id} to state from groups list")

        # Update metadata from group info
        group_data = self.app_state.get_group_chat_data(group_id)
        if group_data:
            # Check for unread_count or total_message_count and update the client metadata
            group_info_dict = group_info.model_dump()

            # Set the last message preview if available
            if (
                hasattr(group_info, "last_message_snippet")
                and group_info.last_message_snippet
            ):
                group_data.client_metadata.last_message_preview = (
                    group_info.last_message_snippet
                )

            if (
                hasattr(group_info, "unread_count")
                and group_info.unread_count is not None
            ):
                # Use unread_count directly if available
                group_data.client_metadata.unread_count = group_info.unread_count
            elif "total_message_count" in group_info_dict:
                # For server implementations using total_message_count instead of unread_count,
                # we calculate unread count based on the last read message ID
                total_message_count = group_info_dict.get("total_message_count", 0)
                message_count = len(group_data.messages)

                # If we have a last_read_message_id and our local message count doesn't match
                # the total, update the unread count approximation
                if (
                    group_data.client_metadata.last_read_message_id is not None
                    and message_count < total_message_count
                ):
                    # A rough approximation of unread count - may need refining
                    group_data.client_metadata.unread_count = (
                        total_message_count - message_count
                    )
                elif message_count >= total_message_count:
                    # We have all messages, so no unread messages
                    group_data.client_metadata.unread_count = 0

    def handle_add_user_to_group_response(
        self, message: AddUserToGroupResponseMessage
    ) -> None:
        """
        Process response to adding a user to a group.

        Args:
            message: The add user to group response message.
        """
        payload: AddUserToGroupResponsePayload = message.payload

        if payload.success:
            logger.info(
                f"Successfully added user {payload.user_id} to group {payload.group_id}"
            )
            # No state update needed since we'll receive a USER_ADDED_TO_GROUP_NOTIFICATION
            # that will update the state with the new member
        else:
            logger.error(f"Failed to add user to group: {payload.message}")
            # Optionally set an error in the application state
            self.app_state.set_error(
                400, f"Failed to add user to group: {payload.message}"
            )

    def handle_remove_user_from_group_response(
        self, message: RemoveUserFromGroupResponseMessage
    ) -> None:
        """
        Process response to removing a user from a group.

        Args:
            message: The remove user from group response message.
        """
        payload: RemoveUserFromGroupResponsePayload = message.payload

        if payload.success:
            logger.info(
                f"Successfully removed user {payload.user_id} from group {payload.group_id}"
            )
            # No state update needed since we'll receive a USER_REMOVED_FROM_GROUP_NOTIFICATION
            # that will update the state without this member
        else:
            logger.error(f"Failed to remove user from group: {payload.message}")
            # Optionally set an error in the application state
            self.app_state.set_error(
                400, f"Failed to remove user from group: {payload.message}"
            )

    def handle_user_added_to_group_notification(
        self, message: UserAddedToGroupNotificationMessage
    ) -> None:
        """
        Process notification about a user being added to a group.

        Args:
            message: The user added to group notification message.
        """
        payload: UserAddedToGroupNotificationPayload = message.payload

        group_id = GroupId(payload.group_id)
        group_data = self.app_state.get_group_chat_data(group_id)

        # Check if the added user is the current user
        auth_info = self.app_state.get_auth_info()
        current_user_id = auth_info.get("user_id")
        is_current_user = current_user_id == payload.added_user_id

        if is_current_user and not group_data:
            # Current user was added to a new group they don't have in their state
            # Create a basic Group object
            group = Group(
                group_id=group_id,
                group_name=payload.group_name,
                group_description=None,  # Not available from notification
                creator_user_id=UserId(
                    payload.added_by_user_id
                ),  # Assume adder is creator
                created_at=ensure_datetime(message.timestamp),
            )

            # Add current user as a member
            members = [
                GroupMember(
                    group_id=group_id,
                    user_id=UserId(payload.added_user_id),
                    joined_at=ensure_datetime(message.timestamp),
                    role=GroupUserRole.MEMBER,  # Default role for added users
                )
            ]

            # Add the group to the application state
            self.app_state.add_or_update_group(group, members)
            logger.info(
                f"You were added to group '{payload.group_name}' by {payload.added_by_username}"
            )
        elif group_data:
            # Group exists in state, add the new member if not already there
            if not any(
                m.user_id == UserId(payload.added_user_id) for m in group_data.members
            ):
                # Create a new member entry
                new_member = GroupMember(
                    group_id=group_id,
                    user_id=UserId(payload.added_user_id),
                    joined_at=ensure_datetime(message.timestamp),
                    role=GroupUserRole.MEMBER,  # Default role for added users
                )

                # Add to the members list
                updated_members = list(group_data.members)
                updated_members.append(new_member)

                # Update the group in application state
                self.app_state.add_or_update_group(
                    group_data.group_info, updated_members
                )

                logger.info(
                    f"User {payload.added_username} (ID: {payload.added_user_id}) "
                    f"was added to group {group_id} by {payload.added_by_username}"
                )
            else:
                logger.debug(
                    f"User {payload.added_user_id} already in members list for group {group_id}"
                )
        else:
            logger.warning(
                f"Received add user notification for unknown group: {group_id}"
            )

    def handle_user_removed_from_group_notification(
        self, message: UserRemovedFromGroupNotificationMessage
    ) -> None:
        """
        Process notification about a user being removed from a group.

        Args:
            message: The user removed from group notification message.
        """
        payload: UserRemovedFromGroupNotificationPayload = message.payload

        group_id = GroupId(payload.group_id)
        group_data = self.app_state.get_group_chat_data(group_id)

        # Check if the removed user is the current user
        auth_info = self.app_state.get_auth_info()
        current_user_id = auth_info.get("user_id")
        is_current_user = current_user_id == payload.removed_user_id

        if is_current_user:
            # The current user was removed from the group
            # We could either remove the group from state or mark it as inactive
            # For now, just log the event and keep the group data
            logger.info(
                f"You were removed from group '{payload.group_name}' by {payload.removed_by_username}"
                + (f" - Reason: {payload.reason}" if payload.reason else "")
            )
            # Optionally mark the group as inactive or remove it
            # self.app_state.remove_group(group_id)
        elif group_data:
            # Another user was removed, update the members list
            updated_members = [
                m
                for m in group_data.members
                if m.user_id != UserId(payload.removed_user_id)
            ]

            # Update the group in application state
            self.app_state.add_or_update_group(group_data.group_info, updated_members)

            logger.info(
                f"User {payload.removed_username} (ID: {payload.removed_user_id}) "
                f"was removed from group {group_id} by {payload.removed_by_username}"
                + (f" - Reason: {payload.reason}" if payload.reason else "")
            )
        else:
            logger.warning(
                f"Received remove user notification for unknown group: {group_id}"
            )
