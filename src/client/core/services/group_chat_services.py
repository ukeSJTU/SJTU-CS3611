import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Optional, cast

from src.client.core.connection import ConnectionManager
from src.client.state import ApplicationState
from src.common.logger import logger
from src.common.models import GroupChatMessage, GroupChatMessageStatus, GroupId, UserId
from src.utils.protocol.enums import MessageType
from src.utils.protocol.messages import (
    AddUserToGroupRequestMessage,
    CreateGroupRequestMessage,
    GetGroupsRequestMessage,
    JoinGroupRequestMessage,
    LeaveGroupRequestMessage,
    RecallGroupChatMessageRequestMessage,
    RemoveUserFromGroupRequestMessage,
    SendGroupChatMessageRequestMessage,
    UpdateGroupInfoRequestMessage,
)
from src.utils.protocol.payloads import (
    AddUserToGroupRequestPayload,
    CreateGroupRequestPayload,
    GetGroupsRequestPayload,
    JoinGroupRequestPayload,
    LeaveGroupRequestPayload,
    RecallGroupChatMessageRequestPayload,
    RemoveUserFromGroupRequestPayload,
    SendGroupChatMessageRequestPayload,
    UpdateGroupInfoRequestPayload,
)
from src.utils.protocol.unions import AnyMessage

from .base_services import BaseService, PostActionStrategy

if TYPE_CHECKING:
    from src.client.core.client import ClientCore


