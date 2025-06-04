import argparse
import asyncio
import json
import os
import socket
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from src.common.config import ServerConfig
from src.common.logger import logger


@dataclass
class LoginAttemptStats:
    """Statistics for a single login attempt."""

    client_id: int
    login_duration_seconds: float
    login_success: bool
    error_message: str = ""


@dataclass
class LoginSummaryReport:
    """Summary report for login stress test."""

    test_config: Dict
    total_clients: int
    logins_successful: int
    logins_failed: int
    login_success_rate: float
    average_login_duration_seconds: float  # For successful logins
    client_details: List[Dict]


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


def drain_pipe(pipe, prefix):
    """
    Drain a pipe and log its output with a prefix.

    Args:
        pipe: The pipe to drain
        prefix: Prefix to add to each log line
    """
    try:
        for line in iter(pipe.readline, ""):
            logger.debug(f"[{prefix}] {line.strip()}")
    finally:
        pipe.close()


async def start_server(
    server_config: ServerConfig,
    server_script: str,
    server_config_file: str,
) -> Optional[subprocess.Popen]:
    """
    Start the server for testing in a non-blocking way.

    Args:
        server_config: Server configuration
        server_script: Path to the server script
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

        if server_process.stdout:
            stdout_thread = threading.Thread(
                target=drain_pipe,
                args=(server_process.stdout, "SERVER_STDOUT"),
                daemon=True,
            )
            stdout_thread.start()
        if server_process.stderr:
            stderr_thread = threading.Thread(
                target=drain_pipe,
                args=(server_process.stderr, "SERVER_STDERR"),
                daemon=True,
            )
            stderr_thread.start()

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
    Generate a descriptive report file path based on test parameters.

    Args:
        args: Command line arguments

    Returns:
        A descriptive file path for the report
    """
    # Create output directory if it doesn't exist
    output_dir = Path("scripts/stress/output")
    output_dir.mkdir(parents=True, exist_ok=True)

    # If user specified a report filename, use it
    if args.report_filepath:
        return str(output_dir / args.report_filepath)

    # Otherwise generate a descriptive name
    timestamp = time.strftime("%Y%m%d_%H%M%S")

    # Basic info: scenario, timestamp, number of clients
    filename = f"{args.scenario}_c{args.num_clients}_{timestamp}"

    # Add scenario-specific parameters
    if args.scenario == "login":
        filename += f"_timeout{args.timeout_sec}s"
    elif args.scenario in ["private_chat", "group_chat"]:
        filename += f"_msgs{args.messages_per_client}_int{args.message_interval_sec}s"
        if args.scenario == "group_chat":
            filename += f"_groups{args.groups_per_test}"

    # Add duration information
    filename += f"_dur{args.duration_sec}s"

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


async def wait_for_auth_status(
    client_instance, client_id: int, poll_interval: float = 0.1
):
    """
    Helper coroutine to poll authentication status.

    Args:
        client_instance: Client instance to check authentication status
        client_id: ID of the client for logging
        poll_interval: How often to check authentication status in seconds

    Returns:
        True when authentication is successful
    """
    while not client_instance.app_state.is_authenticated():
        await asyncio.sleep(poll_interval)
    return True


def save_test_report(report: Dict, report_filepath: str) -> None:
    """
    Save test report to a JSON file.

    Args:
        report: Dictionary containing test report data
        report_filepath: Path to save the report
    """
    try:
        with open(report_filepath, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        logger.info(f"Summary report saved to {report_filepath}")
    except IOError as e:
        logger.error(f"Failed to save summary report to {report_filepath}: {e}")
