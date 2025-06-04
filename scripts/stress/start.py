#!/usr/bin/env python3
"""
Stress test runner for Whisper application.

This script provides a command-line interface to run various stress test
scenarios against the Whisper application.
"""

import argparse
import asyncio
import json
import os
import socket
import subprocess
import time
from pathlib import Path
from typing import Dict, Optional, Type

# Import stress test scenarios
from scripts.stress.scenarios.base_scenario import StressTestScenario
from scripts.stress.scenarios.concurrent_login_scenario import ConcurrentLoginScenario
from scripts.stress.scenarios.group_chat_scenario import GroupChatScenario
from scripts.stress.scenarios.private_chat_scenario import PrivateChatScenario
from src.common.config import (
    ClientConfig,
    ServerConfig,
    load_client_config,
    load_server_config,
)
from src.common.logger import logger, setup_logging

# Define test-specific config paths
TEST_CLIENT_CONFIG_PATH = "configs/client.test.toml"
TEST_SERVER_CONFIG_PATH = "configs/server.test.toml"

# Map of scenario names to scenario classes
SCENARIO_MAP: Dict[str, Type[StressTestScenario]] = {
    "login": ConcurrentLoginScenario,
    "private_chat": PrivateChatScenario,
    "group_chat": GroupChatScenario,
    # Add more scenarios here as they are implemented
}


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
        "--config_file",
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
        "--report_file",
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


def create_default_client_config() -> ClientConfig:
    """
    Create a default client configuration when the config file is not found.

    Returns:
        A basic ClientConfig object with default values
    """
    from src.common.config import LogConfig, TLSClientConfig

    return ClientConfig(
        server_host="localhost",
        server_port=8443,
        log=LogConfig(
            level="INFO",
            file_path="logs/stress_client.log",
            format="{time} | {level} | {message}",
            rotation="1 MB",
            retention="7 days",
        ),
        tls=TLSClientConfig(enabled=False),
        default_username="stress_tester",
    )


