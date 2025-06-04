import uuid
from datetime import UTC, datetime
from typing import List, Optional

import aiosqlite

from src.common.logger import logger
from src.common.models import (
    MessageContent,
    PrivateChatMessage,
    PrivateChatMessageStatus,
    RatchetHeader,
    UserId,
)


def _generate_message_id() -> str:
    """
    Generate a unique message ID.

    Returns:
        Unique message ID string
    """
    return f"msg_{uuid.uuid4().hex[:16]}"


def _message_content_to_db_fields(content: MessageContent) -> dict:
    """
    Convert MessageContent to database fields.

    Args:
        content: MessageContent object to convert

    Returns:
        Dictionary of database fields
    """
    fields = {
        "content_type": content.type,
        "content_body": content.body,
        "sender_identity_public_key": content.sender_identity_public_key,
        "sender_ephemeral_public_key": content.sender_ephemeral_public_key,
        "recipient_signed_pre_key_id": content.recipient_signed_pre_key_id,
        "recipient_one_time_pre_key_id": content.recipient_one_time_pre_key_id,
        "ratchet_header_sender_ratchet_public_key": None,
        "ratchet_header_message_number_in_chain": None,
        "ratchet_header_previous_message_number_in_chain": None,
    }

    if content.ratchet_header:
        fields.update(
            {
                "ratchet_header_sender_ratchet_public_key": content.ratchet_header.sender_ratchet_public_key,
                "ratchet_header_message_number_in_chain": content.ratchet_header.message_number_in_chain,
                "ratchet_header_previous_message_number_in_chain": content.ratchet_header.previous_message_number_in_chain,
            }
        )

    return fields


def _db_row_to_message_content(row: dict) -> MessageContent:
    """
    Convert database row to MessageContent object.

    Args:
        row: Database row as dictionary

    Returns:
        MessageContent object
    """
    ratchet_header = None
    if row["ratchet_header_sender_ratchet_public_key"]:
        ratchet_header = RatchetHeader(
            sender_ratchet_public_key=row["ratchet_header_sender_ratchet_public_key"],
            message_number_in_chain=row["ratchet_header_message_number_in_chain"],
            previous_message_number_in_chain=row[
                "ratchet_header_previous_message_number_in_chain"
            ],
        )

    return MessageContent(
        type=row["content_type"],
        body=row["content_body"],
        sender_identity_public_key=row["sender_identity_public_key"],
        sender_ephemeral_public_key=row["sender_ephemeral_public_key"],
        recipient_signed_pre_key_id=row["recipient_signed_pre_key_id"],
        recipient_one_time_pre_key_id=row["recipient_one_time_pre_key_id"],
        ratchet_header=ratchet_header,
    )


def _db_row_to_private_chat_message(row: dict) -> PrivateChatMessage:
    """
    Convert database row to PrivateChatMessage object.

    Args:
        row: Database row as dictionary

    Returns:
        PrivateChatMessage object
    """
    content = _db_row_to_message_content(row)

    # Parse recalled_at if it exists
    recalled_at = None
    if row.get("recalled_at"):
        recalled_at = datetime.fromisoformat(row["recalled_at"]).replace(tzinfo=UTC)

    return PrivateChatMessage(
        id=row["id"],
        message_id=row["message_id"],
        sender_user_id=UserId(row["sender_user_id"]),
        recipient_user_id=UserId(row["recipient_user_id"]),
        content=content,
        status=row["status"],
        created_at=datetime.fromisoformat(row["created_at"]).replace(tzinfo=UTC),
        recalled_at=recalled_at,
    )


