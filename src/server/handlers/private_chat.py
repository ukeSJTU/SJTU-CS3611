"""
Private message handlers for the chat server.

This module contains handlers for private message operations including
sending and receiving encrypted messages using Signal protocol.
"""

from datetime import UTC, datetime

from src.common.errors import ErrorCode
from src.common.logger import logger
from src.common.models import UserId
from src.utils.protocol import (
    ErrorResponsePayload,
    MessageType,
    PrivateChatMessageSentAckPayload,
    ReceivePrivateChatMessageNotificationPayload,
    SendPrivateChatMessageRequestPayload,
)
from src.utils.protocol.payloads import (
    PrivateChatMessageRecallAckPayload,
    RecallPrivateChatMessageRequestPayload,
    ReceivePrivateChatMessageRecallNotificationPayload,
)

from .base import HandlerContext


async def handle_send_private_chat_message_request(
    payload: SendPrivateChatMessageRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to send a private message to another user.

    For E2EE messages, the server doesn't decrypt the content but simply
    forwards it to the recipient along with the E2EE metadata.

    Args:
        payload: Private message request payload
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

        sender_username = context.current_session.username
        if sender_username is None:
            logger.warning(
                f"Sender username is None for user {sender_id}, this should not happen. Using 'Unknown User' instead."
            )
            sender_username = "Unknown User"

        recipient_id = UserId(payload.recipient_user_id)

        # Verify recipient exists
        recipient = await context.storage.get_user_by_user_id(recipient_id)
        if not recipient:
            await context.communicator.send_response(
                MessageType.ERROR_RESPONSE,
                ErrorResponsePayload(
                    error_code=ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR,
                    error_message=f"Recipient with ID {payload.recipient_user_id} not found",
                ),
            )
            return

        # Store the message in the database
        message = await context.storage.create_private_chat_message(
            sender_user_id=sender_id,
            recipient_user_id=recipient_id,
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
            MessageType.PRIVATE_CHAT_MESSAGE_SENT_ACK,
            PrivateChatMessageSentAckPayload(
                status_message="Message sent successfully",
                server_message_id=message.message_id,
                client_message_id=payload.client_message_id,
                message_timestamp=datetime.now(UTC),
            ),
        )

        # Deliver message to recipient if online
        recipient_session = context.session_manager.get_session_by_user_id(
            str(recipient_id)
        )
        if recipient_session:
            # Recipient is online, deliver immediately
            await context.communicator.broadcast_to_specific_users(
                [UserId(recipient_id)],
                MessageType.RECEIVE_PRIVATE_CHAT_MESSAGE_NOTIFICATION,
                ReceivePrivateChatMessageNotificationPayload(
                    server_message_id=message.message_id,
                    sender_user_id=str(sender_id),
                    sender_username=sender_username,
                    content=payload.content,
                    message_timestamp=message.created_at,
                ),
            )
            logger.info(
                f"Message from {sender_username} to {recipient.username} delivered immediately"
            )
        else:
            # Recipient is offline, message will be delivered when they come online
            logger.info(
                f"Message from {sender_username} to {recipient.username} stored for later delivery due to recipient being offline"
            )

    except Exception as e:
        logger.error(f"Error handling send private message request: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.SERVER_UNAVAILABLE,  # TODO: add a better error code
                error_message=f"Internal server error: {str(e)}",
            ),
        )


async def handle_recall_private_chat_message_request(
    payload: RecallPrivateChatMessageRequestPayload, context: HandlerContext
) -> None:
    """
    Handle requests to recall a private chat message.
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

        # TODO: check if message is within the recall window

        # Check if recipient is online
        recipient_session = context.session_manager.get_session_by_user_id(
            str(payload.recipient_user_id)
        )
        # If recipient is  online, we need to broadcast the recall notification
        if recipient_session:
            # broadcast the recall notification to the recipient
            await context.communicator.broadcast_to_specific_users(
                [UserId(payload.recipient_user_id)],
                MessageType.RECEIVE_PRIVATE_CHAT_MESSAGE_RECALL_NOTIFICATION,
                ReceivePrivateChatMessageRecallNotificationPayload(
                    server_message_id_to_recall=payload.server_message_id_to_recall,
                    recalled_by_user_id=str(context.current_session.user_id),
                    chat_partner_user_id=str(payload.recipient_user_id),
                    recall_timestamp=datetime.now(UTC),
                ),
            )

        # Delete the message from the database
        success = (
            await context.storage.delete_private_chat_message(
                message_id=payload.server_message_id_to_recall,
            ),
        )

        if not success:
            await context.communicator.send_response(
                MessageType.PRIVATE_CHAT_MESSAGE_RECALLED_ACK,
                PrivateChatMessageRecallAckPayload(
                    status=False,
                    status_message="Message not found",
                    recalled_server_message_id=payload.server_message_id_to_recall,
                    client_recall_request_id=payload.client_recall_request_id
                    if payload.client_recall_request_id
                    else "",
                ),
            )
            return

        # send the ack to the sender
        await context.communicator.send_response(
            MessageType.PRIVATE_CHAT_MESSAGE_RECALLED_ACK,
            PrivateChatMessageRecallAckPayload(
                status=True,
                status_message="Message recalled successfully",
                recalled_server_message_id=payload.server_message_id_to_recall,
                client_recall_request_id=payload.client_recall_request_id
                if payload.client_recall_request_id
                else "",
            ),
        )

    except Exception as e:
        logger.error(f"Error handling recall private chat message request: {str(e)}")
        await context.communicator.send_response(
            MessageType.ERROR_RESPONSE,
            ErrorResponsePayload(
                error_code=ErrorCode.SERVER_UNAVAILABLE,  # TODO: add a better error code
                error_message=f"Internal server error: {str(e)}",
            ),
        )
