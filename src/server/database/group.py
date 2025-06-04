import uuid
from datetime import UTC, datetime
from typing import List, Optional

import aiosqlite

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

# --- Group Operations ---


async def create_group(
    db: aiosqlite.Connection,
    group_name: str,
    creator_user_id: UserId,
    group_description: Optional[str] = None,
) -> Optional[Group]:
    """
    Create a new group with the given name and creator.

    Args:
        db: Database connection
        group_name: Name of the group
        creator_user_id: User ID of the group creator
        group_description: Optional description of the group

    Returns:
        Group model if successful, None otherwise
    """
    try:
        group_id = Group.generate_group_id()
        created_at = datetime.now(UTC)

        await db.execute(
            """
            INSERT INTO groups (group_id, group_name, group_description, creator_user_id, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (group_id, group_name, group_description, str(creator_user_id), created_at),
        )

        # Add the creator as the first member
        await add_group_member(db, group_id, creator_user_id)

        await db.commit()

        return Group(
            group_id=group_id,
            group_name=group_name,
            group_description=group_description,
            creator_user_id=creator_user_id,
            created_at=created_at,
        )
    except Exception as e:
        logger.error(f"Error creating group: {str(e)}")
        await db.rollback()
        return None


async def get_group_by_id(
    db: aiosqlite.Connection, group_id: GroupId
) -> Optional[Group]:
    """
    Retrieve a group by its group_id.

    Args:
        db: Database connection
        group_id: Group ID to look up

    Returns:
        Group model if found, None otherwise
    """
    try:
        cursor = await db.execute(
            """
            SELECT group_id, group_name, group_description, creator_user_id, created_at
            FROM groups
            WHERE group_id = ?
            """,
            (str(group_id),),
        )
        row = await cursor.fetchone()

        if row:
            return Group(
                group_id=GroupId(row[0]),
                group_name=row[1],
                group_description=row[2],
                creator_user_id=UserId(row[3]),
                created_at=row[4],
            )
        return None
    except Exception as e:
        logger.error(f"Error getting group by ID {group_id}: {str(e)}")
        return None


async def update_group_info(
    db: aiosqlite.Connection,
    group_id: GroupId,
    group_name: Optional[str] = None,
    group_description: Optional[str] = None,
) -> bool:
    """
    Update group information.

    Args:
        db: Database connection
        group_id: Group ID to update
        group_name: New group name (if provided)
        group_description: New group description (if provided)

    Returns:
        True if successful, False otherwise
    """
    try:
        # Build dynamic query based on what fields are provided
        updates = []
        params = []

        if group_name is not None:
            updates.append("group_name = ?")
            params.append(group_name)

        if group_description is not None:
            updates.append("group_description = ?")
            params.append(group_description)

        if not updates:
            return True  # Nothing to update

        params.append(str(group_id))

        query = f"UPDATE groups SET {', '.join(updates)} WHERE group_id = ?"

        cursor = await db.execute(query, params)
        await db.commit()

        return cursor.rowcount > 0
    except Exception as e:
        logger.error(f"Error updating group {group_id}: {str(e)}")
        await db.rollback()
        return False


async def get_groups_for_user(db: aiosqlite.Connection, user_id: UserId) -> List[dict]:
    """
    Get all groups that a user is a member of with basic info.

    Args:
        db: Database connection
        user_id: User ID to get groups for

    Returns:
        List of dictionaries containing group info
    """
    try:
        cursor = await db.execute(
            """
            SELECT g.group_id, g.group_name, g.group_description,
                   (SELECT content FROM group_chat_messages gcm 
                    WHERE gcm.group_id = g.group_id AND gcm.status = 'ACTIVE'
                    ORDER BY gcm.created_at DESC LIMIT 1) as last_message_snippet,
                   (SELECT COUNT(*) FROM group_chat_messages gcm2
                    WHERE gcm2.group_id = g.group_id AND gcm2.status = 'ACTIVE') as total_message_count
            FROM groups g
            JOIN group_members gm ON g.group_id = gm.group_id
            WHERE gm.user_id = ?
            ORDER BY g.group_name
            """,
            (str(user_id),),
        )
        rows = await cursor.fetchall()

        groups = []
        for row in rows:
            groups.append(
                {
                    "group_id": row[0],
                    "group_name": row[1],
                    "group_description": row[2],
                    "last_message_snippet": row[3] or "",
                    "total_message_count": row[4] or 0,
                }
            )

        return groups
    except Exception as e:
        logger.error(f"Error getting groups for user {user_id}: {str(e)}")
        return []


async def get_all_groups(db: aiosqlite.Connection) -> List[dict]:
    """
    Get all groups on the server with basic info.

    Args:
        db: Database connection

    Returns:
        List of dictionaries containing group info
    """
    try:
        cursor = await db.execute(
            """
            SELECT g.group_id, g.group_name, g.group_description,
                   (SELECT content FROM group_chat_messages gcm 
                    WHERE gcm.group_id = g.group_id AND gcm.status = 'ACTIVE'
                    ORDER BY gcm.created_at DESC LIMIT 1) as last_message_snippet
            FROM groups g
            ORDER BY g.group_name
            """,
        )
        rows = await cursor.fetchall()

        groups = []
        for row in rows:
            groups.append(
                {
                    "group_id": row[0],
                    "group_name": row[1],
                    "group_description": row[2],
                    "last_message_snippet": row[3] or "",
                }
            )

        return groups
    except Exception as e:
        logger.error(f"Error getting all groups: {str(e)}")
        return []


# --- Group Member Operations ---


async def add_group_member(
    db: aiosqlite.Connection,
    group_id: GroupId,
    user_id: UserId,
    role: Optional[GroupUserRole] = None,
) -> Optional[GroupMember]:
    """
    Add a user to a group.

    Args:
        db: Database connection
        group_id: Group ID to add user to
        user_id: User ID to add
        role: Optional role for the user in the group (defaults to MEMBER or ADMIN if creator)

    Returns:
        GroupMember model if successful, None otherwise
    """
    try:
        joined_at = datetime.now(UTC)

        # If role is not provided, determine based on creator status
        if role is None:
            # Check if this is the creator (first member) of the group
            cursor = await db.execute(
                """
                SELECT creator_user_id FROM groups
                WHERE group_id = ?
                """,
                (str(group_id),),
            )
            row = await cursor.fetchone()

            role = (
                GroupUserRole.ADMIN
                if row and row[0] == str(user_id)
                else GroupUserRole.MEMBER
            )

        await db.execute(
            """
            INSERT INTO group_members (group_id, user_id, joined_at, role)
            VALUES (?, ?, ?, ?)
            """,
            (str(group_id), str(user_id), joined_at, role.value),
        )

        await db.commit()

        return GroupMember(
            group_id=group_id,
            user_id=user_id,
            joined_at=joined_at,
            role=role,
        )
    except Exception as e:
        logger.error(f"Error adding user {user_id} to group {group_id}: {str(e)}")
        await db.rollback()
        return None


async def remove_group_member(
    db: aiosqlite.Connection, group_id: GroupId, user_id: UserId
) -> bool:
    """
    Remove a user from a group.

    Args:
        db: Database connection
        group_id: Group ID to remove user from
        user_id: User ID to remove

    Returns:
        True if successful, False otherwise
    """
    try:
        cursor = await db.execute(
            """
            DELETE FROM group_members
            WHERE group_id = ? AND user_id = ?
            """,
            (str(group_id), str(user_id)),
        )
        await db.commit()

        return cursor.rowcount > 0
    except Exception as e:
        logger.error(f"Error removing user {user_id} from group {group_id}: {str(e)}")
        await db.rollback()
        return False


async def is_user_in_group(
    db: aiosqlite.Connection, group_id: GroupId, user_id: UserId
) -> bool:
    """
    Check if a user is a member of a group.

    Args:
        db: Database connection
        group_id: Group ID to check
        user_id: User ID to check

    Returns:
        True if user is in group, False otherwise
    """
    try:
        cursor = await db.execute(
            """
            SELECT 1 FROM group_members
            WHERE group_id = ? AND user_id = ?
            """,
            (str(group_id), str(user_id)),
        )
        row = await cursor.fetchone()
        return row is not None
    except Exception as e:
        logger.error(f"Error checking user {user_id} in group {group_id}: {str(e)}")
        return False


async def get_group_members(
    db: aiosqlite.Connection, group_id: GroupId
) -> List[GroupMember]:
    """
    Get all members of a group.

    Args:
        db: Database connection
        group_id: Group ID to get members for

    Returns:
        List of GroupMember models
    """
    try:
        cursor = await db.execute(
            """
            SELECT group_id, user_id, joined_at, role
            FROM group_members
            WHERE group_id = ?
            ORDER BY joined_at
            """,
            (str(group_id),),
        )
        rows = await cursor.fetchall()

        members = []
        for row in rows:
            members.append(
                GroupMember(
                    group_id=GroupId(row[0]),
                    user_id=UserId(row[1]),
                    joined_at=row[2],
                    role=GroupUserRole(row[3]),
                )
            )

        return members
    except Exception as e:
        logger.error(f"Error getting members for group {group_id}: {str(e)}")
        return []


# --- Group Chat Message Operations ---


async def create_group_chat_message(
    db: aiosqlite.Connection,
    group_id: GroupId,
    sender_user_id: UserId,
    content: str,
    message_id: Optional[str] = None,
) -> Optional[GroupChatMessage]:
    """
    Create a new group chat message.

    Args:
        db: Database connection
        group_id: Group ID where the message is sent
        sender_user_id: User ID of the sender
        content: Text content of the message
        message_id: Optional message ID (generated if not provided)

    Returns:
        GroupChatMessage model if successful, None otherwise
    """
    try:
        if message_id is None:
            message_id = f"grp_msg_{uuid.uuid4().hex[:12]}"

        created_at = datetime.now(UTC)

        await db.execute(
            """
            INSERT INTO group_chat_messages (message_id, group_id, sender_user_id, content, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                message_id,
                str(group_id),
                str(sender_user_id),
                content,
                GroupChatMessageStatus.ACTIVE.value,
                created_at,
            ),
        )

        await db.commit()

        return GroupChatMessage(
            message_id=message_id,
            group_id=group_id,
            sender_user_id=sender_user_id,
            content=content,
            status=GroupChatMessageStatus.ACTIVE,
            created_at=created_at,
        )
    except Exception as e:
        logger.error(f"Error creating group chat message: {str(e)}")
        await db.rollback()
        return None