async def create_private_chat_message(
    db: aiosqlite.Connection,
    sender_user_id: UserId,
    recipient_user_id: UserId,
    content: MessageContent,
    message_id: Optional[str] = None,
) -> Optional[PrivateChatMessage]:
    """
    Create a new private chat message.

    Args:
        db: Database connection
        sender_user_id: User ID of the sender
        recipient_user_id: User ID of the recipient
        content: Message content
        message_id: Optional message ID (generated if not provided)

    Returns:
        PrivateChatMessage object if successful, None otherwise
    """
    try:
        if message_id is None:
            message_id = _generate_message_id()

        created_at = datetime.now(UTC)
        content_fields = _message_content_to_db_fields(content)

        cursor = await db.execute(
            """
            INSERT INTO private_chat_messages (
                message_id, sender_user_id, recipient_user_id,
                content_type, content_body,
                sender_identity_public_key, sender_ephemeral_public_key,
                recipient_signed_pre_key_id, recipient_one_time_pre_key_id,
                ratchet_header_sender_ratchet_public_key,
                ratchet_header_message_number_in_chain,
                ratchet_header_previous_message_number_in_chain,
                status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                message_id,
                str(sender_user_id),
                str(recipient_user_id),
                content_fields["content_type"],
                content_fields["content_body"],
                content_fields["sender_identity_public_key"],
                content_fields["sender_ephemeral_public_key"],
                content_fields["recipient_signed_pre_key_id"],
                content_fields["recipient_one_time_pre_key_id"],
                content_fields["ratchet_header_sender_ratchet_public_key"],
                content_fields["ratchet_header_message_number_in_chain"],
                content_fields["ratchet_header_previous_message_number_in_chain"],
                PrivateChatMessageStatus.ACTIVE,
                created_at.isoformat(),
            ),
        )

        await db.commit()

        # Return the created message
        return PrivateChatMessage(
            id=cursor.lastrowid,
            message_id=message_id,
            sender_user_id=sender_user_id,
            recipient_user_id=recipient_user_id,
            content=content,
            status=PrivateChatMessageStatus.ACTIVE,
            created_at=created_at,
        )

    except Exception as e:
        logger.error(f"Error creating private chat message: {str(e)}")
        return None


async def get_private_chat_message_by_id(
    db: aiosqlite.Connection, message_id: str
) -> Optional[PrivateChatMessage]:
    """
    Retrieve a private chat message by its message ID.

    Args:
        db: Database connection
        message_id: Message ID to look up

    Returns:
        PrivateChatMessage object if found, None otherwise
    """
    try:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT * FROM private_chat_messages WHERE message_id = ?
        """,
            (message_id,),
        )

        row = await cursor.fetchone()
        if row:
            return _db_row_to_private_chat_message(dict(row))
        return None

    except Exception as e:
        logger.error(f"Error getting private chat message by ID {message_id}: {str(e)}")
        return None


async def get_private_chat_messages_between_users(
    db: aiosqlite.Connection,
    user_id1: UserId,
    user_id2: UserId,
    limit: Optional[int] = None,
    offset: Optional[int] = None,
    before_timestamp: Optional[datetime] = None,
) -> List[PrivateChatMessage]:
    """
    Retrieve private chat messages between two users.

    Args:
        db: Database connection
        user_id1: First user ID
        user_id2: Second user ID
        limit: Optional limit on number of messages returned
        offset: Optional offset for pagination
        before_timestamp: Optional timestamp to get messages before this time

    Returns:
        List of PrivateChatMessage objects
    """
    try:
        db.row_factory = aiosqlite.Row

        query = """
            SELECT * FROM private_chat_messages 
            WHERE (sender_user_id = ? AND recipient_user_id = ?) 
               OR (sender_user_id = ? AND recipient_user_id = ?)
        """
        params = [str(user_id1), str(user_id2), str(user_id2), str(user_id1)]

        if before_timestamp:
            query += " AND created_at < ?"
            params.append(before_timestamp.isoformat())

        query += " ORDER BY created_at DESC"

        if limit:
            query += " LIMIT ?"
            params.append(str(limit))

        if offset:
            query += " OFFSET ?"
            params.append(str(offset))

        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()

        return [_db_row_to_private_chat_message(dict(row)) for row in rows]

    except Exception as e:
        logger.error(
            f"Error getting messages between users {user_id1} and {user_id2}: {str(e)}"
        )
        return []


async def get_private_chat_messages_for_user(
    db: aiosqlite.Connection,
    user_id: UserId,
    limit: Optional[int] = None,
    offset: Optional[int] = None,
    before_timestamp: Optional[datetime] = None,
) -> List[PrivateChatMessage]:
    """
    Retrieve all private chat messages for a user (sent or received).

    Args:
        db: Database connection
        user_id: User ID to get messages for
        limit: Optional limit on number of messages returned
        offset: Optional offset for pagination
        before_timestamp: Optional timestamp to get messages before this time

    Returns:
        List of PrivateChatMessage objects
    """
    try:
        db.row_factory = aiosqlite.Row

        query = """
            SELECT * FROM private_chat_messages 
            WHERE sender_user_id = ? OR recipient_user_id = ?
        """
        params = [str(user_id), str(user_id)]

        if before_timestamp:
            query += " AND created_at < ?"
            params.append(before_timestamp.isoformat())

        query += " ORDER BY created_at DESC"

        if limit:
            query += " LIMIT ?"
            params.append(str(limit))

        if offset:
            query += " OFFSET ?"
            params.append(str(offset))

        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()

        return [_db_row_to_private_chat_message(dict(row)) for row in rows]

    except Exception as e:
        logger.error(f"Error getting messages for user {user_id}: {str(e)}")
        return []


