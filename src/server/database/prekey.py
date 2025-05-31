from datetime import UTC, datetime
from typing import List, Optional

import aiosqlite

from src.common.logger import logger
from src.common.models import (
    OneTimePreKeyId,
    OTPKeyStatus,
    SignedPreKeyId,
    StoredOneTimePreKey,
    StoredSignedPreKey,
    UserId,
)


async def create_signed_pre_key(
    db: aiosqlite.Connection,
    user_id: UserId,
    key_id: SignedPreKeyId,
    b64_public_key: str,
    signature: str,
) -> Optional[StoredSignedPreKey]:
    """
    Create a new signed pre-key in the database.

    Args:
        db: Database connection
        user_id: User ID owning this key
        key_id: Client-generated ID for this signed pre-key
        b64_public_key: Base64 encoded X25519 public key
        signature: Base64 encoded signature of public key by user's identity key

    Returns:
        StoredSignedPreKey object if successful, None otherwise
    """
    try:
        created_at = datetime.now(UTC)

        query = """
            INSERT INTO signed_pre_keys (user_id, key_id, b64_public_key, signature, created_at)
            VALUES (?, ?, ?, ?, ?)
        """
        cursor = await db.execute(
            query, (str(user_id), int(key_id), b64_public_key, signature, created_at)
        )
        await db.commit()

        spk = StoredSignedPreKey(
            id=cursor.lastrowid,
            user_id=user_id,
            key_id=key_id,
            b64_public_key=b64_public_key,
            signature=signature,
            created_at=created_at,
        )
        logger.info(f"Created signed pre-key {key_id} for user {user_id}")
        return spk

    except aiosqlite.IntegrityError as e:
        logger.error(f"Failed to create signed pre-key for user {user_id}: {str(e)}")
        await db.rollback()
        return None
    except Exception as e:
        logger.error(
            f"Unexpected error creating signed pre-key for user {user_id}: {str(e)}"
        )
        await db.rollback()
        return None


async def get_signed_pre_key_by_user_id(
    db: aiosqlite.Connection, user_id: UserId
) -> Optional[StoredSignedPreKey]:
    """
    Retrieve the most recent signed pre-key for a user.

    Args:
        db: Database connection
        user_id: User ID to look up

    Returns:
        StoredSignedPreKey object if found, None otherwise
    """
    try:
        query = """
            SELECT id, user_id, key_id, b64_public_key, signature, created_at 
            FROM signed_pre_keys 
            WHERE user_id = ? 
            ORDER BY created_at DESC 
            LIMIT 1
        """
        async with db.execute(query, (str(user_id),)) as cursor:
            row = await cursor.fetchone()
            if row:
                return StoredSignedPreKey(
                    id=row[0],
                    user_id=UserId(row[1]),
                    key_id=SignedPreKeyId(row[2]),
                    b64_public_key=row[3],
                    signature=row[4],
                    created_at=row[5],
                )
            return None
    except Exception as e:
        logger.error(f"Error retrieving signed pre-key for user {user_id}: {str(e)}")
        return None


async def get_signed_pre_key_by_key_id(
    db: aiosqlite.Connection, user_id: UserId, key_id: SignedPreKeyId
) -> Optional[StoredSignedPreKey]:
    """
    Retrieve a specific signed pre-key by user_id and key_id.

    Args:
        db: Database connection
        user_id: User ID owning the key
        key_id: The specific key ID to retrieve

    Returns:
        StoredSignedPreKey object if found, None otherwise
    """
    try:
        query = """
            SELECT id, user_id, key_id, b64_public_key, signature, created_at 
            FROM signed_pre_keys 
            WHERE user_id = ? AND key_id = ?
        """
        async with db.execute(query, (str(user_id), int(key_id))) as cursor:
            row = await cursor.fetchone()
            if row:
                return StoredSignedPreKey(
                    id=row[0],
                    user_id=UserId(row[1]),
                    key_id=SignedPreKeyId(row[2]),
                    b64_public_key=row[3],
                    signature=row[4],
                    created_at=row[5],
                )
            return None
    except Exception as e:
        logger.error(
            f"Error retrieving signed pre-key {key_id} for user {user_id}: {str(e)}"
        )
        return None