async def get_group_chat_message_by_id(
    db: aiosqlite.Connection, message_id: str
) -> Optional[GroupChatMessage]:
    """
    Retrieve a group chat message by its message ID.

    Args:
        db: Database connection
        message_id: Message ID to look up

    Returns:
        GroupChatMessage model if found, None otherwise
    """
    try:
        cursor = await db.execute(
            """
            SELECT message_id, group_id, sender_user_id, content, status, created_at, recalled_at
            FROM group_chat_messages
            WHERE message_id = ?
            """,
            (message_id,),
        )
        row = await cursor.fetchone()

        if row:
            return GroupChatMessage(
                message_id=row[0],
                group_id=GroupId(row[1]),
                sender_user_id=UserId(row[2]),
                content=row[3],
                status=GroupChatMessageStatus(row[4]),
                created_at=row[5],
                recalled_at=row[6],
            )
        return None
    except Exception as e:
        logger.error(f"Error getting group chat message by ID {message_id}: {str(e)}")
        return None


async def recall_group_chat_message(
    db: aiosqlite.Connection, message_id: str, user_id: UserId
) -> bool:
    """
    Recall a group chat message (mark as recalled).

    Args:
        db: Database connection
        message_id: Message ID to recall
        user_id: User ID requesting the recall (must be the sender)

    Returns:
        True if successful, False otherwise
    """
    try:
        recalled_at = datetime.now(UTC)

        cursor = await db.execute(
            """
            UPDATE group_chat_messages
            SET status = ?, recalled_at = ?
            WHERE message_id = ? AND sender_user_id = ? AND status = ?
            """,
            (
                GroupChatMessageStatus.RECALLED.value,
                recalled_at,
                message_id,
                str(user_id),
                GroupChatMessageStatus.ACTIVE.value,
            ),
        )
        await db.commit()

        return cursor.rowcount > 0
    except Exception as e:
        logger.error(f"Error recalling group chat message {message_id}: {str(e)}")
        await db.rollback()
        return False


async def get_group_chat_messages(
    db: aiosqlite.Connection,
    group_id: GroupId,
    limit: Optional[int] = None,
    offset: Optional[int] = None,
    before_timestamp: Optional[datetime] = None,
) -> List[GroupChatMessage]:
    """
    Retrieve group chat messages for a group.

    Args:
        db: Database connection
        group_id: Group ID to get messages for
        limit: Optional limit on number of messages returned
        offset: Optional offset for pagination
        before_timestamp: Optional timestamp to get messages before this time

    Returns:
        List of GroupChatMessage models
    """
    try:
        query = """
            SELECT message_id, group_id, sender_user_id, content, status, created_at, recalled_at
            FROM group_chat_messages
            WHERE group_id = ?
        """
        params = [str(group_id)]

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

        messages = []
        for row in rows:
            messages.append(
                GroupChatMessage(
                    message_id=row[0],
                    group_id=GroupId(row[1]),
                    sender_user_id=UserId(row[2]),
                    content=row[3],
                    status=GroupChatMessageStatus(row[4]),
                    created_at=row[5],
                    recalled_at=row[6],
                )
            )

        return messages
    except Exception as e:
        logger.error(
            f"Error getting group chat messages for group {group_id}: {str(e)}"
        )
        return []
