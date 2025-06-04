"""
Group chat handlers for the chat server.

This module contains handlers for group chat operations including
creating groups, updating group information, joining/leaving groups,
and sending/recalling messages.
"""

from datetime import UTC, datetime

from src.common.env import DEFAULT_USERNAME
from src.common.errors import ErrorCode
from src.common.logger import logger
from src.common.models import GroupId, GroupUserRole, UserId
from src.utils.protocol import (
    AddUserToGroupRequestPayload,
    AddUserToGroupResponsePayload,
    CreateGroupRequestPayload,
    CreateGroupResponsePayload,
    ErrorResponsePayload,
    GetGroupsRequestPayload,
    GetGroupsResponsePayload,
    GroupChatMessageRecalledAckPayload,
    GroupChatMessageRecallNotificationPayload,
    GroupInfo,
    GroupInfoUpdatedNotificationPayload,
    JoinGroupRequestPayload,
    JoinGroupResponsePayload,
    LeaveGroupRequestPayload,
    LeaveGroupResponsePayload,
    MessageType,
    RecallGroupChatMessageRequestPayload,
    ReceiveGroupChatMessageNotificationPayload,
    RemoveUserFromGroupRequestPayload,
    RemoveUserFromGroupResponsePayload,
    SendGroupChatMessageAckPayload,
    SendGroupChatMessageRequestPayload,
    UpdateGroupInfoRequestPayload,
    UpdateGroupInfoResponsePayload,
    UserAddedToGroupNotificationPayload,
    UserJoinedGroupNotificationPayload,
    UserLeftGroupNotificationPayload,
    UserRemovedFromGroupNotificationPayload,
)

from .base import HandlerContext


async def handle_create_group_request(
    payload: CreateGroupRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to create a new group.

    Args:
        payload: Group creation request payload
        context: Handler context with storage and communication services
    """
    try:
        # Verify user is authenticated
        if (
            not context.current_session.is_authenticated
            or not context.current_session.user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                    error_message="Authentication required to create groups",
                ),
            )
            return

        creator_id = UserId(context.current_session.user_id)

        # Create the group in the database
        group = await context.storage.create_group(
            group_name=payload.group_name,
            creator_user_id=creator_id,
            group_description=payload.group_description,
        )

        if not group:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_STORAGE_ERROR,
                    error_message="Failed to create group",
                ),
            )
            return

        # Send success response
        await context.communicator.send_response(
            MessageType.CREATE_GROUP_RESPONSE,
            CreateGroupResponsePayload(
                success=True,
                message="Group created successfully",
                group_id=group.group_id,
                group_name=group.group_name,
                group_description=group.group_description,
            ),
        )

    except Exception as e:
        logger.error(f"Error handling create group request: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.SERVER_UNAVAILABLE,
                error_message=f"Internal server error: {str(e)}",
            ),
        )


async def handle_update_group_info_request(
    payload: UpdateGroupInfoRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to update group information.

    Args:
        payload: Group info update request payload
        context: Handler context with storage and communication services
    """
    try:
        # Verify user is authenticated
        if (
            not context.current_session.is_authenticated
            or not context.current_session.user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                    error_message="Authentication required to update group information",
                ),
            )
            return

        user_id = UserId(context.current_session.user_id)
        username = context.current_session.username or "Unknown User"

        # Verify group exists
        group = await context.storage.get_group_by_id(GroupId(payload.group_id))
        if not group:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message=f"Group with ID {payload.group_id} not found",
                ),
            )
            return

        # Get the user's role in the group
        is_admin = False
        group_members = await context.storage.get_group_members(
            GroupId(payload.group_id)
        )
        for member in group_members:
            if (
                str(member.user_id) == str(user_id)
                and member.role == GroupUserRole.ADMIN
            ):
                is_admin = True
                break

        # Verify user is admin of the group
        if not is_admin:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message="Only group administrators can update group information",
                ),
            )
            return

        # Update group information
        update_data = {}
        if payload.group_name is not None:
            update_data["group_name"] = payload.group_name
        if payload.group_description is not None:
            update_data["group_description"] = payload.group_description

        if not update_data:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message="No update data provided",
                ),
            )
            return

        # Update group info using the correct method name and parameters
        success = await context.storage.update_group_info(
            group_id=GroupId(payload.group_id),
            group_name=update_data.get("group_name"),
            group_description=update_data.get("group_description"),
        )

        if not success:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_STORAGE_ERROR,
                    error_message="Failed to update group information",
                ),
            )
            return

        # Get updated group data
        updated_group = await context.storage.get_group_by_id(GroupId(payload.group_id))
        if not updated_group:
            logger.error(f"Group {payload.group_id} not found after update")
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_STORAGE_ERROR,
                    error_message="Failed to retrieve updated group information",
                ),
            )
            return

        # Send success response
        await context.communicator.send_response(
            MessageType.UPDATE_GROUP_INFO_RESPONSE,
            UpdateGroupInfoResponsePayload(
                success=True,
                message="Group information updated successfully",
                group_id=updated_group.group_id,
                group_name=updated_group.group_name,
                group_description=updated_group.group_description,
            ),
        )

        # Get all group members to notify
        group_members = await context.storage.get_group_members(
            GroupId(payload.group_id)
        )
        if not group_members:
            logger.warning(f"No members found for group {payload.group_id}")
            return

        # Extract member IDs
        member_ids = [member.user_id for member in group_members]

        # Notify all group members about the update
        notification_payload = GroupInfoUpdatedNotificationPayload(
            group_id=payload.group_id,
            updated_by_user_id=str(user_id),
            updated_by_username=username,
            new_group_name=payload.group_name,
            new_group_description=payload.group_description,
        )

        # Exclude the user who made the update from the notification
        notification_recipients = [
            UserId(member_id) for member_id in member_ids if member_id != str(user_id)
        ]

        if notification_recipients:
            await context.communicator.broadcast_to_specific_users(
                notification_recipients,
                MessageType.GROUP_INFO_UPDATED_NOTIFICATION,
                notification_payload,
            )

    except Exception as e:
        logger.error(f"Error handling update group info request: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.SERVER_UNAVAILABLE,
                error_message=f"Internal server error: {str(e)}",
            ),
        )


