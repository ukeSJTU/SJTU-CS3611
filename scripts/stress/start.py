"""
Stress test runner for Whisper application.

This script provides a command-line interface to run various stress test
scenarios against the Whisper application.
"""

import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import Dict, Type

# Import stress test scenarios
from scripts.stress.scenarios.base_scenario import StressTestScenario
from scripts.stress.scenarios.concurrent_login_scenario import ConcurrentLoginScenario
from scripts.stress.scenarios.group_chat_scenario import GroupChatScenario
from scripts.stress.scenarios.private_chat_scenario import PrivateChatScenario
from scripts.stress.utils import (
    get_report_filename,
    is_server_running,
    reset_test_database,
    start_server,
    stop_server,
)
from src.common.config import load_client_config, load_server_config
from src.common.logger import logger, setup_logging

# Map of scenario names to scenario classes
SCENARIO_MAP: Dict[str, Type[StressTestScenario]] = {
    "login": ConcurrentLoginScenario,
    "private_chat": PrivateChatScenario,
    "group_chat": GroupChatScenario,
    # Add more scenarios here as they are implemented
}

# Define test-specific config paths
TEST_CLIENT_CONFIG_PATH = "configs/client.test.toml"
TEST_SERVER_CONFIG_PATH = "configs/server.test.toml"


def parse_arguments() -> argparse.Namespace:
    """
    Parse command line arguments.

    Returns:
        Parsed command line arguments
    """
    parser = argparse.ArgumentParser(description="Whisper Stress Test Runner")

    # Required scenario argument
    parser.add_argument(
        "scenario", choices=SCENARIO_MAP.keys(), help="Name of the scenario to run"
    )

    # Client configuration
    parser.add_argument(
        "--client_config_file",
        type=str,
        default=TEST_CLIENT_CONFIG_PATH,
        help="Path to client configuration file",
    )

    # Server configuration options
    parser.add_argument(
        "--server_config_file",
        type=str,
        default=TEST_SERVER_CONFIG_PATH,
        help="Path to server configuration file",
    )
    parser.add_argument(
        "--server_script",
        type=str,
        default="src/server/main.py",
        help="Path to server script to run",
    )

    # Test parameters
    parser.add_argument(
        "--num_clients", type=int, default=10, help="Number of concurrent clients"
    )
    parser.add_argument(
        "--duration_sec",
        type=int,
        default=30,
        help="Duration for clients to stay active or send messages (scenario-dependent)",
    )
    parser.add_argument(
        "--ramp_up_period_sec",
        type=int,
        default=5,
        help="Period over which to ramp up clients (seconds)",
    )

    # Login scenario parameters
    parser.add_argument(
        "--login_timeout_sec",
        type=int,
        default=15,
        help="Timeout for each login attempt (for login scenario)",
    )
    parser.add_argument(
        "--hold_connection_sec",
        type=int,
        default=10,
        help="How long successful clients should hold connection (for login scenario)",
    )

    # Private_chat scenario parameters
    parser.add_argument(
        "--messages_per_client",
        type=int,
        default=5,
        help="Number of messages each client should send (for message scenarios)",
    )
    parser.add_argument(
        "--message_interval_sec",
        type=float,
        default=1.0,
        help="Interval between messages in seconds",
    )
    # Group_chat scenario parameters
    parser.add_argument(
        "--groups_per_test",
        type=int,
        default=2,
        help="Number of groups to create for testing (group_chat scenario)",
    )

    # Test database path
    parser.add_argument(
        "--test_db_path",
        type=str,
        default="./stress_test.db",
        help="Path to test database file",
    )

    # Logging and reporting
    parser.add_argument(
        "--log_level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
    )
    parser.add_argument(
        "--report_filepath",
        type=str,
        default=None,
        help="Custom filename for the JSON report (will be saved in scripts/stress/output/)",
    )

    # Server configuration
    parser.add_argument(
        "--server_host",
        type=str,
        help="Server hostname or IP address (overrides config)",
    )
    parser.add_argument(
        "--server_port", type=int, help="Server port (overrides config)"
    )

    return parser.parse_args()


async def main() -> None:
    """Main entry point for the stress test runner."""
    args = parse_arguments()

    # Ensure logs directory exists
    os.makedirs("logs", exist_ok=True)

    # Generate the report filename first (without extension) to use in log filename
    report_filepath = Path(get_report_filename(args))
    report_base = report_filepath.stem  # Get filename without extension

    # Setup logging with the same base filename
    log_filename = f"logs/stress_runner_{report_base}.log"
    setup_logging(console_level=args.log_level, file_path=log_filename)

    # Reset the test database before starting the test
    await reset_test_database(args.test_db_path)

    # Load client configuration or create default if file not found
    try:
        client_config = load_client_config(config_path=args.client_config_file)

        server_config = load_server_config(config_path=args.server_config_file)

        # Apply command line overrides for server host/port if specified
        if args.server_host:
            server_config.server_host = args.server_host
        if args.server_port:
            server_config.server_port = args.server_port

        # Apply command line overrides for server host/port if specified
        if args.server_host:
            if server_config.server_host != client_config.server_host:
                logger.warning(
                    f"Server host in config file ({server_config.server_host}) does not match command line argument ({args.server_host}). Using command line argument."
                )
                client_config.server_host = args.server_host

        if args.server_port:
            if server_config.server_port != client_config.server_port:
                logger.warning(
                    f"Server port in config file ({server_config.server_port}) does not match command line argument ({args.server_port}). Using command line argument."
                )
                client_config.server_port = args.server_port

    except FileNotFoundError:
        logger.error(
            f"Client config file not found at {args.client_config_file}. Aborting test."
        )
        return

    # Always start the server according to the server config
    server_process = None
    try:
        # Start the server in the background
        server_process = await start_server(
            server_config=server_config,
            server_script=args.server_script,
            server_config_file=args.server_config_file,
        )

        if not server_process and not is_server_running(
            client_config.server_host, client_config.server_port
        ):
            logger.error(
                f"Could not start server and no server is running on {client_config.server_host}:{client_config.server_port}. Aborting."
            )
            return

    except Exception as e:
        logger.error(f"Failed to start server: {e}")
        if not is_server_running(client_config.server_host, client_config.server_port):
            logger.error(
                f"No server running on {client_config.server_host}:{client_config.server_port}. Aborting test."
            )
            return

    # Get the scenario class
    scenario_class = SCENARIO_MAP.get(args.scenario)
    if not scenario_class:
        logger.error(f"Unknown scenario: {args.scenario}")
        return

    # Create the scenario instance
    scenario_instance = scenario_class(  # type: ignore
        client_config=client_config,
        common_args=args,
    )

    logger.info(
        f"Starting stress test for scenario: {args.scenario} with {args.num_clients} clients..."
    )
    logger.info(
        f"Server target: {client_config.server_host}:{client_config.server_port}"
    )

    try:
        # Execute the scenario
        report = await scenario_instance.execute()

        logger.info(f"Stress test finished for scenario: {args.scenario}")

        # Print report to console
        print("\n" + "=" * 30 + " TEST REPORT " + "=" * 30)
        print(
            json.dumps(report, indent=4, default=str)
        )  # default=str handles non-serializable objects
        print("=" * 73)

        # Save report to file
        try:
            with open(report_filepath, "w") as f:
                json.dump(report, f, indent=4, default=str)
            logger.info(f"Report saved to {report_filepath}")
        except Exception as e:
            logger.error(f"Failed to save report to {report_filepath}: {e}")
    finally:
        # Stop server if we started it
        if server_process:
            await stop_server(server_process)


if __name__ == "__main__":
    asyncio.run(main())
