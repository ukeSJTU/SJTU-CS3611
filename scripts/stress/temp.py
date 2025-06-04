import asyncio
import json
import socket
import subprocess
import time
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional

# 假设 ClientCore, ClientConfig, ServerConfig, load_client_config, load_server_config, logger 已正确导入
from src.client.core.client import ClientCore
from src.common.config import ClientConfig, load_client_config, load_server_config
from src.common.logger import logger


@dataclass
class LoginAttemptStats:
    client_id: int
    login_duration_seconds: float
    login_success: bool
    error_message: str = ""


@dataclass
class LoginSummaryReport:
    test_config: Dict
    total_clients: int
    logins_successful: int
    logins_failed: int
    login_success_rate: float
    average_login_duration_seconds: float  # For successful logins
    client_details: List[Dict]


def is_server_running(host: str, port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(1)  # Reduced timeout for faster checks
            result = sock.connect_ex((host, port))
            return result == 0
    except Exception:
        return False


async def _wait_for_auth_status(
    client_instance: "ClientCore", client_id: int, poll_interval: float = 0.1
):
    """一个辅助协程，轮询认证状态。"""
    # In our placeholder ClientCore, is_authenticated() is a method.
    # If app_state.is_authenticated is a callable attribute:
    # while not client_instance.app_state.is_authenticated():
    while (
        not client_instance.app_state.is_authenticated()
    ):  # Using the method for placeholder
        # logger.debug(f"Client {client_id}: (wait_for_auth_status) waiting for login...")
        await asyncio.sleep(poll_interval)
    return True


async def stop_server(
    server_process: Optional[subprocess.Popen],
) -> None:  # Added Optional
    if server_process:
        try:
            logger.info(f"Stopping server (PID: {server_process.pid})")
            server_process.terminate()
            try:
                server_process.wait(timeout=5)  # Reduced wait
            except subprocess.TimeoutExpired:
                logger.warning("Server didn't stop gracefully, forcing shutdown")
                server_process.kill()
                server_process.wait()
            logger.info("Server stopped successfully")
        except Exception as e:
            logger.error(f"Error stopping server: {e}")


class LoginScenario:
    def __init__(
        self,
        client_config: ClientConfig,
        number_of_clients: int,
        concurrent_limit: Optional[int] = None,
        stagger_delay: float = 0,
    ):
        self.client_config = client_config
        self.clients: Dict[int, ClientCore] = {}
        self.number_of_clients = number_of_clients
        self.concurrent_limit = concurrent_limit
        self.stagger_delay = stagger_delay
        self.login_attempt_stats: List[
            LoginAttemptStats
        ] = []  # Changed from client_stats
        self._create_clients()

    def _create_clients(self) -> None:
        for i in range(self.number_of_clients):
            self.clients[i] = ClientCore(self.client_config)

    async def _run_single_client_simulation(self, client_id: int) -> None:
        logger.info(f"Client {client_id}: Starting simulation.")

        current_loop = asyncio.get_running_loop()  # Get current event loop

        login_duration_seconds = 0.0
        login_successful = False
        login_error_message = ""
        login_timeout_seconds = 20.0  # Reduced timeout for testing
        login_op_start_time = None  # Initialize for safety

        try:
            # Connect (in executor)
            logger.debug(f"Client {client_id}: Attempting connect...")
            await current_loop.run_in_executor(None, self.clients[client_id].connect)
            logger.info(f"Client {client_id}: Connected successfully.")

            # Login operation
            login_op_start_time = time.monotonic()

            # username_for_test = f"user_{client_id + 1:04d}"
            # For testing failure:
            username_for_test = f"user_{client_id + 1:04d}"
            if (
                client_id % 5 == 0 and client_id != 0
            ):  # Make some clients fail login for testing report
                # username_for_test = f"user_fail_{client_id + 1:04d}"
                pass

            send_login_result = self.clients[client_id].login(
                username=username_for_test,
                password=f"password{client_id + 1}",
            )

            if send_login_result:
                try:
                    await asyncio.wait_for(
                        _wait_for_auth_status(self.clients[client_id], client_id),
                        timeout=login_timeout_seconds,
                    )
                    login_successful = True
                    logger.info(f"Client {client_id}: Login authentication successful.")
                except asyncio.TimeoutError:
                    login_error_message = "Login authentication timed out"
                    logger.warning(
                        f"Client {client_id}: {login_error_message} after {login_timeout_seconds}s."
                    )
                except Exception as e:
                    login_error_message = f"Exception during login wait: {str(e)}"
                    logger.error(f"Client {client_id}: {login_error_message}")
            else:
                login_error_message = "Initial login send failed"
                logger.warning(f"Client {client_id}: {login_error_message}")

            login_duration_seconds = time.monotonic() - login_op_start_time

            if login_successful:
                logger.info(
                    f"Client {client_id}: Login SUCCEEDED in {login_duration_seconds:.3f}s."
                )
            else:
                logger.info(
                    f"Client {client_id}: Login FAILED in {login_duration_seconds:.3f}s. Reason: {login_error_message}"
                )

            # Disconnect (necessary cleanup, but not timed for the report)
            # Disconnect (in executor)
            # logger.debug(f"Client {client_id}: Attempting disconnect...")
            await current_loop.run_in_executor(None, self.clients[client_id].disconnect)
            logger.info(f"Client {client_id}: Disconnected successfully.")

        except Exception as e:
            # This catches errors in connect/disconnect or unexpected errors
            login_successful = False  # Ensure login is marked as failed
            login_error_message = f"Simulation error: {str(e)}"
            logger.error(f"Client {client_id}: {login_error_message}")
            # If login_op_start_time was set, duration might be partial.
            # If error occurred before login_op_start_time, duration remains 0.
            if (
                login_op_start_time is not None and login_duration_seconds == 0
            ):  # Check if login_op_start_time was initialized
                login_duration_seconds = time.monotonic() - login_op_start_time

        self.login_attempt_stats.append(
            LoginAttemptStats(
                client_id=client_id,
                login_duration_seconds=login_duration_seconds,
                login_success=login_successful,
                error_message=login_error_message,
            )
        )
        logger.info(f"Client {client_id}: Simulation finished.")

    async def execute(self) -> None:
        logger.info(f"Starting test execution with {self.number_of_clients} clients.")
        logger.info(
            f"Concurrent limit: {self.concurrent_limit}, Stagger delay: {self.stagger_delay}s"
        )

        start_time = time.monotonic()

        if self.concurrent_limit:
            logger.info(f"Using concurrent limit: {self.concurrent_limit}")
            semaphore = asyncio.Semaphore(self.concurrent_limit)

            async def limited_client_sim(client_id: int):
                async with semaphore:
                    await self._run_single_client_simulation(client_id)

            tasks = [limited_client_sim(i) for i in range(self.number_of_clients)]
        elif self.stagger_delay > 0:
            logger.info(f"Using stagger delay: {self.stagger_delay}s")
            tasks = []
            for i in range(self.number_of_clients):
                task = asyncio.create_task(self._run_single_client_simulation(i))
                tasks.append(task)
                if i < self.number_of_clients - 1:
                    await asyncio.sleep(self.stagger_delay)
        else:
            logger.info("Using simultaneous start (maximum concurrency)")
            tasks = [
                self._run_single_client_simulation(i)
                for i in range(self.number_of_clients)
            ]

        await asyncio.gather(*tasks)

        total_execution_time = time.monotonic() - start_time
        logger.info(f"All client simulations completed in {total_execution_time:.3f}s.")
        self._generate_summary_report()

    def _generate_summary_report(self) -> None:
        logins_successful_count = sum(
            1 for stat in self.login_attempt_stats if stat.login_success
        )
        total_clients = len(self.login_attempt_stats)
        logins_failed_count = total_clients - logins_successful_count

        login_success_rate = (
            (logins_successful_count / total_clients * 100) if total_clients > 0 else 0
        )

        successful_login_durations = [
            stat.login_duration_seconds
            for stat in self.login_attempt_stats
            if stat.login_success
        ]
        average_login_duration = (
            sum(successful_login_durations) / len(successful_login_durations)
            if successful_login_durations
            else 0
        )

        summary = LoginSummaryReport(
            test_config={
                "number_of_clients": self.number_of_clients,
                "concurrent_limit": self.concurrent_limit,
                "stagger_delay": self.stagger_delay,
            },
            total_clients=total_clients,
            logins_successful=logins_successful_count,
            logins_failed=logins_failed_count,
            login_success_rate=login_success_rate,
            average_login_duration_seconds=average_login_duration,
            client_details=[asdict(stat) for stat in self.login_attempt_stats],
        )

        test_type = "simultaneous"
        if self.concurrent_limit:
            test_type = f"concurrent_{self.concurrent_limit}"
        elif self.stagger_delay > 0:
            test_type = f"stagger_{self.stagger_delay:.1f}".replace(
                ".", "_"
            )  # Ensure filename friendly

        report_filename = f"login_load_test_report_{test_type}_{int(time.time())}.json"
        try:
            with open(report_filename, "w", encoding="utf-8") as f:
                json.dump(asdict(summary), f, indent=2, ensure_ascii=False)
            logger.info(f"Summary report saved to {report_filename}")
        except IOError as e:
            logger.error(f"Failed to save summary report to {report_filename}: {e}")

        logger.info("--- Login Test Summary ---")
        logger.info(f"Total Clients Attempted: {summary.total_clients}")
        logger.info(f"Logins Successful: {summary.logins_successful}")
        logger.info(f"Logins Failed: {summary.logins_failed}")
        logger.info(f"Login Success Rate: {summary.login_success_rate:.2f}%")
        logger.info(
            f"Average Login Duration (for successful): {summary.average_login_duration_seconds:.3f}s"
        )


def drain_pipe(pipe, prefix):
    try:
        for line in iter(pipe.readline, ""):
            logger.debug(f"[{prefix}] {line.strip()}")
    finally:
        pipe.close()


async def main() -> None:
    import threading

    # Using placeholder configs for standalone run
    client_config = load_client_config(config_path="configs/client.test.toml")
    server_config = load_server_config(config_path="configs/server.test.toml")

    logger.info(f"Client Config: {client_config}")
    logger.info(f"Server Config: {server_config}")

    server_process = subprocess.Popen(
        ["python", "src/server/main.py", "--config_file", "configs/server.test.toml"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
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
    while not is_server_running(server_config.server_host, server_config.server_port):
        logger.info("Waiting for server to start...")
        await asyncio.sleep(1)
    logger.info("Server is running.")

    test_scenarios = [
        # {
        #     "clients": 5,
        #     "concurrent_limit": None,
        #     "stagger_delay": 0,
        #     "desc": "Simultaneous",
        # },
        # {
        #     "clients": 10,
        #     "concurrent_limit": 5,
        #     "stagger_delay": 0,
        #     "desc": "Concurrent Limit 5",
        # },
        {
            "clients": 50,
            "concurrent_limit": None,
            "stagger_delay": 1.0,
            "desc": "Stagger Delay 1s",
        },
    ]

    for i, scenario_params in enumerate(test_scenarios):
        desc = scenario_params.pop("desc")  # Get description
        logger.info(
            f"\n--- Starting Test Scenario {i + 1}/{len(test_scenarios)}: {desc} ({scenario_params}) ---"
        )

        login_scenario_runner = LoginScenario(  # Renamed variable for clarity
            client_config,
            scenario_params["clients"],
            scenario_params["concurrent_limit"],
            scenario_params["stagger_delay"],
        )
        await login_scenario_runner.execute()

        if i < len(test_scenarios) - 1:
            logger.info(
                "Waiting 3 seconds before next test scenario..."
            )  # Reduced wait
            await asyncio.sleep(3)

    await stop_server(server_process)
    logger.info("All test scenarios completed.")


if __name__ == "__main__":
    asyncio.run(main())