def is_server_running(host: str, port: int) -> bool:
    """
    Check if a server is running at the specified host and port.

    Args:
        host: The hostname or IP address
        port: The port number

    Returns:
        True if server is running, False otherwise
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(2)
            result = sock.connect_ex((host, port))
            return result == 0
    except Exception:
        return False


async def wait_for_server_ready(host: str, port: int, timeout: int = 30) -> bool:
    """
    Wait for server to be ready at the specified host and port.

    Args:
        host: The hostname or IP address
        port: The port number
        timeout: Maximum time to wait in seconds

    Returns:
        True if server is ready, False if timeout occurred
    """
    start_time = time.time()
    while time.time() - start_time < timeout:
        if is_server_running(host, port):
            logger.info(f"Server is ready on {host}:{port}")
            return True

        # Log progress during waiting
        if (time.time() - start_time) % 5 < 0.1:  # Log approximately every 5 seconds
            logger.info(
                f"Waiting for server to start on {host}:{port}... ({int(time.time() - start_time)}s elapsed)"
            )

        await asyncio.sleep(1)

    logger.error(f"Server failed to start within {timeout} seconds")
    return False


async def start_server(
    server_config: ServerConfig,
    server_script: str,
    test_db_path: str,
    server_config_file: str,
) -> Optional[subprocess.Popen]:
    """
    Start the server for testing in a non-blocking way.

    Args:
        server_config: Server configuration
        server_script: Path to the server script
        test_db_path: Path to test database
        server_config_file: Path to the server configuration file

    Returns:
        Server process or None if failed
    """
    try:
        # Check if server is already running
        if is_server_running(server_config.server_host, server_config.server_port):
            logger.info(
                f"Server already running on {server_config.server_host}:{server_config.server_port}"
            )
            return None

        logger.info(
            f"Starting server on {server_config.server_host}:{server_config.server_port}"
        )

        script_path = Path(server_script)
        if not script_path.exists():
            logger.error(f"Server script not found: {script_path}")
            return None

        # Start server using the config file
        cmd = [
            "python",
            str(script_path),
            "--config_file",
            server_config_file,
        ]

        # Set environment variables for test mode
        env = os.environ.copy()
        env["TEST_MODE"] = "1"

        logger.debug(f"Starting server with command: {' '.join(cmd)}")

        # Start the server process in the background
        server_process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
            start_new_session=True,  # This creates a new process group to better isolate the server
        )

        # Start a thread to log server output for debugging
        def log_server_output(process):
            while True:
                stdout_line = process.stdout.readline() if process.stdout else ""
                stderr_line = process.stderr.readline() if process.stderr else ""

                if stdout_line:
                    logger.debug(f"Server stdout: {stdout_line.strip()}")
                if stderr_line:
                    logger.error(f"Server stderr: {stderr_line.strip()}")

                if not stdout_line and not stderr_line and process.poll() is not None:
                    break

        import threading

        log_thread = threading.Thread(
            target=log_server_output, args=(server_process,), daemon=True
        )
        log_thread.start()

        # Wait for server to be ready
        if await wait_for_server_ready(
            server_config.server_host, server_config.server_port, timeout=45
        ):
            logger.info(f"Server started successfully (PID: {server_process.pid})")
            return server_process
        else:
            # Kill the process if it didn't start properly
            logger.error("Server failed to start within timeout period")
            if server_process.poll() is None:  # If process is still running
                server_process.terminate()
                try:
                    server_process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server_process.kill()

            # Check if there's any error output from the server
            if server_process.stderr:
                error_output = server_process.stderr.read()
                if error_output:
                    logger.error(f"Server error output: {error_output}")

            return None

    except Exception as e:
        logger.error(f"Failed to start server: {e}")
        return None


async def stop_server(server_process: subprocess.Popen) -> None:
    """
    Stop the server process.

    Args:
        server_process: Server process to stop
    """
    if server_process:
        try:
            logger.info(f"Stopping server (PID: {server_process.pid})")

            # Try graceful termination
            server_process.terminate()

            try:
                server_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                # Force kill if it doesn't terminate
                logger.warning("Server didn't stop gracefully, forcing shutdown")
                server_process.kill()
                server_process.wait()

            logger.info("Server stopped successfully")

        except Exception as e:
            logger.error(f"Error stopping server: {e}")


def get_report_filename(args: argparse.Namespace) -> str:
    """
    Generate a descriptive report filename based on test parameters.

    Args:
        args: Command line arguments

    Returns:
        A descriptive filename for the report
    """
    # Create output directory if it doesn't exist
    output_dir = Path("scripts/stress/output")
    output_dir.mkdir(parents=True, exist_ok=True)

    # If user specified a report filename, use it
    if args.report_file:
        return str(output_dir / args.report_file)

    # Otherwise generate a descriptive name
    timestamp = time.strftime("%Y%m%d_%H%M%S")

    # Basic info: scenario, timestamp, number of clients
    filename = f"{args.scenario}_c{args.num_clients}_{timestamp}"

    # Add scenario-specific parameters
    if args.scenario == "login":
        filename += f"_timeout{args.login_timeout_sec}s_hold{args.hold_connection_sec}s"
    elif args.scenario in ["private_chat", "group_chat"]:
        filename += f"_msgs{args.messages_per_client}_int{args.message_interval_sec}s"
        if args.scenario == "group_chat":
            filename += f"_groups{args.groups_per_test}"

    # Add duration and ramp-up information
    filename += f"_dur{args.duration_sec}s_ramp{args.ramp_up_period_sec}s"

    return str(output_dir / f"{filename}.json")


async def reset_test_database(test_db_path: str) -> None:
    """
    Reset the test database by deleting and recreating it.

    This ensures that each test run starts with a clean database,
    preventing issues with unique constraints from previous test runs.

    Args:
        test_db_path: Path to the test database file
    """
    try:
        db_path = Path(test_db_path)

        # Check if database file exists and delete it
        if db_path.exists():
            logger.info(f"Removing existing test database: {test_db_path}")
            os.remove(test_db_path)

        # Also check for journal files and WAL files
        wal_file = db_path.with_suffix(db_path.suffix + "-wal")
        if wal_file.exists():
            os.remove(wal_file)

        shm_file = db_path.with_suffix(db_path.suffix + "-shm")
        if shm_file.exists():
            os.remove(shm_file)

        journal_file = db_path.with_suffix(db_path.suffix + "-journal")
        if journal_file.exists():
            os.remove(journal_file)

        logger.info("Database reset completed successfully")
    except Exception as e:
        logger.error(f"Error resetting database: {e}")


async def main() -> None:
    """Main entry point for the stress test runner."""
    args = parse_arguments()

    # Ensure logs directory exists
    os.makedirs("logs", exist_ok=True)

    # Generate the report filename first (without extension) to use in log filename
    report_path = Path(get_report_filename(args))
    report_base = report_path.stem  # Get filename without extension

    # Setup logging with the same base filename
    log_filename = f"logs/stress_runner_{report_base}.log"
    setup_logging(console_level=args.log_level, file_path=log_filename)

    # Reset the test database before starting the test
    await reset_test_database(args.test_db_path)

    # Load client configuration or create default if file not found
    try:
        client_config = load_client_config(config_path=args.config_file)

        # Apply command line overrides for server host/port if specified
        if args.server_host:
            client_config.server_host = args.server_host
        if args.server_port:
            client_config.server_port = args.server_port

    except FileNotFoundError:
        logger.warning(
            f"Client config file not found at {args.config_file}, using default configuration"
        )
        client_config = create_default_client_config()

        # Apply command line overrides for server host/port if specified
        if args.server_host:
            client_config.server_host = args.server_host
        if args.server_port:
            client_config.server_port = args.server_port

    # Always start the server according to the server config
    server_process = None
    try:
        server_config = load_server_config(config_path=args.server_config_file)

        # Apply command line overrides for server host/port if specified
        if args.server_host:
            server_config.server_host = args.server_host
        if args.server_port:
            server_config.server_port = args.server_port

        # Update client config to match server config
        client_config.server_host = server_config.server_host
        client_config.server_port = server_config.server_port

        # Start the server in the background
        server_process = await start_server(
            server_config=server_config,
            server_script=args.server_script,
            test_db_path=args.test_db_path,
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

        # Get descriptive report filename
        report_file = get_report_filename(args)

        # Save report to file
        try:
            with open(report_file, "w") as f:
                json.dump(report, f, indent=4, default=str)
            logger.info(f"Report saved to {report_file}")
        except Exception as e:
            logger.error(f"Failed to save report to {report_file}: {e}")
    finally:
        # Stop server if we started it
        if server_process:
            await stop_server(server_process)


if __name__ == "__main__":
    asyncio.run(main())
