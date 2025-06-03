"""
Private chat message stress test scenario.

Tests the system's ability to handle concurrent private message sending.
"""

import argparse
import asyncio
import random
import time
from typing import Dict

import aiosqlite  # type: ignore

from scripts.seed import seed_user_simple
from scripts.stress.base_scenario import StressTestScenario
from src.common.config import ClientConfig
from src.common.logger import logger
from src.common.models import UserId
from src.server.database.db_init import initialize_database
from src.server.database.user import get_user_by_username


class PrivateChatScenario(StressTestScenario):
    """
    Scenario to test private chat message sending under load.

    This scenario:
    1. Creates test users and collects their UserIds
    2. Has clients log in
    3. Sends private messages between users using actual UserIds
    4. Measures message delivery performance
    """

    def __init__(
        self, client_config: ClientConfig, common_args: argparse.Namespace
    ) -> None:
        super().__init__("PrivateChat", client_config, common_args)
        self.db_path = getattr(common_args, "test_db_path", "./stress_test.db")
        self.messages_per_client = getattr(common_args, "messages_per_client", 5)
        self.message_interval_sec = getattr(common_args, "message_interval_sec", 1.0)
        self.login_timeout_sec = getattr(common_args, "login_timeout_sec", 15)

        # Store mapping of username to UserId
        self.user_mapping: Dict[str, UserId] = {}

    async def _setup_scenario_specific_data(self) -> None:
        """Setup test users and collect their UserIds."""
        logger.info(f"[{self.scenario_name}] Setting up users for private chat...")

        await initialize_database(self.db_path)

        async with aiosqlite.connect(self.db_path) as db:
            # Create test users
            await seed_user_simple(db, self.common_args.num_clients)

            # Collect UserIds for all test users
            logger.info(f"[{self.scenario_name}] Collecting UserIds for test users...")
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

    async def _run_single_client_simulation(self, client_id: int) -> None:
        """
        Simulate a single client's private chat behavior.

        Args:
            client_id: ID of the simulated client
        """
        username = f"user_{client_id + 1:04d}"
        password = f"password{client_id + 1}"

        logger.info(
            f"[{self.scenario_name}] Client {client_id} ({username}) starting simulation"
        )

        # Create and connect client
        client_core = await self.create_client()

        # Record connection attempt
        await self.stats_collector.record_event_start("connection", client_id)

        if not client_core.connect():
            await self.stats_collector.record_event_end(
                "connection", client_id, success=False, error="connection_failed"
            )
            logger.error(f"[{self.scenario_name}] Client {client_id} failed to connect")
            return

        await self.stats_collector.record_event_end(
            "connection", client_id, success=True
        )
        logger.debug(
            f"[{self.scenario_name}] Client {client_id} connected successfully"
        )

        # Login
        await self.stats_collector.record_event_start("login", client_id)

        if not client_core.login(username, password):
            await self.stats_collector.record_event_end(
                "login", client_id, success=False, error="login_request_failed"
            )
            logger.error(
                f"[{self.scenario_name}] Client {client_id} failed to send login request"
            )
            client_core.disconnect()
            return

        # Wait for authentication
        login_success = False
        wait_start = time.monotonic()

        while time.monotonic() - wait_start < self.login_timeout_sec:
            if client_core.app_state.is_authenticated():
                login_success = True
                break
            await asyncio.sleep(0.1)

        if not login_success:
            await self.stats_collector.record_event_end(
                "login", client_id, success=False, error="login_timeout"
            )
            logger.error(f"[{self.scenario_name}] Client {client_id} login timed out")
            client_core.disconnect()
            return

        await self.stats_collector.record_event_end("login", client_id, success=True)
        logger.info(f"[{self.scenario_name}] Client {client_id} logged in successfully")

        # Get current user's UserId from app state
        auth_info = client_core.app_state.get_auth_info()
        current_user_id = auth_info.get("user_id")
        if not current_user_id:
            logger.error(
                f"[{self.scenario_name}] Client {client_id} failed to get user_id after login"
            )
            client_core.disconnect()
            return

        logger.debug(
            f"[{self.scenario_name}] Client {client_id} user_id: {current_user_id}"
        )
        await self.stats_collector.record_custom_metric(
            "authenticated_users", current_user_id
        )

        # Send private messages
        for msg_num in range(self.messages_per_client):
            # Choose a random recipient (different from self)
            available_usernames = [
                un for un in self.user_mapping.keys() if un != username
            ]
            if not available_usernames:
                logger.warning(
                    f"[{self.scenario_name}] Client {client_id} has no available recipients"
                )
                break

            recipient_username = random.choice(available_usernames)
            recipient_user_id = self.user_mapping[recipient_username]
            message_text = (
                f"Test message {msg_num + 1} from {username} to {recipient_username}"
            )

            logger.debug(
                f"[{self.scenario_name}] Client {client_id} sending to {recipient_username} ({recipient_user_id}): {message_text}"
            )

            await self.stats_collector.record_event_start("message_send", client_id)

            try:
                # Send the private message using the actual API
                success = client_core.send_private_chat_message(
                    recipient_user_id, message_text
                )

                if success:
                    await self.stats_collector.record_event_end(
                        "message_send", client_id, success=True
                    )
                    await self.stats_collector.record_custom_metric("messages_sent", 1)
                    logger.debug(
                        f"[{self.scenario_name}] Client {client_id} successfully sent message {msg_num + 1}"
                    )
                else:
                    await self.stats_collector.record_event_end(
                        "message_send",
                        client_id,
                        success=False,
                        error="send_request_failed",
                    )
                    logger.warning(
                        f"[{self.scenario_name}] Client {client_id} failed to send message {msg_num + 1}"
                    )

            except Exception as e:
                await self.stats_collector.record_event_end(
                    "message_send", client_id, success=False, error=str(e)
                )
                logger.error(
                    f"[{self.scenario_name}] Client {client_id} message send exception: {e}"
                )

            # Wait between messages
            if msg_num < self.messages_per_client - 1:
                await asyncio.sleep(self.message_interval_sec)

        logger.info(
            f"[{self.scenario_name}] Client {client_id} completed all message attempts"
        )

        # Hold connection for a bit more to simulate real usage
        await asyncio.sleep(self.common_args.duration_sec)

        # Disconnect
        client_core.disconnect()
        logger.debug(f"[{self.scenario_name}] Client {client_id} disconnected")

    async def _teardown_scenario_specific_data(self) -> None:
        """Clean up after private chat test."""
        logger.info(f"[{self.scenario_name}] Private chat test cleanup complete.")
        # Note: Database file remains for inspection if needed

        # Optional: Print some statistics about the test users
        if self.user_mapping:
            logger.info(
                f"[{self.scenario_name}] Test completed with {len(self.user_mapping)} users:"
            )
            for username, user_id in self.user_mapping.items():
                logger.debug(f"[{self.scenario_name}]   {username} -> {user_id}")