async def handle_join_group_request(
    payload: JoinGroupRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to join a group.

    Args:
        payload: Group join request payload
        context: Handler context with storage and communication services
    """
    try:
        # Verify user is authenticated
        if (
            not context.current_session.is_authenticated
            or not context.current_session.user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                    error_message="Authentication required to join groups",
                ),
            )
            return

        user_id = UserId(context.current_session.user_id)
        username = context.current_session.username or "Unknown User"

        # Verify group exists
        group = await context.storage.get_group_by_id(GroupId(payload.group_id))
        if not group:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message=f"Group with ID {payload.group_id} not found",
                ),
            )
            return

        # Check if user is already a member
        if await context.storage.is_user_in_group(GroupId(payload.group_id), user_id):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message="You are already a member of this group",
                ),
            )
            return

        # Add user to group
        member = await context.storage.add_group_member(
            GroupId(payload.group_id), user_id
        )

        if not member:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_STORAGE_ERROR,
                    error_message="Failed to join group",
                ),
            )
            return

        # Send success response
        await context.communicator.send_response(
            MessageType.JOIN_GROUP_RESPONSE,
            JoinGroupResponsePayload(
                success=True,
                message="Successfully joined group",
                group_id=group.group_id,
                group_name=group.group_name,
            ),
        )

        # Get all group members to notify
        group_members = await context.storage.get_group_members(
            GroupId(payload.group_id)
        )
        if not group_members:
            logger.warning(
                f"No members found for group {payload.group_id} after user joined"
            )
            return

        # Extract member IDs
        member_ids = [member.user_id for member in group_members]

        # Notify other group members about the new member
        notification_payload = UserJoinedGroupNotificationPayload(
            group_id=payload.group_id,
            joined_user_id=str(user_id),
            joined_username=username,
        )

        # Exclude the user who joined from the notification
        notification_recipients = [
            UserId(member_id) for member_id in member_ids if member_id != str(user_id)
        ]

        if notification_recipients:
            await context.communicator.broadcast_to_specific_users(
                notification_recipients,
                MessageType.USER_JOINED_GROUP_NOTIFICATION,
                notification_payload,
            )

    except Exception as e:
        logger.error(f"Error handling join group request: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.SERVER_UNAVAILABLE,
                error_message=f"Internal server error: {str(e)}",
            ),
        )


async def handle_leave_group_request(
    payload: LeaveGroupRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to leave a group.

    Args:
        payload: Group leave request payload
        context: Handler context with storage and communication services
    """
    try:
        # Verify user is authenticated
        if (
            not context.current_session.is_authenticated
            or not context.current_session.user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                    error_message="Authentication required to leave groups",
                ),
            )
            return

        user_id = UserId(context.current_session.user_id)
        username = context.current_session.username or "Unknown User"

        # Verify group exists
        group = await context.storage.get_group_by_id(GroupId(payload.group_id))
        if not group:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message=f"Group with ID {payload.group_id} not found",
                ),
            )
            return

        # Check if user is a member
        if not await context.storage.is_user_in_group(
            GroupId(payload.group_id), user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message="You are not a member of this group",
                ),
            )
            return

        # Get all group members before the user leaves
        group_members = await context.storage.get_group_members(
            GroupId(payload.group_id)
        )

        # Extract member IDs
        member_ids = [member.user_id for member in group_members]

        # Remove user from group
        success = await context.storage.remove_group_member(
            GroupId(payload.group_id), user_id
        )

        if not success:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_STORAGE_ERROR,
                    error_message="Failed to leave group",
                ),
            )
            return

        # Send success response
        await context.communicator.send_response(
            MessageType.LEAVE_GROUP_RESPONSE,
            LeaveGroupResponsePayload(
                success=True,
                message="Successfully left group",
                group_id=group.group_id,
            ),
        )

        if not member_ids:
            logger.warning(f"No members found for group {payload.group_id}")
            return

        # Notify other group members about the user leaving
        notification_payload = UserLeftGroupNotificationPayload(
            group_id=payload.group_id,
            left_user_id=str(user_id),
            left_username=username,
        )

        # Exclude the user who left from the notification
        notification_recipients = [
            UserId(member_id) for member_id in member_ids if member_id != str(user_id)
        ]

        if notification_recipients:
            await context.communicator.broadcast_to_specific_users(
                notification_recipients,
                MessageType.USER_LEFT_GROUP_NOTIFICATION,
                notification_payload,
            )

    except Exception as e:
        logger.error(f"Error handling leave group request: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.SERVER_UNAVAILABLE,
                error_message=f"Internal server error: {str(e)}",
            ),
        )