class GroupChatService(BaseService):
    """
    Service for handling group chat operations.

    Provides methods for creating groups, joining/leaving groups,
    sending messages, and managing group information.
    """

    def __init__(
        self,
        connection_manager: ConnectionManager,
        app_state: ApplicationState,
    ):
        super().__init__(connection_manager, app_state)

    def create_group(self, name: str, description: Optional[str] = None) -> bool:
        """
        Create a new group chat.

        Args:
            name: Name of the group
            description: Optional description of the group

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error(
                "GroupChatService: Cannot create group - not connected to server"
            )
            return False

        if not self._app_state.is_authenticated():
            logger.error(
                "GroupChatService: Cannot create group - user not authenticated"
            )
            return False

        try:
            payload = CreateGroupRequestPayload(
                group_name=name,
                group_description=description,
            )

            envelope = CreateGroupRequestMessage(
                type=MessageType.CREATE_GROUP_REQUEST,
                payload=payload,
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info(f"GroupChatService: Sent create group request for '{name}'")
            else:
                logger.error(
                    f"GroupChatService: Failed to send create group request for '{name}'"
                )

            return success

        except Exception as e:
            logger.error(f"GroupChatService: Error creating group: {e}")
            return False

    def update_group_info(
        self,
        group_id: GroupId,
        name: Optional[str] = None,
        description: Optional[str] = None,
    ) -> bool:
        """
        Update group information such as name or description.

        Args:
            group_id: ID of the group to update
            name: Optional new name for the group
            description: Optional new description for the group

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error(
                "GroupChatService: Cannot update group - not connected to server"
            )
            return False

        if not self._app_state.is_authenticated():
            logger.error(
                "GroupChatService: Cannot update group - user not authenticated"
            )
            return False

        try:
            payload = UpdateGroupInfoRequestPayload(
                group_id=str(group_id),
                group_name=name,
                group_description=description,
            )

            envelope = UpdateGroupInfoRequestMessage(
                type=MessageType.UPDATE_GROUP_INFO_REQUEST,
                payload=payload,
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info(
                    f"GroupChatService: Sent update group info request for group {group_id}"
                )
            else:
                logger.error(
                    f"GroupChatService: Failed to send update group info request for {group_id}"
                )

            return success

        except Exception as e:
            logger.error(f"GroupChatService: Error updating group info: {e}")
            return False

    def join_group(self, group_id: GroupId) -> bool:
        """
        Join an existing group.

        Args:
            group_id: ID of the group to join

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error(
                "GroupChatService: Cannot join group - not connected to server"
            )
            return False

        if not self._app_state.is_authenticated():
            logger.error("GroupChatService: Cannot join group - user not authenticated")
            return False

        try:
            payload = JoinGroupRequestPayload(
                group_id=str(group_id),
            )

            envelope = JoinGroupRequestMessage(
                type=MessageType.JOIN_GROUP_REQUEST,
                payload=payload,
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info(f"GroupChatService: Sent join group request for {group_id}")
            else:
                logger.error(
                    f"GroupChatService: Failed to send join group request for {group_id}"
                )

            return success

        except Exception as e:
            logger.error(f"GroupChatService: Error joining group: {e}")
            return False

    def leave_group(self, group_id: GroupId) -> bool:
        """
        Leave a group.

        Args:
            group_id: ID of the group to leave

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error(
                "GroupChatService: Cannot leave group - not connected to server"
            )
            return False

        if not self._app_state.is_authenticated():
            logger.error(
                "GroupChatService: Cannot leave group - user not authenticated"
            )
            return False

        try:
            payload = LeaveGroupRequestPayload(
                group_id=str(group_id),
            )

            envelope = LeaveGroupRequestMessage(
                type=MessageType.LEAVE_GROUP_REQUEST,
                payload=payload,
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info(
                    f"GroupChatService: Sent leave group request for {group_id}"
                )
            else:
                logger.error(
                    f"GroupChatService: Failed to send leave group request for {group_id}"
                )

            return success

        except Exception as e:
            logger.error(f"GroupChatService: Error leaving group: {e}")
            return False

    def get_my_groups(self) -> bool:
        """
        Request a list of groups that the current user belongs to.

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error(
                "GroupChatService: Cannot get groups - not connected to server"
            )
            return False

        if not self._app_state.is_authenticated():
            logger.error("GroupChatService: Cannot get groups - user not authenticated")
            return False

        try:
            payload = GetGroupsRequestPayload()

            envelope = GetGroupsRequestMessage(
                type=MessageType.GET_GROUPS_REQUEST,
                payload=payload,
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info("GroupChatService: Sent get my groups request")
            else:
                logger.error("GroupChatService: Failed to send get my groups request")

            return success

        except Exception as e:
            logger.error(f"GroupChatService: Error getting groups: {e}")
            return False

    def get_groups(self, get_all: bool = False, user_id: Optional[str] = None) -> bool:
        """
        Request a list of groups based on parameters.

        Args:
            get_all: If True, request all groups on the server
            user_id: If provided, request groups for this specific user

        If neither parameter is provided, returns the current user's groups.

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error(
                "GroupChatService: Cannot get groups - not connected to server"
            )
            return False

        if not self._app_state.is_authenticated():
            logger.error("GroupChatService: Cannot get groups - user not authenticated")
            return False

        try:
            payload = GetGroupsRequestPayload(
                get_all=get_all if get_all else None,
                user_id=user_id if user_id else None,
            )

            envelope = GetGroupsRequestMessage(
                type=MessageType.GET_GROUPS_REQUEST,
                payload=payload,
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info("GroupChatService: Sent get groups request")
            else:
                logger.error("GroupChatService: Failed to send get groups request")

            return success

        except Exception as e:
            logger.error(f"GroupChatService: Error getting groups: {e}")
            return False

    def send_group_chat_message(self, group_id: GroupId, message: str) -> bool:
        """
        Send a message to a group chat.

        Args:
            group_id: ID of the group to send the message to
            message: Content of the message

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error(
                "GroupChatService: Cannot send group message - not connected to server"
            )
            return False

        auth_info = self._app_state.get_auth_info()
        sender_user_id_str = auth_info.get("user_id")
        if not sender_user_id_str:
            logger.error(
                "GroupChatService: Cannot send message, user not authenticated or user_id is missing."
            )
            return False

        sender_user_id = UserId(sender_user_id_str)

        try:
            client_message_id = str(uuid.uuid4())
            message_timestamp = datetime.now(UTC)

            payload = SendGroupChatMessageRequestPayload(
                group_id=str(group_id),
                content=message,
                client_message_id=client_message_id,
            )

            envelope = SendGroupChatMessageRequestMessage(
                type=MessageType.SEND_GROUP_CHAT_MESSAGE_REQUEST,
                payload=payload,
            )

            # First, add an optimistic message to app state for UI feedback
            self._app_state.add_group_message(
                GroupChatMessage(
                    message_id=client_message_id,
                    group_id=group_id,
                    sender_user_id=sender_user_id,
                    content=message,
                    created_at=message_timestamp,
                    status=GroupChatMessageStatus.ACTIVE,  # Use the proper enum type
                ),
                is_sent=True,  # Mark as sent by current user
            )

            # Then, send the message to the server
            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info(f"GroupChatService: Sent group message to {group_id}")
            else:
                logger.error(
                    f"GroupChatService: Failed to send group message to {group_id}"
                )

            return success

        except Exception as e:
            logger.error(f"GroupChatService: Error sending group message: {e}")
            return False

    def add_user_to_group(self, group_id: GroupId, user_id: UserId) -> bool:
        """
        Add a user to a group (implementation depends on server capabilities).

        This may be implemented differently depending on the protocol,
        but often involves admin privileges.

        Args:
            group_id: ID of the group
            user_id: ID of the user to add

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error(
                "GroupChatService: Cannot add user to group - not connected to server"
            )
            return False

        if not self._app_state.is_authenticated():
            logger.error(
                "GroupChatService: Cannot add user to group - user not authenticated"
            )
            return False

        try:
            payload = AddUserToGroupRequestPayload(
                group_id=str(group_id),
                user_id=str(user_id),
            )

            envelope = AddUserToGroupRequestMessage(
                type=MessageType.ADD_USER_TO_GROUP_REQUEST,
                payload=payload,
            )

            # Cast to AnyMessage to satisfy type checker
            success = self._connection_manager.send_message(cast(AnyMessage, envelope))
            if success:
                logger.info(
                    f"GroupChatService: Sent add user {user_id} to group {group_id} request"
                )
            else:
                logger.error(
                    f"GroupChatService: Failed to send add user {user_id} to group {group_id} request"
                )

            return success

        except Exception as e:
            logger.error(f"GroupChatService: Error adding user to group: {e}")
            return False

    def remove_user_from_group(self, group_id: GroupId, user_id: UserId) -> bool:
        """
        Remove a user from a group (implementation depends on server capabilities).

        This may be implemented differently depending on the protocol,
        but often involves admin privileges.

        Args:
            group_id: ID of the group
            user_id: ID of the user to remove

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error(
                "GroupChatService: Cannot remove user from group - not connected to server"
            )
            return False

        if not self._app_state.is_authenticated():
            logger.error(
                "GroupChatService: Cannot remove user from group - user not authenticated"
            )
            return False

        try:
            payload = RemoveUserFromGroupRequestPayload(
                group_id=str(group_id),
                user_id=str(user_id),
            )

            envelope = RemoveUserFromGroupRequestMessage(
                type=MessageType.REMOVE_USER_FROM_GROUP_REQUEST,
                payload=payload,
            )

            # Cast to AnyMessage to satisfy type checker
            success = self._connection_manager.send_message(cast(AnyMessage, envelope))
            if success:
                logger.info(
                    f"GroupChatService: Sent remove user {user_id} from group {group_id} request"
                )
            else:
                logger.error(
                    f"GroupChatService: Failed to send remove user {user_id} from group {group_id} request"
                )

            return success

        except Exception as e:
            logger.error(f"GroupChatService: Error removing user from group: {e}")
            return False

    def recall_group_chat_message(self, group_id: GroupId, message_id: str) -> bool:
        """
        Recall a message from a group chat.

        Args:
            group_id: ID of the group to recall the message from
            message_id: ID of the message to recall

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error(
                "GroupChatService: Cannot recall group message - not connected to server"
            )
            return False

        if not self._app_state.is_authenticated():
            logger.error(
                "GroupChatService: Cannot recall group message - user not authenticated"
            )
            return False

        try:
            client_recall_request_id = str(uuid.uuid4())

            payload = RecallGroupChatMessageRequestPayload(
                group_id=str(group_id),
                server_message_id_to_recall=message_id,
                client_recall_request_id=client_recall_request_id,
            )

            envelope = RecallGroupChatMessageRequestMessage(
                type=MessageType.RECALL_GROUP_CHAT_MESSAGE_REQUEST,
                payload=payload,
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info(
                    f"GroupChatService: Sent recall request for message {message_id} in group {group_id}"
                )
            else:
                logger.error(
                    f"GroupChatService: Failed to send recall request for message {message_id} in group {group_id}"
                )

            return success

        except Exception as e:
            logger.error(f"GroupChatService: Error recalling group message: {e}")
            return False


class RetrieveUserGroupPostActionStrategy(PostActionStrategy):
    """Strategy to retrieve user group after successful login."""

    def should_execute(self, message: AnyMessage, app_state: ApplicationState) -> bool:
        """
        Determine if this post-action should execute.
        """
        return message.type == MessageType.CREATE_GROUP_RESPONSE

    def execute(self, client_core: "ClientCore", message: AnyMessage) -> None:
        """
        Execute the post-action.
        """
        logger.info("Retrieving user groups after user has created a group")
        client_core.group_chat_service.get_my_groups()
