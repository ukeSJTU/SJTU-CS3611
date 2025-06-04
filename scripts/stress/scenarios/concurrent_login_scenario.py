"""
Concurrent login stress test scenario.

This module implements a stress test scenario that tests the system's
ability to handle many concurrent login attempts.
"""

import argparse
import asyncio

import aiosqlite

from scripts.seed import seed_user_simple
from scripts.stress.scenarios.base_scenario import StressTestScenario
from src.common.config import ClientConfig
from src.common.logger import logger
from src.server.database.db_init import initialize_database


class ConcurrentLoginScenario(StressTestScenario):
    """
    Scenario to test concurrent login behavior.

    This scenario creates test users and then has multiple clients
    simultaneously attempt to login, measuring success rates and timing.
    """

    def __init__(
        self, client_config: ClientConfig, common_args: argparse.Namespace
    ) -> None:
        """
        Initialize the concurrent login scenario.

        Args:
            client_config: Client configuration
            common_args: Common command line arguments
        """
        super().__init__("ConcurrentLogin", client_config, common_args)
        self.db_path = getattr(common_args, "test_db_path", "./stress_test.db")
        self.timeout_sec = getattr(common_args, "timeout_sec", 15)

        # Stagger interval for client connections
        self.stagger_interval_sec = 1.0

    async def _setup_scenario_specific_data(self) -> None:
        """
        Create necessary test users for login testing.

        This method initializes a test database and creates user accounts
        for the concurrent login tests.
        """
        logger.info(f"[{self.scenario_name}] Creating users for login testing...")

        try:
            # Initialize test database
            await initialize_database(self.db_path)
            logger.info(
                f"[{self.scenario_name}] Database initialized at {self.db_path}"
            )

            # Create test users
            async with aiosqlite.connect(self.db_path) as db:
                # Create the necessary number of test users
                users = await seed_user_simple(db, self.common_args.num_clients)
                logger.info(
                    f"[{self.scenario_name}] Created/verified {len(users)} test users"
                )

                # Verify all needed users are available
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
        except Exception as e:
            logger.error(f"[{self.scenario_name}] Error during setup: {e}")
            raise

    async def _run_single_client_simulation(self, client_id: int) -> None:
        """
        Simulate a single client's login behavior.

        This method:
        1. Creates a client
        2. Connects to the server
        3. Attempts to login
        4. Waits for authentication confirmation
        5. Disconnects

        Args:
            client_id: ID of the simulated client
        """
        # Create a client-specific logger

        actual_stagger_delay_sec = self.stagger_interval_sec * client_id
        if actual_stagger_delay_sec > 0:
            logger.info(
                f"Client {client_id}: Staggering start by {actual_stagger_delay_sec:.2f} seconds."
            )
            await asyncio.sleep(actual_stagger_delay_sec)

        client_log = self.get_client_logger(client_id)

        # Create a username/password based on client_id
        username = f"user_{client_id + 1:04d}"  # user_0001, user_0002, etc.
        password = f"password{client_id + 1}"  # password1, password2, etc.

        client_log("INFO", f"Starting login simulation with username {username}")

        # Create client
        client_core = await self.create_client()

        # Record connection start
        await self.stats_collector.record_event_start("connection", client_id)

        # Try to connect
        if not client_core.connect():
            client_log("ERROR", "Failed to connect to server")
            await self.stats_collector.record_event_end(
                "connection", client_id, success=False, error="connect_failed"
            )
            return

        # Record successful connection
        client_log("INFO", "Successfully connected to server")
        await self.stats_collector.record_event_end(
            "connection", client_id, success=True
        )

        # Record login start
        await self.stats_collector.record_event_start("login", client_id)

        # Attempt login
        login_request_sent = client_core.login(username, password)

        if not login_request_sent:
            client_log("ERROR", "Failed to send login request")
            await self.stats_collector.record_event_end(
                "login", client_id, success=False, error="login_request_failed"
            )
            client_core.disconnect()
            return

        client_log("INFO", "Login request sent, waiting for authentication")

        # Wait for login to complete with timeout
        try:
            from scripts.stress.utils import wait_for_auth_status

            await asyncio.wait_for(
                wait_for_auth_status(client_core, client_id), timeout=self.timeout_sec
            )

            client_log("INFO", "Successfully authenticated")
            await self.stats_collector.record_event_end(
                "login", client_id, success=True
            )

            # Track active authenticated users
            await self.stats_collector.record_custom_metric(
                "active_authenticated_users", client_id
            )

            # Hold connection for the duration of the test
            await asyncio.sleep(self.common_args.duration_sec)

        except asyncio.TimeoutError:
            client_log(
                "ERROR", f"Login authentication timed out after {self.timeout_sec}s"
            )
            await self.stats_collector.record_event_end(
                "login", client_id, success=False, error="login_timeout"
            )
        except Exception as e:
            client_log("ERROR", f"Exception during login: {str(e)}")
            await self.stats_collector.record_event_end(
                "login", client_id, success=False, error=f"login_error: {str(e)}"
            )

        # Disconnect
        client_log("INFO", "Disconnecting from server")
        client_core.disconnect()

    async def _teardown_scenario_specific_data(self) -> None:
        """Clean up after the concurrent login test."""
        logger.info(f"[{self.scenario_name}] No specific teardown needed.")
        # The database file remains for inspection if needed