async def handle_get_groups_request(
    payload: GetGroupsRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to get group lists.

    If user_id is provided, returns that user's groups.
    If get_all is true, returns all groups on the server.
    If neither is provided, returns the current user's groups.

    Args:
        payload: Get groups request payload
        context: Handler context with storage and communication services
    """
    try:
        # Verify user is authenticated
        if (
            not context.current_session.is_authenticated
            or not context.current_session.user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                    error_message="Authentication required to get groups",
                ),
            )
            return

        current_user_id = UserId(context.current_session.user_id)
        group_data = []

        # Determine which groups to return
        if payload.get_all:
            # Get all groups on the server
            group_data = await context.storage.get_all_groups()
        elif payload.user_id:
            # Get groups for a specific user
            target_user_id = UserId(payload.user_id)
            group_data = await context.storage.get_groups_for_user(target_user_id)
        else:
            # Get current user's groups
            group_data = await context.storage.get_groups_for_user(current_user_id)

        # Convert to response format
        group_info_list = []
        for group_dict in group_data:
            group_id = GroupId(group_dict["group_id"])

            # Get the user's role in the group if this is for the current user
            user_role = None  # if user_role is None, it means the user is not a member of the group
            if not payload.get_all and (
                not payload.user_id or payload.user_id == str(current_user_id)
            ):
                # Get the group members to find the user's role
                group_members = await context.storage.get_group_members(group_id)
                for member in group_members:
                    if str(member.user_id) == str(current_user_id):
                        user_role = member.role
                        break

            group_info = GroupInfo(
                group_id=group_dict["group_id"],
                group_name=group_dict["group_name"],
                group_description=group_dict.get("group_description"),
                last_message_snippet=group_dict.get("last_message_snippet", ""),
                user_role=user_role,
            )

            # Only include total_message_count when getting groups for the current user
            if not payload.get_all and (
                not payload.user_id or payload.user_id == str(current_user_id)
            ):
                # Add total_message_count as a custom field in the model's extra field
                group_info_dict = group_info.model_dump()
                group_info_dict["total_message_count"] = group_dict.get(
                    "total_message_count", 0
                )
                group_info = GroupInfo.model_validate(group_info_dict)

            group_info_list.append(group_info)

        # Send response
        await context.communicator.send_response(
            MessageType.GET_GROUPS_RESPONSE,
            GetGroupsResponsePayload(
                success=True,
                groups=group_info_list,
            ),
        )

    except Exception as e:
        logger.error(f"Error handling get groups request: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.SERVER_UNAVAILABLE,
                error_message=f"Internal server error: {str(e)}",
            ),
        )


async def handle_send_group_chat_message_request(
    payload: SendGroupChatMessageRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to send a message to a group.

    Args:
        payload: Group message request payload
        context: Handler context with storage and communication services
    """
    try:
        # Verify user is authenticated
        if (
            not context.current_session.is_authenticated
            or not context.current_session.user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                    error_message="Authentication required to send messages",
                ),
            )
            return

        sender_id = UserId(context.current_session.user_id)
        sender_username = context.current_session.username or "Unknown User"

        # Verify group exists
        group = await context.storage.get_group_by_id(GroupId(payload.group_id))
        if not group:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message=f"Group with ID {payload.group_id} not found",
                ),
            )
            return

        # Check if user is a member of the group
        if not await context.storage.is_user_in_group(
            GroupId(payload.group_id), sender_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message="You are not a member of this group",
                ),
            )
            return

        # Store the message in the database
        message = await context.storage.create_group_chat_message(
            group_id=GroupId(payload.group_id),
            sender_user_id=sender_id,
            content=payload.content,
        )

        if not message:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_STORAGE_ERROR,
                    error_message="Failed to store message",
                ),
            )
            return

        # Send acknowledgment to sender
        await context.communicator.send_response(
            MessageType.SEND_GROUP_CHAT_MESSAGE_ACK,
            SendGroupChatMessageAckPayload(
                status_message="Message received",
                server_message_id=message.message_id,
                client_message_id=payload.client_message_id,
                message_server_timestamp=datetime.now(UTC),
            ),
        )

        # Get all group members
        group_members = await context.storage.get_group_members(
            GroupId(payload.group_id)
        )
        if not group_members:
            logger.warning(f"No members found for group {payload.group_id}")
            return

        # Extract member IDs
        member_ids = [member.user_id for member in group_members]

        # Deliver message to all online group members except sender
        notification_payload = ReceiveGroupChatMessageNotificationPayload(
            group_id=payload.group_id,
            server_message_id=message.message_id,
            sender_user_id=str(sender_id),
            sender_username=sender_username,
            content=payload.content,
            message_timestamp=message.created_at,
        )

        # Exclude the sender from the notification
        notification_recipients = [
            UserId(member_id) for member_id in member_ids if member_id != str(sender_id)
        ]

        if notification_recipients:
            await context.communicator.broadcast_to_specific_users(
                notification_recipients,
                MessageType.RECEIVE_GROUP_CHAT_MESSAGE_NOTIFICATION,
                notification_payload,
            )
            logger.info(
                f"Group message from {sender_username} in group {group.group_name} delivered to {len(notification_recipients)} members"
            )

    except Exception as e:
        logger.error(f"Error handling send group message request: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.SERVER_UNAVAILABLE,
                error_message=f"Internal server error: {str(e)}",
            ),
        )