async def delete_private_chat_message(
    db: aiosqlite.Connection, message_id: str
) -> bool:
    """
    Delete a private chat message by its message ID.

    Args:
        db: Database connection
        message_id: Message ID to delete

    Returns:
        True if successful, False otherwise
    """
    try:
        cursor = await db.execute(
            """
            DELETE FROM private_chat_messages WHERE message_id = ?
        """,
            (message_id,),
        )

        await db.commit()
        return cursor.rowcount > 0

    except Exception as e:
        logger.error(f"Error deleting private chat message {message_id}: {str(e)}")
        return False


async def count_private_chat_messages_between_users(
    db: aiosqlite.Connection, user_id1: UserId, user_id2: UserId
) -> int:
    """
    Count the number of private chat messages between two users.

    Args:
        db: Database connection
        user_id1: First user ID
        user_id2: Second user ID

    Returns:
        Number of messages between the users
    """
    try:
        cursor = await db.execute(
            """
            SELECT COUNT(*) FROM private_chat_messages 
            WHERE (sender_user_id = ? AND recipient_user_id = ?) 
               OR (sender_user_id = ? AND recipient_user_id = ?)
        """,
            (str(user_id1), str(user_id2), str(user_id2), str(user_id1)),
        )

        row = await cursor.fetchone()
        return row[0] if row else 0

    except Exception as e:
        logger.error(
            f"Error counting messages between users {user_id1} and {user_id2}: {str(e)}"
        )
        return 0


async def get_recent_conversations_for_user(
    db: aiosqlite.Connection, user_id: UserId, limit: Optional[int] = None
) -> List[dict]:
    """
    Get recent conversations for a user with the last message in each conversation.

    Args:
        db: Database connection
        user_id: User ID to get conversations for
        limit: Optional limit on number of conversations returned

    Returns:
        List of dictionaries containing conversation info with last message
    """
    try:
        db.row_factory = aiosqlite.Row

        query = """
            SELECT 
                CASE 
                    WHEN sender_user_id = ? THEN recipient_user_id 
                    ELSE sender_user_id 
                END as other_user_id,
                MAX(created_at) as last_message_time,
                COUNT(*) as message_count
            FROM private_chat_messages 
            WHERE sender_user_id = ? OR recipient_user_id = ?
            GROUP BY other_user_id
            ORDER BY last_message_time DESC
        """
        params = [str(user_id), str(user_id), str(user_id)]

        if limit:
            query += " LIMIT ?"
            params.append(str(limit))

        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()

        return [dict(row) for row in rows]

    except Exception as e:
        logger.error(f"Error getting recent conversations for user {user_id}: {str(e)}")
        return []


async def recall_private_chat_message(
    db: aiosqlite.Connection, message_id: str, user_id: UserId
) -> bool:
    """
    Recall a private chat message (mark as recalled).

    Args:
        db: Database connection
        message_id: Message ID to recall
        user_id: User ID requesting the recall (must be the sender)

    Returns:
        True if successful, False otherwise
    """
    try:
        # First check if the message exists and was sent by this user
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT * FROM private_chat_messages 
            WHERE message_id = ? AND sender_user_id = ?
        """,
            (message_id, str(user_id)),
        )

        row = await cursor.fetchone()
        if not row:
            logger.warning(
                f"Cannot recall message {message_id}: not found or user {user_id} is not the sender"
            )
            return False

        # Update the message status to RECALLED
        recalled_at = datetime.now(UTC)
        cursor = await db.execute(
            """
            UPDATE private_chat_messages
            SET status = ?, recalled_at = ?
            WHERE message_id = ?
        """,
            (PrivateChatMessageStatus.RECALLED, recalled_at.isoformat(), message_id),
        )

        await db.commit()
        return cursor.rowcount > 0

    except Exception as e:
        logger.error(f"Error recalling private chat message {message_id}: {str(e)}")
        return False
