"""
Private chat message stress test scenario.

Tests the system's ability to handle concurrent private message sending.
"""

import argparse
import asyncio
import random
import time
from typing import Dict

import aiosqlite

from scripts.seed import seed_user_simple
from scripts.stress.scenarios.base_scenario import StressTestScenario
from src.common.config import ClientConfig
from src.common.logger import logger
from src.common.models import UserId
from src.server.database.db_init import initialize_database
from src.server.database.user import get_user_by_username


class PrivateChatScenario(StressTestScenario):
    """
    Scenario to test private chat message sending under load.

    This scenario:
    1. Creates test users and collects their actual UserIds from database
    2. Has clients log in
    3. Sends private messages between users using real UserIds
    4. Measures message delivery performance
    """

    def __init__(
        self, client_config: ClientConfig, common_args: argparse.Namespace
    ) -> None:
        super().__init__("PrivateChat", client_config, common_args)
        self.db_path = "./chat_server.db"
        self.messages_per_client = getattr(common_args, "messages_per_client", 3)
        self.message_interval_sec = getattr(common_args, "message_interval_sec", 1.0)
        self.login_timeout_sec = getattr(common_args, "login_timeout_sec", 15)

        # Store username to UserID mapping
        self.user_mapping: Dict[str, UserId] = {}

    async def _setup_scenario_specific_data(self) -> None:
        """Setup test users and collect their UserIds for private messaging."""
        logger.info(f"[{self.scenario_name}] Setting up users for private chat...")

        try:
            # Initialize database
            await initialize_database(self.db_path)
            logger.info(
                f"[{self.scenario_name}] Database initialized at {self.db_path}"
            )

            async with aiosqlite.connect(self.db_path) as db:
                # Create test users
                users = await seed_user_simple(db, self.common_args.num_clients)
                logger.info(
                    f"[{self.scenario_name}] Created/verified {len(users)} test users"
                )

                # Verify all users exist in database
                total_users = 0
                cursor = await db.execute("SELECT COUNT(*) FROM users")
                row = await cursor.fetchone()
                if row:
                    total_users = row[0]
                await cursor.close()

                logger.info(
                    f"[{self.scenario_name}] Total users in database: {total_users}"
                )

                if total_users < self.common_args.num_clients:
                    logger.warning(
                        f"[{self.scenario_name}] Not all required users are available. "
                        f"Needed: {self.common_args.num_clients}, Available: {total_users}"
                    )

                # Collect actual UserIds from database
                logger.info(
                    f"[{self.scenario_name}] Collecting UserIds for test users..."
                )
                for i in range(self.common_args.num_clients):
                    username = f"user_{i + 1:04d}"
                    user = await get_user_by_username(db, username)
                    if user:
                        self.user_mapping[username] = user.user_id
                        logger.debug(
                            f"[{self.scenario_name}] User {username} -> {user.user_id}"
                        )
                    else:
                        logger.error(
                            f"[{self.scenario_name}] Failed to find user {username} in database"
                        )

                logger.info(
                    f"[{self.scenario_name}] Collected {len(self.user_mapping)} user mappings"
                )

                if len(self.user_mapping) < 2:
                    logger.error(
                        f"[{self.scenario_name}] Need at least 2 users for private chat, got {len(self.user_mapping)}"
                    )
        except Exception as e:
            logger.error(f"[{self.scenario_name}] Error during setup: {e}")
            raise

    async def _run_single_client_simulation(self, client_id: int) -> None:
        """Simulate private chat activity for one client."""
        # Create a client-specific logger
        client_log = self.get_client_logger(client_id)

        username = f"user_{client_id + 1:04d}"
        password = f"password{client_id + 1}"

        client_log("INFO", f"Starting private chat simulation with username {username}")

        if username not in self.user_mapping:
            client_log("ERROR", f"User {username} not found in mapping")
            return

        # Create and connect client
        client_core = await self.create_client()

        # Connection phase
        await self.stats_collector.record_event_start("connection", client_id)

        if not client_core.connect():
            client_log("ERROR", "Failed to connect to server")
            await self.stats_collector.record_event_end(
                "connection", client_id, success=False, error="connection_failed"
            )
            return

        client_log("INFO", "Successfully connected to server")
        await self.stats_collector.record_event_end(
            "connection", client_id, success=True
        )

        # Login phase
        await self.stats_collector.record_event_start("login", client_id)

        if not client_core.login(username, password):
            client_log("ERROR", "Failed to send login request")
            await self.stats_collector.record_event_end(
                "login", client_id, success=False, error="login_request_failed"
            )
            client_core.disconnect()
            return

        client_log("INFO", "Login request sent, waiting for authentication")

        # Wait for authentication
        login_success = False
        wait_start = time.monotonic()

        while time.monotonic() - wait_start < self.login_timeout_sec:
            if client_core.app_state.is_authenticated():
                login_success = True
                break
            await asyncio.sleep(0.1)

        if not login_success:
            client_log("ERROR", "Login failed or timed out")
            await self.stats_collector.record_event_end(
                "login", client_id, success=False, error="login_timeout"
            )
            client_core.disconnect()
            return

        client_log("INFO", "Successfully authenticated")
        await self.stats_collector.record_event_end("login", client_id, success=True)

        # Send private messages using correct user IDs
        for msg_num in range(self.messages_per_client):
            client_log(
                "INFO", f"Sending message {msg_num + 1}/{self.messages_per_client}"
            )
            await self._send_private_message(
                client_id, client_core, username, msg_num + 1
            )

            # Wait between messages
            if msg_num < self.messages_per_client - 1:
                await asyncio.sleep(self.message_interval_sec)

        client_log("INFO", "Completed all message attempts")

        # Hold connection
        client_log(
            "INFO", f"Holding connection for {self.common_args.duration_sec} seconds"
        )
        await asyncio.sleep(self.common_args.duration_sec)

        # Disconnect
        client_log("INFO", "Disconnecting from server")
        client_core.disconnect()
        client_log("INFO", "Private chat simulation completed")

    async def _send_private_message(
        self, client_id: int, client_core, username: str, msg_num: int
    ) -> None:
        """Send a private message to a random existing user using correct user ID."""
        # Get client-specific logger
        client_log = self.get_client_logger(client_id)

        # Get available recipients (exclude current user)
        available_usernames = [un for un in self.user_mapping.keys() if un != username]
        client_log("DEBUG", f"Available recipients: {available_usernames}")

        if not available_usernames:
            client_log("WARNING", "No available recipients")
            return

        # Choose random recipient
        recipient_username = random.choice(available_usernames)
        recipient_user_id = self.user_mapping[recipient_username]

        message = f"Private message {msg_num} from {username} to {recipient_username}"

        client_log(
            "INFO",
            f"Sending to {recipient_username} (ID: {recipient_user_id}): {message}",
        )

        await self.stats_collector.record_event_start("private_message_send", client_id)

        try:
            success = client_core.send_private_chat_message(recipient_user_id, message)

            if success:
                client_log("INFO", f"Message {msg_num} sent successfully")
                await self.stats_collector.record_event_end(
                    "private_message_send", client_id, success=True
                )
                await self.stats_collector.record_custom_metric(
                    "private_messages_sent", 1
                )
            else:
                client_log("WARNING", f"Failed to send message {msg_num}")
                await self.stats_collector.record_event_end(
                    "private_message_send",
                    client_id,
                    success=False,
                    error="send_request_failed",
                )

        except Exception as e:
            client_log("ERROR", f"Message {msg_num} exception: {e}")
            await self.stats_collector.record_event_end(
                "private_message_send", client_id, success=False, error=str(e)
            )

    async def _teardown_scenario_specific_data(self) -> None:
        """Clean up private chat test data."""
        logger.info(f"[{self.scenario_name}] Private chat test cleanup complete.")
        logger.info(
            f"[{self.scenario_name}] Tested with {len(self.user_mapping)} users: {list(self.user_mapping.keys())}"
        )