async def handle_recall_group_chat_message_request(
    payload: RecallGroupChatMessageRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to recall a group chat message.

    Args:
        payload: Group message recall request payload
        context: Handler context with storage and communication services
    """
    try:
        # Verify user is authenticated
        if (
            not context.current_session.is_authenticated
            or not context.current_session.user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                    error_message="Authentication required to recall messages",
                ),
            )
            return

        user_id = UserId(context.current_session.user_id)

        # Get message details to verify ownership and get group_id
        message = await context.storage.get_group_chat_message_by_id(
            payload.server_message_id_to_recall
        )

        if not message:
            await context.communicator.send_response(
                MessageType.GROUP_CHAT_MESSAGE_RECALLED_ACK,
                GroupChatMessageRecalledAckPayload(
                    status_code=404,
                    status_message="Message not found or already recalled",
                    recalled_server_message_id=payload.server_message_id_to_recall,
                    client_recall_request_id=payload.client_recall_request_id,
                ),
            )
            return

        # Verify message belongs to the specified group
        if message.group_id != payload.group_id:
            await context.communicator.send_response(
                MessageType.GROUP_CHAT_MESSAGE_RECALLED_ACK,
                GroupChatMessageRecalledAckPayload(
                    status_code=403,
                    status_message="Message does not belong to the specified group",
                    recalled_server_message_id=payload.server_message_id_to_recall,
                    client_recall_request_id=payload.client_recall_request_id,
                ),
            )
            return

        # Check if the user is the sender of the message
        is_sender = str(message.sender_user_id) == str(user_id)

        # Check if the user is an admin
        is_admin = False
        group_members = await context.storage.get_group_members(
            GroupId(payload.group_id)
        )
        for member in group_members:
            if (
                str(member.user_id) == str(user_id)
                and member.role == GroupUserRole.ADMIN
            ):
                is_admin = True
                break

        if not (is_sender or is_admin):
            await context.communicator.send_response(
                MessageType.GROUP_CHAT_MESSAGE_RECALLED_ACK,
                GroupChatMessageRecalledAckPayload(
                    status_code=403,
                    status_message="You can only recall your own messages",
                    recalled_server_message_id=payload.server_message_id_to_recall,
                    client_recall_request_id=payload.client_recall_request_id,
                ),
            )
            return

        # TODO: check if message is within the recall window

        # Mark the message as recalled in the database using the correct method
        success = await context.storage.recall_group_chat_message(
            payload.server_message_id_to_recall, user_id
        )

        if not success:
            await context.communicator.send_response(
                MessageType.GROUP_CHAT_MESSAGE_RECALLED_ACK,
                GroupChatMessageRecalledAckPayload(
                    status_code=500,
                    status_message="Failed to recall message",
                    recalled_server_message_id=payload.server_message_id_to_recall,
                    client_recall_request_id=payload.client_recall_request_id,
                ),
            )
            return

        # Send acknowledgment to the user who recalled the message
        await context.communicator.send_response(
            MessageType.GROUP_CHAT_MESSAGE_RECALLED_ACK,
            GroupChatMessageRecalledAckPayload(
                status_code=200,
                status_message="Message recalled successfully",
                recalled_server_message_id=payload.server_message_id_to_recall,
                client_recall_request_id=payload.client_recall_request_id,
            ),
        )

        # Get all group members
        group_members = await context.storage.get_group_members(
            GroupId(payload.group_id)
        )
        if not group_members:
            logger.warning(f"No members found for group {payload.group_id}")
            return

        # Extract member IDs
        member_ids = [member.user_id for member in group_members]

        # Notify all other group members about the recall
        now = datetime.now(UTC)
        notification_payload = GroupChatMessageRecallNotificationPayload(
            group_id=payload.group_id,
            recalled_server_message_id=payload.server_message_id_to_recall,
            recalled_by_user_id=str(user_id),
            recall_timestamp=now,
        )

        # Exclude the user who recalled the message from the notification
        notification_recipients = [
            UserId(member_id) for member_id in member_ids if member_id != str(user_id)
        ]

        if notification_recipients:
            await context.communicator.broadcast_to_specific_users(
                notification_recipients,
                MessageType.GROUP_CHAT_MESSAGE_RECALL_NOTIFICATION,
                notification_payload,
            )
            logger.info(
                f"Group message recall notification sent to {len(notification_recipients)} members"
            )

    except Exception as e:
        logger.error(f"Error handling recall group message request: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.SERVER_UNAVAILABLE,
                error_message=f"Internal server error: {str(e)}",
            ),
        )


async def handle_add_user_to_group_request(
    payload: AddUserToGroupRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to add a user to a group.

    Args:
        payload: Add user to group request payload
        context: Handler context with storage and communication services
    """
    try:
        # Verify user is authenticated
        if (
            not context.current_session.is_authenticated
            or not context.current_session.user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                    error_message="Authentication required to add users to groups",
                ),
            )
            return

        admin_user_id = UserId(context.current_session.user_id)
        admin_username = context.current_session.username or DEFAULT_USERNAME
        target_user_id = UserId(payload.user_id)

        # Verify group exists
        group = await context.storage.get_group_by_id(GroupId(payload.group_id))
        if not group:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message=f"Group with ID {payload.group_id} not found",
                ),
            )
            return

        # Get the user's role in the group
        is_admin = False
        group_members = await context.storage.get_group_members(
            GroupId(payload.group_id)
        )
        for member in group_members:
            if (
                str(member.user_id) == str(admin_user_id)
                and member.role == GroupUserRole.ADMIN
            ):
                is_admin = True
                break

        # Verify user has permission to add users (only group admin can add users)
        if not is_admin:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message="Only group administrators can add users to groups",
                ),
            )
            return

        # Check if user is already a member
        if await context.storage.is_user_in_group(
            GroupId(payload.group_id), target_user_id
        ):
            await context.communicator.send_response(
                MessageType.ADD_USER_TO_GROUP_RESPONSE,
                AddUserToGroupResponsePayload(
                    success=False,
                    message=f"User with ID {payload.user_id} is already a member of this group",
                    group_id=payload.group_id,
                    user_id=payload.user_id,
                ),
            )
            return

        # Try to add user to group - this will implicitly check if user exists
        try:
            member = await context.storage.add_group_member(
                GroupId(payload.group_id), target_user_id
            )

            if not member:
                await context.communicator.send_response(
                    MessageType.ERROR_RESPONSE,
                    ErrorResponsePayload(
                        error_code=ErrorCode.GENERAL_STORAGE_ERROR,
                        error_message="Failed to add user to group",
                    ),
                )
                return

        except Exception as inner_ex:
            # If user doesn't exist, this would likely fail
            logger.error(f"Error adding user to group: {str(inner_ex)}")
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message=f"User with ID {payload.user_id} not found or cannot be added",
                ),
            )
            return

        # Send success response to admin
        await context.communicator.send_response(
            MessageType.ADD_USER_TO_GROUP_RESPONSE,
            AddUserToGroupResponsePayload(
                success=True,
                message="Successfully added user to group",
                group_id=payload.group_id,
                user_id=payload.user_id,
            ),
        )

        # Get all group members to notify
        group_members = await context.storage.get_group_members(
            GroupId(payload.group_id)
        )
        if not group_members:
            logger.warning(
                f"No members found for group {payload.group_id} after adding user"
            )
            return

        # Extract member IDs
        member_ids = [member.user_id for member in group_members]

        # Try to find the username of the added user from group members
        target_username = DEFAULT_USERNAME  # Default fallback username
        # Skip checking for username in GroupMember as it doesn't seem to have this field
        # Just use a generic username

        # Notify all group members about the new user
        notification_payload = UserAddedToGroupNotificationPayload(
            group_id=payload.group_id,
            group_name=group.group_name,
            added_user_id=str(target_user_id),
            added_username=target_username,  # Use placeholder if not available
            added_by_user_id=str(admin_user_id),
            added_by_username=admin_username,
        )

        # Exclude the admin who added the user from the notification
        notification_recipients = [
            UserId(member_id)
            for member_id in member_ids
            if member_id != str(admin_user_id)
        ]

        if notification_recipients:
            await context.communicator.broadcast_to_specific_users(
                notification_recipients,
                MessageType.USER_ADDED_TO_GROUP_NOTIFICATION,
                notification_payload,
            )

    except Exception as e:
        logger.error(f"Error handling add user to group request: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.SERVER_UNAVAILABLE,
                error_message=f"Internal server error: {str(e)}",
            ),
        )