async def delete_signed_pre_key(
    db: aiosqlite.Connection, user_id: UserId, key_id: SignedPreKeyId
) -> bool:
    """
    Delete a signed pre-key.

    Args:
        db: Database connection
        user_id: User ID owning the key
        key_id: The key ID to delete

    Returns:
        True if successful, False otherwise
    """
    try:
        query = "DELETE FROM signed_pre_keys WHERE user_id = ? AND key_id = ?"
        cursor = await db.execute(query, (str(user_id), int(key_id)))
        await db.commit()

        if cursor.rowcount > 0:
            logger.info(f"Deleted signed pre-key {key_id} for user {user_id}")
            return True
        else:
            logger.warning(
                f"No signed pre-key {key_id} found for user {user_id} to delete"
            )
            return False
    except Exception as e:
        logger.error(
            f"Error deleting signed pre-key {key_id} for user {user_id}: {str(e)}"
        )
        await db.rollback()
        return False


async def create_one_time_pre_key(
    db: aiosqlite.Connection,
    user_id: UserId,
    key_id: OneTimePreKeyId,
    b64_public_key: str,
) -> Optional[StoredOneTimePreKey]:
    """
    Create a new one-time pre-key in the database.

    Args:
        db: Database connection
        user_id: User ID owning this key
        key_id: Client-generated ID for this one-time pre-key
        b64_public_key: Base64 encoded X25519 public key

    Returns:
        StoredOneTimePreKey object if successful, None otherwise
    """
    try:
        created_at = datetime.now(UTC)

        query = """
            INSERT INTO one_time_pre_keys (user_id, key_id, b64_public_key, status, created_at)
            VALUES (?, ?, ?, ?, ?)
        """
        cursor = await db.execute(
            query,
            (
                str(user_id),
                int(key_id),
                b64_public_key,
                OTPKeyStatus.ACTIVE.value,
                created_at,
            ),
        )
        await db.commit()

        otpk = StoredOneTimePreKey(
            id=cursor.lastrowid,
            user_id=user_id,
            key_id=key_id,
            b64_public_key=b64_public_key,
            status=OTPKeyStatus.ACTIVE,
            created_at=created_at,
        )
        logger.info(f"Created one-time pre-key {key_id} for user {user_id}")
        return otpk

    except aiosqlite.IntegrityError as e:
        logger.error(f"Failed to create one-time pre-key for user {user_id}: {str(e)}")
        await db.rollback()
        return None
    except Exception as e:
        logger.error(
            f"Unexpected error creating one-time pre-key for user {user_id}: {str(e)}"
        )
        await db.rollback()
        return None


async def create_one_time_pre_keys_batch(
    db: aiosqlite.Connection,
    user_id: UserId,
    keys: List[tuple[OneTimePreKeyId, str]],
) -> List[StoredOneTimePreKey]:
    """
    Create multiple one-time pre-keys in a single transaction.

    Args:
        db: Database connection
        user_id: User ID owning these keys
        keys: List of tuples containing (key_id, b64_public_key)

    Returns:
        List of StoredOneTimePreKey objects that were successfully created
    """
    if not keys:
        return []

    created_keys = []
    created_at = datetime.now(UTC)

    try:
        query = """
            INSERT INTO one_time_pre_keys (user_id, key_id, b64_public_key, status, created_at)
            VALUES (?, ?, ?, ?, ?)
        """

        for key_id, b64_public_key in keys:
            try:
                cursor = await db.execute(
                    query,
                    (
                        str(user_id),
                        int(key_id),
                        b64_public_key,
                        OTPKeyStatus.ACTIVE.value,
                        created_at,
                    ),
                )

                otpk = StoredOneTimePreKey(
                    id=cursor.lastrowid,
                    user_id=user_id,
                    key_id=key_id,
                    b64_public_key=b64_public_key,
                    status=OTPKeyStatus.ACTIVE,
                    created_at=created_at,
                )
                created_keys.append(otpk)
            except aiosqlite.IntegrityError:
                logger.warning(
                    f"Duplicate one-time pre-key {key_id} for user {user_id}, skipping"
                )
                continue

        await db.commit()
        logger.info(f"Created {len(created_keys)} one-time pre-keys for user {user_id}")
        return created_keys

    except Exception as e:
        logger.error(f"Error creating one-time pre-keys for user {user_id}: {str(e)}")
        await db.rollback()
        return created_keys  # Return any that were created before the error


