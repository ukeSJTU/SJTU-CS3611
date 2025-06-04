"""
Base stress test scenario definition.

This module defines the base class for all stress test scenarios,
using the Template Method pattern.
"""

import argparse
import asyncio
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List

from scripts.stress.stats_collector import StatsCollector
from src.client.core.client import ClientCore
from src.client.state import ApplicationState
from src.common.config import ClientConfig
from src.common.logger import logger


class StressTestScenario(ABC):
    """
    Base class for all stress test scenarios.

    Implements the Template Method pattern for stress tests with phases for
    setup, execution, and teardown.
    """

    def __init__(
        self,
        scenario_name: str,
        client_config: ClientConfig,
        common_args: argparse.Namespace,
    ) -> None:
        """
        Initialize the stress test scenario.

        Args:
            scenario_name: Name of the scenario
            client_config: Client configuration
            common_args: Common command line arguments
        """
        self.scenario_name = scenario_name
        self.client_config = client_config
        self.common_args = common_args
        self.stats_collector = StatsCollector()
        self.active_clients: List[ClientCore] = []

    def update_client_config(self, new_config: ClientConfig) -> None:
        """
        Update the client configuration.

        This method allows updating the client configuration during runtime,
        which is useful for parameter sweeps where server configuration might change.

        Args:
            new_config: New client configuration to use
        """
        logger.debug(
            f"[{self.scenario_name}] Updating client config: "
            f"{new_config.server_host}:{new_config.server_port}"
        )
        self.client_config = new_config

    async def setup(self) -> None:
        """
        Set up the test environment.

        This is the preparation phase that:
        - Initializes the test database (if needed)
        - Registers test users and fills mock data
        """
        logger.info(f"[{self.scenario_name}] Setting up scenario...")

        # Force all scenarios to clean up their databases properly
        await self._ensure_clean_database()

        await self._setup_scenario_specific_data()

    async def _ensure_clean_database(self) -> None:
        """
        Ensure that the database is in a clean state before the test.

        This helps prevent issues with previous test runs leaving data
        that could cause conflicts (like unique constraint violations).
        """
        # This is implemented by main.py's reset_test_database function
        # Just log a reminder here for debugging purposes
        logger.info(
            f"[{self.scenario_name}] Database reset should have been completed by main.py"
        )

    @abstractmethod
    async def _setup_scenario_specific_data(self) -> None:
        """
        Set up data specific to this scenario.

        This method should be implemented by concrete scenarios.
        """
        pass

    async def run_test_logic(self) -> None:
        """
        Run the core test logic.

        This method:
        - Starts concurrent client connections
        - Executes operations
        - Records metrics through StatsCollector
        """
        logger.info(f"[{self.scenario_name}] Running test logic...")

        client_tasks = []
        for i in range(self.common_args.num_clients):
            client_tasks.append(self._run_single_client_simulation(i))

        await asyncio.gather(*client_tasks)

    @abstractmethod
    async def _run_single_client_simulation(self, client_id: int) -> None:
        """
        Define behavior for a single simulated client.

        Each concrete scenario (like concurrent login, message sending) will
        implement this method with specific behavior.

        Args:
            client_id: ID of the simulated client
        """
        pass

    async def create_client(self) -> ClientCore:
        """
        Create and configure a ClientCore instance.

        Returns:
            Configured ClientCore instance
        """
        app_state = ApplicationState()

        # 使用当前最新的配置创建客户端
        # 这确保在参数扫描期间服务器重启后，客户端使用正确的连接信息
        current_config = self.client_config
        logger.debug(
            f"[{self.scenario_name}] Creating client with config: "
            f"{current_config.server_host}:{current_config.server_port}"
        )

        client = ClientCore(current_config, app_state)
        self.active_clients.append(client)
        return client

    def get_client_logger(self, client_id: int):
        """
        Create a client-specific logger that includes client ID in messages.

        Args:
            client_id: ID of the client

        Returns:
            A function that logs with client ID prefix
        """

        def log_with_client_id(level: str, message: str):
            """Log a message with client ID prefix."""
            if level.upper() == "DEBUG":
                logger.debug(
                    f"[{self.scenario_name}][Client-{client_id:04d}] {message}"
                )
            elif level.upper() == "INFO":
                logger.info(f"[{self.scenario_name}][Client-{client_id:04d}] {message}")
            elif level.upper() == "WARNING":
                logger.warning(
                    f"[{self.scenario_name}][Client-{client_id:04d}] {message}"
                )
            elif level.upper() == "ERROR":
                logger.error(
                    f"[{self.scenario_name}][Client-{client_id:04d}] {message}"
                )
            elif level.upper() == "CRITICAL":
                logger.critical(
                    f"[{self.scenario_name}][Client-{client_id:04d}] {message}"
                )
            else:
                logger.info(f"[{self.scenario_name}][Client-{client_id:04d}] {message}")

        return log_with_client_id

    def get_current_server_info(self) -> Dict[str, Any]:
        """
        Get current server connection information.

        Returns:
            Dictionary containing current server host and port
        """
        return {
            "server_host": self.client_config.server_host,
            "server_port": self.client_config.server_port,
        }

    async def teardown(self) -> None:
        """
        Clean up after test execution.

        This method:
        - Closes all client connections
        - Optionally cleans up test database data
        """
        logger.info(f"[{self.scenario_name}] Tearing down scenario...")
        for client_core in self.active_clients:
            if client_core.is_connected:
                try:
                    client_core.disconnect()
                except Exception as e:
                    logger.debug(f"Error disconnecting client: {e}")
        self.active_clients.clear()
        await self._teardown_scenario_specific_data()

    @abstractmethod
    async def _teardown_scenario_specific_data(self) -> None:
        """
        Clean up data specific to this scenario.

        This method should be implemented by concrete scenarios.
        """
        pass

    def generate_report(self) -> Dict[str, Any]:
        """
        Generate a test report.

        Gets data from StatsCollector, calculates statistics, and
        creates a report.

        Returns:
            Dictionary containing test report data
        """
        logger.info(f"[{self.scenario_name}] Generating report...")
        report = self.stats_collector.get_summary()

        # 添加服务器配置信息到报告中
        report["server_config"] = self.get_current_server_info()

        return report

    async def execute(self) -> Dict[str, Any]:
        """
        Execute the complete test flow.

        This is the Template Method that defines the execution sequence:
        1. Setup
        2. Run test logic
        3. Teardown
        4. Generate report

        Returns:
            Dictionary containing test results and metrics
        """
        logger.info(
            f"[{self.scenario_name}] Starting test execution with server: "
            f"{self.client_config.server_host}:{self.client_config.server_port}"
        )

        await self.setup()
        start_time = time.monotonic()
        await self.run_test_logic()
        end_time = time.monotonic()
        await self.teardown()

        report = self.generate_report()
        report["total_scenario_duration_sec"] = end_time - start_time
        report["scenario_name"] = self.scenario_name
        return report