async def handle_remove_user_from_group_request(
    payload: RemoveUserFromGroupRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to remove a user from a group.

    Args:
        payload: Remove user from group request payload
        context: Handler context with storage and communication services
    """
    try:
        # Verify user is authenticated
        if (
            not context.current_session.is_authenticated
            or not context.current_session.user_id
        ):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_AUTHENTICATION_ERROR,
                    error_message="Authentication required to remove users from groups",
                ),
            )
            return

        admin_user_id = UserId(context.current_session.user_id)
        admin_username = context.current_session.username or DEFAULT_USERNAME
        target_user_id = UserId(payload.user_id)

        # Verify group exists
        group = await context.storage.get_group_by_id(GroupId(payload.group_id))
        if not group:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message=f"Group with ID {payload.group_id} not found",
                ),
            )
            return

        # Get the user's role in the group
        is_admin = False
        group_members = await context.storage.get_group_members(
            GroupId(payload.group_id)
        )
        for member in group_members:
            if (
                str(member.user_id) == str(admin_user_id)
                and member.role == GroupUserRole.ADMIN
            ):
                is_admin = True
                break

        # Verify user has permission to remove users (only group admin can remove users)
        # Users can also remove themselves
        if not is_admin and str(target_user_id) != str(admin_user_id):
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message="Only group administrators can remove users from groups",
                ),
            )
            return

        # Check if user is a member
        if not await context.storage.is_user_in_group(
            GroupId(payload.group_id), target_user_id
        ):
            await context.communicator.send_response(
                MessageType.REMOVE_USER_FROM_GROUP_RESPONSE,
                RemoveUserFromGroupResponsePayload(
                    success=False,
                    message=f"User with ID {payload.user_id} is not a member of this group",
                    group_id=payload.group_id,
                    user_id=payload.user_id,
                ),
            )
            return

        # Get all group members before removing the user to get target username and member list
        group_members = await context.storage.get_group_members(
            GroupId(payload.group_id)
        )
        if not group_members:
            logger.warning(
                f"No members found for group {payload.group_id} before removing user"
            )
            return

        member_ids = [member.user_id for member in group_members]

        # Try to find the username of the user to be removed
        target_username = "Unknown User"  # Default fallback username
        # Skip checking for username in GroupMember as it doesn't seem to have this field
        # Just use a generic username

        # Remove user from group
        success = await context.storage.remove_group_member(
            GroupId(payload.group_id), target_user_id
        )

        if not success:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_STORAGE_ERROR,
                    error_message="Failed to remove user from group",
                ),
            )
            return

        # Send success response to admin
        await context.communicator.send_response(
            MessageType.REMOVE_USER_FROM_GROUP_RESPONSE,
            RemoveUserFromGroupResponsePayload(
                success=True,
                message="Successfully removed user from group",
                group_id=payload.group_id,
                user_id=payload.user_id,
            ),
        )

        # Notify all group members about the removed user
        notification_payload = UserRemovedFromGroupNotificationPayload(
            group_id=payload.group_id,
            group_name=group.group_name,
            removed_user_id=str(target_user_id),
            removed_username=target_username,
            removed_by_user_id=str(admin_user_id),
            removed_by_username=admin_username,
            reason=payload.reason,
        )

        # Include all original members in the notification, except the admin who removed the user
        notification_recipients = [
            UserId(member_id)
            for member_id in member_ids
            if member_id != str(admin_user_id) and member_id != str(target_user_id)
        ]

        # Also notify the removed user
        notification_recipients.append(target_user_id)

        if notification_recipients:
            await context.communicator.broadcast_to_specific_users(
                notification_recipients,
                MessageType.USER_REMOVED_FROM_GROUP_NOTIFICATION,
                notification_payload,
            )

    except Exception as e:
        logger.error(f"Error handling remove user from group request: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.SERVER_UNAVAILABLE,
                error_message=f"Internal server error: {str(e)}",
            ),
        )