async def get_active_one_time_pre_key(
    db: aiosqlite.Connection, user_id: UserId
) -> Optional[StoredOneTimePreKey]:
    """
    Retrieve and mark as used an active one-time pre-key for a user.

    Args:
        db: Database connection
        user_id: User ID to look up

    Returns:
        StoredOneTimePreKey object if found, None otherwise
    """
    try:
        # Get an active one-time pre-key
        query = """
            SELECT id, user_id, key_id, b64_public_key, status, created_at 
            FROM one_time_pre_keys 
            WHERE user_id = ? AND status = ? 
            ORDER BY created_at ASC 
            LIMIT 1
        """
        async with db.execute(
            query, (str(user_id), OTPKeyStatus.ACTIVE.value)
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return None

            # Mark it as used
            update_query = "UPDATE one_time_pre_keys SET status = ? WHERE id = ?"
            await db.execute(update_query, (OTPKeyStatus.USED.value, row[0]))
            await db.commit()

            otpk = StoredOneTimePreKey(
                id=row[0],
                user_id=UserId(row[1]),
                key_id=OneTimePreKeyId(row[2]),
                b64_public_key=row[3],
                status=OTPKeyStatus.USED,  # Mark as used in returned object
                created_at=row[5],
            )
            logger.info(
                f"Retrieved and marked one-time pre-key {otpk.key_id} as used for user {user_id}"
            )
            return otpk

    except Exception as e:
        logger.error(f"Error retrieving one-time pre-key for user {user_id}: {str(e)}")
        await db.rollback()
        return None


async def get_one_time_pre_keys_by_user_id(
    db: aiosqlite.Connection, user_id: UserId, status: Optional[OTPKeyStatus] = None
) -> List[StoredOneTimePreKey]:
    """
    Retrieve all one-time pre-keys for a user, optionally filtered by status.

    Args:
        db: Database connection
        user_id: User ID to look up
        status: Optional status filter

    Returns:
        List of StoredOneTimePreKey objects
    """
    try:
        if status:
            query = """
                SELECT id, user_id, key_id, b64_public_key, status, created_at 
                FROM one_time_pre_keys 
                WHERE user_id = ? AND status = ?
                ORDER BY created_at ASC
            """
            async with db.execute(query, (str(user_id), status.value)) as cursor:
                rows = await cursor.fetchall()
        else:
            query = """
                SELECT id, user_id, key_id, b64_public_key, status, created_at 
                FROM one_time_pre_keys 
                WHERE user_id = ?
                ORDER BY created_at ASC
            """
            async with db.execute(query, (str(user_id),)) as cursor:
                rows = await cursor.fetchall()

        keys = []
        for row in rows:
            keys.append(
                StoredOneTimePreKey(
                    id=row[0],
                    user_id=UserId(row[1]),
                    key_id=OneTimePreKeyId(row[2]),
                    b64_public_key=row[3],
                    status=OTPKeyStatus(row[4]),
                    created_at=row[5],
                )
            )
        return keys

    except Exception as e:
        logger.error(f"Error retrieving one-time pre-keys for user {user_id}: {str(e)}")
        return []


async def count_active_one_time_pre_keys(
    db: aiosqlite.Connection, user_id: UserId
) -> int:
    """
    Count the number of active one-time pre-keys for a user.

    Args:
        db: Database connection
        user_id: User ID to count keys for

    Returns:
        Number of active one-time pre-keys
    """
    try:
        query = """
            SELECT COUNT(*) FROM one_time_pre_keys 
            WHERE user_id = ? AND status = ?
        """
        async with db.execute(
            query, (str(user_id), OTPKeyStatus.ACTIVE.value)
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0
    except Exception as e:
        logger.error(f"Error counting one-time pre-keys for user {user_id}: {str(e)}")
        return 0


async def delete_used_one_time_pre_keys(
    db: aiosqlite.Connection, user_id: UserId
) -> int:
    """
    Delete all used one-time pre-keys for a user.

    Args:
        db: Database connection
        user_id: User ID to clean up keys for

    Returns:
        Number of keys deleted
    """
    try:
        query = "DELETE FROM one_time_pre_keys WHERE user_id = ? AND status = ?"
        cursor = await db.execute(query, (str(user_id), OTPKeyStatus.USED.value))
        await db.commit()

        deleted_count = cursor.rowcount
        logger.info(
            f"Deleted {deleted_count} used one-time pre-keys for user {user_id}"
        )
        return deleted_count
    except Exception as e:
        logger.error(
            f"Error deleting used one-time pre-keys for user {user_id}: {str(e)}"
        )
        await db.rollback()
        return 0
