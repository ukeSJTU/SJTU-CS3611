import asyncio
import random
import string
from datetime import UTC, datetime
from typing import List

import aiosqlite

from src.common.logger import logger
from src.common.models import User
from src.server.database.db_init import initialize_database
from src.server.database.user import create_user


async def seed_user(db: aiosqlite.Connection, count: int) -> List[User]:
    """
    生成指定数量的随机用户数据用于测试或初始化。

    Args:
        db: 数据库连接
        count: 要生成的用户数量

    Returns:
        成功创建的用户对象列表
    """
    created_users = []

    # 预定义的用户名前缀和后缀，用于生成更真实的用户名
    username_prefixes = [
        "user",
        "test",
        "demo",
        "sample",
        "guest",
        "member",
        "player",
        "admin",
        "dev",
        "beta",
        "alpha",
        "temp",
        "mock",
        "fake",
    ]

    # 常用的密码模式（实际使用中应该更复杂）
    password_patterns = [
        "password123",
        "123456",
        "qwerty",
        "admin123",
        "test123",
        "demo123",
        "user123",
        "sample123",
        "guest123",
        "temp123",
    ]

    for i in range(count):
        try:
            # 生成随机用户名
            prefix = random.choice(username_prefixes)
            suffix = "".join(random.choices(string.digits, k=random.randint(2, 4)))
            username = f"{prefix}{suffix}"

            # 为了避免用户名重复，添加时间戳后缀
            timestamp_suffix = str(int(datetime.now(UTC).timestamp()))[-4:]
            username = f"{username}_{timestamp_suffix}"

            # 生成随机密码
            password = random.choice(password_patterns)

            # 随机决定是否生成身份公钥（30% 概率）
            b64_identity_public_key = None
            if random.random() < 0.3:
                # 生成一个模拟的 Base64 编码公钥（实际应用中应该是真实的 Ed25519 公钥）
                random_bytes = (
                    "".join(
                        random.choices(
                            string.ascii_letters + string.digits + "+/", k=43
                        )
                    )
                    + "="
                )
                b64_identity_public_key = random_bytes

            # 创建用户
            user = await create_user(
                db=db,
                username=username,
                password=password,
                b64_identity_public_key=b64_identity_public_key,
            )

            if user:
                created_users.append(user)
                logger.info(f"成功创建种子用户 {i + 1}/{count}: {username}")
            else:
                logger.warning(f"创建种子用户 {i + 1}/{count} 失败: {username}")

        except Exception as e:
            logger.error(f"创建第 {i + 1} 个种子用户时发生错误: {str(e)}")
            continue

    logger.info(f"种子用户创建完成，成功创建 {len(created_users)}/{count} 个用户")
    return created_users


async def seed_user_simple(db: aiosqlite.Connection, count: int) -> List[User]:
    """
    简化版的种子用户生成函数，使用更简单的命名规则。

    Args:
        db: 数据库连接
        count: 要生成的用户数量

    Returns:
        成功创建的用户对象列表
    """
    created_users = []
    existing_users = 0

    for i in range(count):
        try:
            # 简单的用户名生成规则
            username = f"user_{i + 1:04d}"  # user_0001, user_0002, etc.
            password = f"password{i + 1}"  # password1, password2, etc.

            user = await create_user(
                db=db,
                username=username,
                password=password,
                b64_identity_public_key=None,
            )

            if user:
                created_users.append(user)
                logger.info(f"成功创建种子用户: {username}")
            else:
                # Check if this was due to a UNIQUE constraint - the user already exists
                # Since create_user returns None on failure, we need to manually check
                cursor = await db.execute(
                    "SELECT * FROM users WHERE username = ?", (username,)
                )
                existing_user = await cursor.fetchone()
                await cursor.close()

                if existing_user:
                    existing_users += 1
                    logger.info(f"种子用户已存在: {username}")
                else:
                    logger.error(f"创建种子用户 {username} 失败: 原因未知")

        except Exception as e:
            if "UNIQUE constraint failed" in str(e):
                existing_users += 1
                logger.info(f"种子用户已存在: {username}")
            else:
                logger.error(f"创建种子用户 {username} 时发生错误: {str(e)}")
            continue

    logger.info(
        f"简单种子用户创建完成，成功创建 {len(created_users)}/{count} 个用户，已存在 {existing_users} 个用户"
    )
    return created_users


if __name__ == "__main__":

    async def main():
        db_path = "./chat_server.db"

        # 首先初始化数据库
        await initialize_database(db_path)

        # 使用上下文管理器正确管理数据库连接
        async with aiosqlite.connect(db_path) as db:
            await seed_user_simple(db, 5)

    asyncio.run(main())
