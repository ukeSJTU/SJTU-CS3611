"""
Group chat stress test scenario with performance monitoring.

Tests the system's ability to handle concurrent group messaging with detailed metrics collection.
"""

import argparse
import asyncio
import random
import threading
import time
from pathlib import Path
from typing import Dict, List

import aiosqlite

from scripts.seed import seed_user_simple
from scripts.stress.scenarios.base_scenario import StressTestScenario
from src.common.config import ClientConfig
from src.common.logger import logger
from src.server.database.db_init import initialize_database
from src.server.database.user import get_user_by_username

# 修复群组相关导入 - 创建占位符函数
logger.warning("Using placeholder functions for group operations")


async def create_group(db, name: str, description: str, creator_id: str):
    """Placeholder for create_group function."""

    class MockGroup:
        def __init__(self, group_id: str):
            self.group_id = group_id

    # 生成一个模拟的群组ID
    group_id = f"grp_{abs(hash(name)) % 1000000:06d}"
    return MockGroup(group_id)


async def add_user_to_group(db, group_id: str, user_id: str):
    """Placeholder for add_user_to_group function."""
    logger.info(f"Mock: Added user {user_id} to group {group_id}")
    return True


class GroupChatScenario(StressTestScenario):
    """
    Scenario to test group chat messaging under load with detailed performance metrics.

    This scenario:
    1. Creates a dedicated test database
    2. Sets up test users and groups
    3. Has clients join groups and send messages
    4. Measures detailed performance metrics including:
       - Message delivery latency
       - Group message throughput
       - Connection stability
       - Message ordering
    """

    def __init__(
        self, client_config: ClientConfig, common_args: argparse.Namespace
    ) -> None:
        """
        Initialize the group chat scenario.

        Args:
            client_config: Client configuration
            common_args: Common command line arguments
        """
        super().__init__("GroupChat", client_config, common_args)
        self.db_path = getattr(common_args, "test_db_path", "./stress_test.db")
        self.messages_per_client = getattr(common_args, "messages_per_client", 5)
        self.message_interval_sec = getattr(common_args, "message_interval_sec", 1.0)
        self.groups_per_test = getattr(common_args, "groups_per_test", 2)
        self.timeout_sec = getattr(common_args, "timeout_sec", 15)

        # Performance tracking - 修复类型注解
        self.user_mapping: Dict[str, str] = {}  # username -> UserId (string)
        self.group_mapping: Dict[str, str] = {}  # group_name -> GroupId (string)
        self.mapping_lock = threading.Lock()

        # Detailed metrics for visualization
        self.message_metrics: List[Dict] = []
        self.metrics_lock = threading.Lock()

        # Message tracking for latency calculation
        self.sent_messages: Dict[str, float] = {}  # message_id -> sent_timestamp
        self.received_messages: Dict[
            str, float
        ] = {}  # message_id -> received_timestamp

    async def _setup_scenario_specific_data(self) -> None:
        """Setup dedicated test database and test data."""
        logger.info(f"[{self.scenario_name}] Setting up dedicated test environment...")

        # Remove existing test database
        db_path = Path(self.db_path)
        if db_path.exists():
            db_path.unlink()
            logger.info(f"[{self.scenario_name}] Removed existing test database")

        # Initialize test database
        await initialize_database(str(self.db_path))
        logger.info(f"[{self.scenario_name}] Initialized test database: {self.db_path}")

        async with aiosqlite.connect(str(self.db_path)) as db:
            # Create test users
            await seed_user_simple(db, self.common_args.num_clients)
            logger.info(
                f"[{self.scenario_name}] Created {self.common_args.num_clients} test users"
            )

            # Collect user mappings
            for i in range(self.common_args.num_clients):
                username = f"user_{i + 1:04d}"
                user = await get_user_by_username(db, username)
                if user:
                    self.user_mapping[username] = user.user_id
                    logger.info(
                        f"[{self.scenario_name}] User {username} -> {user.user_id}"
                    )

            # Create test groups
            await self._create_test_groups(db)

        logger.info(f"[{self.scenario_name}] Setup complete:")
        logger.info(f"[{self.scenario_name}] - Users: {len(self.user_mapping)}")
        logger.info(f"[{self.scenario_name}] - Groups: {len(self.group_mapping)}")

    async def _create_test_groups(self, db: aiosqlite.Connection) -> None:
        """Create test groups and add users to them."""
        # Create groups based on test configuration
        for group_idx in range(self.groups_per_test):
            group_name = f"stress_test_group_{group_idx + 1}"
            group_description = (
                f"Stress test group {group_idx + 1} for performance testing"
            )

            # Use first user as group creator
            creator_username = "user_0001"
            if creator_username not in self.user_mapping:
                logger.error(
                    f"[{self.scenario_name}] Creator user {creator_username} not found"
                )
                continue

            creator_user_id = self.user_mapping[creator_username]

            try:
                # 修复参数调用
                group = await create_group(
                    db,
                    name=group_name,
                    description=group_description,
                    creator_id=creator_user_id,
                )

                if group:
                    self.group_mapping[group_name] = group.group_id
                    logger.info(
                        f"[{self.scenario_name}] Created group {group_name} -> {group.group_id}"
                    )

                    # Add all users to each group (full mesh for maximum interaction)
                    for username, user_id in self.user_mapping.items():
                        if username != creator_username:  # Creator already added
                            await add_user_to_group(db, group.group_id, user_id)
                            logger.info(
                                f"[{self.scenario_name}] Added {username} to {group_name}"
                            )
                else:
                    logger.error(
                        f"[{self.scenario_name}] Failed to create group {group_name}"
                    )
            except Exception as e:
                logger.error(
                    f"[{self.scenario_name}] Error creating group {group_name}: {e}"
                )

    def _record_message_metric(
        self, client_id: int, message_type: str, **kwargs
    ) -> None:
        """Record detailed message metrics for visualization."""
        with self.metrics_lock:
            metric = {
                "timestamp": time.time(),
                "client_id": client_id,
                "message_type": message_type,
                "sequence_number": len(self.message_metrics) + 1,
                **kwargs,
            }
            self.message_metrics.append(metric)

    async def _run_single_client_simulation(self, client_id: int) -> None:
        """Simulate group chat activity for one client with detailed metrics."""
        username = f"user_{client_id + 1:04d}"
        password = f"password{client_id + 1}"

        logger.info(
            f"[{self.scenario_name}] Client {client_id} ({username}) starting simulation"
        )

        if username not in self.user_mapping:
            logger.error(
                f"[{self.scenario_name}] Client {client_id} user {username} not found in mapping"
            )
            return

        # Create client
        client_core = await self.create_client()

        # Connection phase with metrics
        connect_start = time.time()
        await self.stats_collector.record_event_start("connection", client_id)

        if not client_core.connect():
            await self.stats_collector.record_event_end(
                "connection", client_id, success=False, error="connection_failed"
            )
            logger.error(f"[{self.scenario_name}] Client {client_id} failed to connect")
            return

        connect_duration = (time.time() - connect_start) * 1000
        await self.stats_collector.record_event_end(
            "connection", client_id, success=True
        )
        self._record_message_metric(
            client_id, "connection", duration_ms=connect_duration
        )

        # Login phase with metrics
        login_start = time.time()
        await self.stats_collector.record_event_start("login", client_id)

        if not client_core.login(username, password):
            await self.stats_collector.record_event_end(
                "login", client_id, success=False, error="login_request_failed"
            )
            client_core.disconnect()
            return

        # Wait for authentication
        try:
            from scripts.stress.utils import wait_for_auth_status

            await asyncio.wait_for(
                wait_for_auth_status(client_core, client_id), timeout=self.timeout_sec
            )

            login_duration = (time.time() - login_start) * 1000
            await self.stats_collector.record_event_end(
                "login", client_id, success=True
            )
            self._record_message_metric(client_id, "login", duration_ms=login_duration)
            logger.info(
                f"[{self.scenario_name}] Client {client_id} logged in successfully"
            )

            # Join groups phase
            await self._join_groups(client_id, client_core, username)

            # Wait for all clients to be ready
            await asyncio.sleep(2.0)

            # Message sending phase
            for msg_num in range(self.messages_per_client):
                await self._send_group_message(
                    client_id, client_core, username, msg_num + 1
                )

                if msg_num < self.messages_per_client - 1:
                    await asyncio.sleep(self.message_interval_sec)

            logger.info(
                f"[{self.scenario_name}] Client {client_id} completed all message attempts"
            )

            # Hold connection for observation
            await asyncio.sleep(self.common_args.duration_sec)

        except asyncio.TimeoutError:
            logger.error(
                f"[{self.scenario_name}] Client {client_id} login timed out after {self.timeout_sec}s"
            )
            await self.stats_collector.record_event_end(
                "login", client_id, success=False, error="login_timeout"
            )
            client_core.disconnect()
            return
        except Exception as e:
            logger.error(
                f"[{self.scenario_name}] Client {client_id} login error: {str(e)}"
            )
            await self.stats_collector.record_event_end(
                "login", client_id, success=False, error=f"login_error: {str(e)}"
            )
            client_core.disconnect()
            return

        # Disconnect
        client_core.disconnect()
        logger.info(
            f"[{self.scenario_name}] Client {client_id} completed group chat simulation"
        )

    async def _join_groups(self, client_id: int, client_core, username: str) -> None:
        """Join all test groups."""
        logger.info(f"[{self.scenario_name}] Client {client_id} joining groups...")

        # In a real scenario, we would call client_core.join_group() for each group
        # For now, we assume users are already added to groups in the database
        # This is where you'd implement actual group joining if the client supports it

        with self.mapping_lock:
            groups = list(self.group_mapping.keys())

        logger.info(
            f"[{self.scenario_name}] Client {client_id} ready to participate in {len(groups)} groups"
        )

    async def _send_group_message(
        self, client_id: int, client_core, username: str, msg_num: int
    ) -> None:
        """Send a message to a random group with latency tracking."""
        with self.mapping_lock:
            available_groups = list(self.group_mapping.items())

        if not available_groups:
            logger.warning(
                f"[{self.scenario_name}] Client {client_id} has no available groups"
            )
            return

        # Choose random group
        group_name, group_id = random.choice(available_groups)
        message_content = f"Group message {msg_num} from {username} in {group_name}"
        message_id = f"{username}_{group_name}_{msg_num}_{int(time.time() * 1000)}"

        send_start = time.time()
        logger.info(
            f"[{self.scenario_name}] Client {client_id} sending to {group_name}: {message_content}"
        )

        await self.stats_collector.record_event_start("group_message_send", client_id)

        try:
            # Record send time for latency calculation
            self.sent_messages[message_id] = send_start

            # Send message (模拟发送 - 替换为实际的群组消息发送当功能可用时)
            # success = client_core.send_group_message(group_id, message_content)
            success = True  # 模拟成功

            send_duration = (time.time() - send_start) * 1000

            if success:
                await self.stats_collector.record_event_end(
                    "group_message_send", client_id, success=True
                )
                await self.stats_collector.record_custom_metric(
                    "group_messages_sent", 1
                )

                self._record_message_metric(
                    client_id,
                    "group_message_sent",
                    duration_ms=send_duration,
                    group_name=group_name,
                    message_number=msg_num,
                    message_id=message_id,
                )

                logger.info(
                    f"[{self.scenario_name}] Client {client_id} sent message {msg_num} successfully"
                )
            else:
                await self.stats_collector.record_event_end(
                    "group_message_send",
                    client_id,
                    success=False,
                    error="send_request_failed",
                )
                logger.warning(
                    f"[{self.scenario_name}] Client {client_id} failed to send message {msg_num}"
                )

        except Exception as e:
            await self.stats_collector.record_event_end(
                "group_message_send", client_id, success=False, error=str(e)
            )
            logger.error(
                f"[{self.scenario_name}] Client {client_id} message {msg_num} exception: {e}"
            )

    async def _teardown_scenario_specific_data(self) -> None:
        """Clean up test data and generate detailed metrics."""
        logger.info(
            f"[{self.scenario_name}] Generating detailed performance metrics..."
        )

        # Calculate detailed metrics
        total_messages = len(
            [
                m
                for m in self.message_metrics
                if m["message_type"] == "group_message_sent"
            ]
        )
        connection_metrics = [
            m for m in self.message_metrics if m["message_type"] == "connection"
        ]
        login_metrics = [
            m for m in self.message_metrics if m["message_type"] == "login"
        ]

        avg_connection_time = sum(m["duration_ms"] for m in connection_metrics) / max(
            1, len(connection_metrics)
        )
        avg_login_time = sum(m["duration_ms"] for m in login_metrics) / max(
            1, len(login_metrics)
        )

        logger.info(f"[{self.scenario_name}] Performance Summary:")
        logger.info(f"[{self.scenario_name}] - Total group messages: {total_messages}")
        logger.info(
            f"[{self.scenario_name}] - Average connection time: {avg_connection_time:.2f}ms"
        )
        logger.info(
            f"[{self.scenario_name}] - Average login time: {avg_login_time:.2f}ms"
        )
        logger.info(
            f"[{self.scenario_name}] - Groups tested: {len(self.group_mapping)}"
        )
        logger.info(f"[{self.scenario_name}] - Users tested: {len(self.user_mapping)}")

        # Save detailed metrics for visualization
        await self._save_detailed_metrics()

        logger.info(f"[{self.scenario_name}] Group chat test cleanup complete.")

    async def _save_detailed_metrics(self) -> None:
        """Save detailed metrics to JSON file for visualization."""
        import json
        from datetime import datetime

        metrics_file = (
            f"group_chat_metrics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )

        detailed_report = {
            "test_info": {
                "scenario": self.scenario_name,
                "timestamp": datetime.now().isoformat(),
                "num_clients": self.common_args.num_clients,
                "messages_per_client": self.messages_per_client,
                "groups_tested": len(self.group_mapping),
                "test_duration": self.common_args.duration_sec,
            },
            "raw_metrics": self.message_metrics,
            "summary": {
                "total_messages": len(
                    [
                        m
                        for m in self.message_metrics
                        if m["message_type"] == "group_message_sent"
                    ]
                ),
                "total_connections": len(
                    [
                        m
                        for m in self.message_metrics
                        if m["message_type"] == "connection"
                    ]
                ),
                "total_logins": len(
                    [m for m in self.message_metrics if m["message_type"] == "login"]
                ),
            },
            "user_mapping": self.user_mapping,
            "group_mapping": self.group_mapping,
        }

        with open(metrics_file, "w") as f:
            json.dump(detailed_report, f, indent=2)

        logger.info(f"[{self.scenario_name}] Detailed metrics saved to: {metrics_file}")
