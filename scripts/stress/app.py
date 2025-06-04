"""WebSocket-based stress test runner application.

This Flask application provides a web interface for running stress tests
and displaying real-time results via WebSockets.
"""

import json
import os
import re
import subprocess

# Add project root to path to ensure imports work
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from flask import Flask, render_template
from flask_socketio import SocketIO, emit

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

app = Flask(__name__)
app.config["SECRET_KEY"] = "test-key"
socketio = SocketIO(app, cors_allowed_origins="*")


class StressTestRunner:
    """Manages the execution and monitoring of stress tests."""

    def __init__(self) -> None:
        """Initialize the stress test runner with default values."""
        self.is_running: bool = False
        self.process: Optional[subprocess.Popen] = None
        self.current_progress: float = 0
        self.accumulated_data: Dict[str, Union[int, float]] = {
            "connections": 0,
            "success": 0,
            "failed": 0,
            "avg_time": 0,
            "total_ops": 0,
        }
        self.start_time: Optional[float] = None
        self.test_duration: int = 30  # Default test duration in seconds

    def run_test(self, params: Dict[str, Any]) -> None:
        """Run the stress test with the specified parameters.

        Args:
            params: Dictionary containing test parameters including scenario,
                   num_clients, and duration.
        """
        self.is_running = True
        self.current_progress = 0
        self.accumulated_data = {
            "connections": 0,
            "success": 0,
            "failed": 0,
            "avg_time": 0,
            "total_ops": 0,
        }
        self.start_time = time.time()
        self.test_duration = (
            int(params.get("timeout_sec", 15)) * 2
        )  # Use timeout as a basis for test duration

        # Ensure output directory exists
        output_dir = Path("scripts/stress/output")
        output_dir.mkdir(parents=True, exist_ok=True)

        # Get absolute paths to ensure we're running from the correct directory
        script_path = Path("scripts/stress/start.py").absolute()

        # Build command with proper parameters
        cmd: List[str] = [
            sys.executable,  # Use the current Python executable
            str(script_path),
            params.get("scenario", "login"),
            "--num_clients",
            str(params.get("num_clients", 10)),
            "--timeout_sec",
            str(params.get("timeout_sec", 15)),
        ]

        # Add scenario-specific parameters
        if params.get("scenario") in ["private_chat", "group_chat"]:
            if "messages_per_client" in params:
                cmd.extend(
                    ["--messages_per_client", str(params.get("messages_per_client", 5))]
                )
            if "message_interval_sec" in params:
                cmd.extend(
                    [
                        "--message_interval_sec",
                        str(params.get("message_interval_sec", 1.0)),
                    ]
                )

            if params.get("scenario") == "group_chat" and "groups_per_test" in params:
                cmd.extend(["--groups_per_test", str(params.get("groups_per_test", 2))])

        # Add server configuration if provided
        if params.get("server_host"):
            cmd.extend(["--server_host", str(params.get("server_host"))])
        if params.get("server_port"):
            cmd.extend(["--server_port", str(params.get("server_port"))])

        # Add log level
        if "log_level" in params:
            cmd.extend(["--log_level", str(params.get("log_level", "INFO"))])
        else:
            cmd.extend(["--log_level", "INFO"])

        try:
            print(f"Executing command: {' '.join(cmd)}")
            socketio.emit(
                "test_started",
                {"message": f"开始测试: {params.get('scenario', 'login')}"},
            )

            # Start progress monitoring thread
            progress_thread = threading.Thread(target=self._monitor_progress)
            progress_thread.daemon = True
            progress_thread.start()

            # Set up environment for the subprocess
            env = os.environ.copy()
            # Make sure PYTHONPATH includes the project root
            project_root = Path(__file__).parent.parent.parent.absolute()
            if "PYTHONPATH" in env:
                env["PYTHONPATH"] = f"{project_root}:{env['PYTHONPATH']}"
            else:
                env["PYTHONPATH"] = str(project_root)

            # Set working directory to project root
            cwd = project_root

            print(f"Running with CWD: {cwd}")
            print(f"PYTHONPATH: {env.get('PYTHONPATH')}")

            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True,
                env=env,
                cwd=cwd,
            )

            # Read output in real-time with better error handling
            while self.is_running and self.process.poll() is None:
                if self.process.stdout:
                    try:
                        output = self.process.stdout.readline()
                        if output:
                            print(f"STDOUT: {output.strip()}")
                            self.parse_and_emit_data(output.strip())
                    except Exception as e:
                        print(f"Error reading stdout: {e}")

                # Also check stderr for any errors
                if self.process.stderr:
                    try:
                        error = self.process.stderr.readline()
                        if error:
                            print(f"STDERR: {error.strip()}")
                            socketio.emit(
                                "test_log",
                                {
                                    "message": f"ERROR: {error.strip()}",
                                    "level": "error",
                                },
                            )
                    except Exception as e:
                        print(f"Error reading stderr: {e}")

                time.sleep(0.1)

            # Handle test completion
            if self.process and self.process.poll() is not None:
                # Read any remaining output
                if self.process.stdout:
                    for line in self.process.stdout:
                        self.parse_and_emit_data(line.strip())

                if self.process.poll() == 0:
                    # Look for the latest report file
                    report_files = list(Path("scripts/stress/output").glob("*.json"))
                    if report_files:
                        latest_report = max(
                            report_files, key=lambda p: p.stat().st_mtime
                        )
                        try:
                            with open(latest_report, "r") as f:
                                final_results = json.load(f)
                            socketio.emit(
                                "test_completed",
                                {"message": "测试完成", "results": final_results},
                            )
                        except (FileNotFoundError, json.JSONDecodeError) as e:
                            socketio.emit(
                                "test_completed",
                                {"message": f"测试完成，但结果处理出错: {str(e)}"},
                            )
                    else:
                        socketio.emit(
                            "test_completed", {"message": "测试完成，但未找到结果文件"}
                        )
                else:
                    error_output = ""
                    if self.process.stderr:
                        error_output = self.process.stderr.read()
                    socketio.emit(
                        "test_error",
                        {
                            "error": f"测试失败，退出代码: {self.process.poll()}",
                            "details": error_output,
                        },
                    )

        except Exception as e:
            socketio.emit("test_error", {"error": str(e)})
        finally:
            self.is_running = False
            self.process = None
            socketio.emit("test_finished", {"message": "测试运行结束"})

    def _monitor_progress(self) -> None:
        """Monitor and update test progress based on elapsed time."""
        while self.is_running and self.start_time is not None:
            elapsed = time.time() - self.start_time
            progress = min(100.0, (elapsed / self.test_duration) * 100)
            self.current_progress = progress
            socketio.emit("progress_update", {"progress": self.current_progress})

            # If we've reached the end of the test duration, wait a bit longer for processing
            if progress >= 100.0:
                time.sleep(5)
                break

            time.sleep(1)  # Update progress every second

    def parse_and_emit_data(self, output_line: str) -> None:
        """Parse test script output and emit data via WebSocket.

        Args:
            output_line: A line of output from the test script.
        """
        try:
            # First, always emit the raw log line for debugging
            socketio.emit("raw_log", {"message": output_line})

            # Extract metrics from log lines
            if "SUCCESS" in output_line or "FAILED" in output_line:
                # Parse metrics data
                stats = self._extract_metrics_from_line(output_line)
                if stats:
                    # Accumulate data
                    success_count = stats.get("success", 0)
                    failed_count = stats.get("failed", 0)
                    if isinstance(success_count, (int, float)) and isinstance(
                        failed_count, (int, float)
                    ):
                        self.accumulated_data["total_ops"] += (
                            success_count + failed_count
                        )

                    # Send current moment's data
                    current_data = {
                        "timestamp": datetime.now().isoformat(),
                        "active_connections": stats.get("connections", 0),
                        "successful_operations": stats.get("success", 0),
                        "failed_operations": stats.get("failed", 0),
                        "avg_response_time": stats.get("avg_time", 0),
                        "operations_per_second": stats.get("ops_per_sec", 0),
                        "total_success": self.accumulated_data["total_ops"],
                        "progress": self.current_progress,
                    }

                    socketio.emit("realtime_data", current_data)

            # Look for specific patterns in the output
            elif "Starting test execution" in output_line:
                socketio.emit(
                    "test_status",
                    {"status": "running", "message": "Test execution started"},
                )

            elif "test execution failed" in output_line.lower():
                socketio.emit(
                    "test_status", {"status": "error", "message": output_line}
                )

            # Extract JSON report data
            elif (
                "TEST REPORT" in output_line
                or "{" in output_line
                and "}" in output_line
            ):
                json_match = re.search(r"\{.*\}", output_line)
                if json_match:
                    try:
                        json_data = json.loads(json_match.group(0))
                        socketio.emit("report_data", json_data)
                    except json.JSONDecodeError:
                        pass  # Ignore invalid JSON

            # Regular logs
            else:
                # Filter and categorize logs
                log_level = "info"
                if "ERROR" in output_line:
                    log_level = "error"
                elif "WARNING" in output_line:
                    log_level = "warning"
                elif "DEBUG" in output_line:
                    log_level = "debug"

                # Filter out noise and send important logs
                if output_line.strip() and not (
                    log_level == "debug" and not output_line.startswith("DEBUG")
                ):
                    socketio.emit(
                        "test_log", {"message": output_line, "level": log_level}
                    )

        except Exception as e:
            print(f"解析输出失败: {e}, 原始输出: {output_line}")
            # Still try to emit the raw line even if parsing failed
            socketio.emit("test_log", {"message": output_line, "level": "raw"})

    def _extract_metrics_from_line(
        self, line: str
    ) -> Dict[str, Union[int, float, str]]:
        """Extract metrics from log lines.

        Args:
            line: A line of output from the test script.

        Returns:
            Dictionary containing extracted metrics.
        """
        metrics: Dict[str, Union[int, float, str]] = {}

        # Extract client count
        client_match = re.search(r"Client (\d+)", line)
        if client_match:
            metrics["client_id"] = int(client_match.group(1))

        # Extract success/failure
        if "SUCCESS" in line:
            metrics["success"] = 1
            metrics["failed"] = 0
        elif "FAILED" in line:
            metrics["success"] = 0
            metrics["failed"] = 1

        # Extract timing information
        time_match = re.search(r"in (\d+\.\d+)s", line)
        if time_match:
            metrics["avg_time"] = float(time_match.group(1)) * 1000  # Convert to ms

        # Look for more specific metrics
        if "Login" in line or "Authentication" in line:
            metrics["operation_type"] = "login"
        elif "Connection" in line:
            metrics["operation_type"] = "connection"
        elif "Message" in line:
            metrics["operation_type"] = "message"

        # Estimate connections from context
        if "Login" in line or "Connection" in line:
            metrics["connections"] = 1

        # Try to extract ops per second if available
        ops_match = re.search(r"(\d+\.\d+)\s*ops/sec", line)
        if ops_match:
            metrics["ops_per_sec"] = float(ops_match.group(1))

        return metrics

    def stop_test(self) -> None:
        """Stop the currently running test."""
        self.is_running = False
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
            self.process = None


# Create a single instance of the test runner
test_runner = StressTestRunner()


@app.route("/")
def index() -> str:
    """Render the main application page.

    Returns:
        The rendered HTML template.
    """
    return render_template("index.html")


@socketio.on("start_test")
def handle_start_test(data: Dict[str, Any]) -> None:
    """Handle a request to start a new test.

    Args:
        data: Dictionary containing test parameters.
    """
    if test_runner.is_running:
        emit("error", {"message": "测试正在运行中"})
        return

    # Validate required parameters
    required_params = ["scenario", "num_clients", "timeout_sec"]
    for param in required_params:
        if param not in data:
            emit("error", {"message": f"缺少必要参数: {param}"})
            return

    # Convert numeric parameters
    for param in [
        "num_clients",
        "timeout_sec",
        "messages_per_client",
        "groups_per_test",
    ]:
        if param in data and isinstance(data[param], str):
            try:
                if "." in data[param]:
                    data[param] = float(data[param])
                else:
                    data[param] = int(data[param])
            except ValueError:
                emit("error", {"message": f"参数 {param} 必须是数字"})
                return

    thread = threading.Thread(target=test_runner.run_test, args=(data,))
    thread.daemon = True
    thread.start()


@socketio.on("stop_test")
def handle_stop_test() -> None:
    """Handle a request to stop the current test."""
    test_runner.stop_test()
    emit("test_stopped", {"message": "测试已停止"})


@socketio.on("connect")
def handle_connect():
    """Handle client connection."""
    emit("connection_status", {"status": "connected"})


@app.route("/api/scenarios")
def get_scenarios() -> Dict[str, List[str]]:
    """Get available test scenarios.

    Returns:
        Dictionary with available scenarios.
    """
    scenarios = ["login", "private_chat", "group_chat"]
    return {"scenarios": scenarios}


@app.route("/api/test_status")
def get_test_status() -> Dict[str, Any]:
    """Get current test status.

    Returns:
        Dictionary with test status information.
    """
    return {
        "is_running": test_runner.is_running,
        "progress": test_runner.current_progress,
        "accumulated_data": test_runner.accumulated_data,
    }


@app.route("/api/run_test", methods=["GET"])
def run_test_direct() -> Dict[str, Any]:
    """Run a test directly via HTTP for debugging.

    Returns:
        Dictionary with test status.
    """
    if test_runner.is_running:
        return {"status": "error", "message": "A test is already running"}

    # Use default parameters for a simple test
    params = {
        "scenario": "login",
        "num_clients": 5,
        "timeout_sec": 15,
        "log_level": "DEBUG",
    }

    # Start the test in a background thread
    thread = threading.Thread(target=test_runner.run_test, args=(params,))
    thread.daemon = True
    thread.start()

    return {"status": "success", "message": "Test started", "params": params}


def check_environment() -> Dict[str, Any]:
    """Check if the environment is properly set up for running stress tests.

    Returns:
        Dictionary with environment status information.
    """
    result = {"status": "ok", "issues": [], "paths": {}}

    # Check if the stress test script exists
    script_path = Path("scripts/stress/start.py").absolute()
    result["paths"]["script_path"] = str(script_path)

    if not script_path.exists():
        result["status"] = "error"
        result["issues"].append(f"Stress test script not found: {script_path}")

    # Check if the output directory exists or can be created
    output_dir = Path("scripts/stress/output").absolute()
    result["paths"]["output_dir"] = str(output_dir)

    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        result["status"] = "error"
        result["issues"].append(f"Cannot create output directory: {e}")

    # Check Python executable
    result["paths"]["python_executable"] = sys.executable

    # Check current working directory
    result["paths"]["current_working_directory"] = str(Path.cwd())

    # Check if we can import required modules
    try:
        import scripts.stress.scenarios.base_scenario

        result["paths"]["base_scenario_module"] = (
            scripts.stress.scenarios.base_scenario.__file__
        )
    except ImportError as e:
        result["status"] = "error"
        result["issues"].append(f"Cannot import required module: {e}")

    return result


@app.route("/api/check_environment")
def api_check_environment() -> Dict[str, Any]:
    """API endpoint to check the environment.

    Returns:
        Dictionary with environment status information.
    """
    return check_environment()


def run_test_sync(params: Dict[str, Any] = None) -> Dict[str, Any]:
    """Run a stress test synchronously for debugging purposes.

    Args:
        params: Dictionary of parameters for the stress test

    Returns:
        Dictionary with test results
    """
    if params is None:
        params = {
            "scenario": "login",
            "num_clients": 3,
            "timeout_sec": 10,
            "log_level": "DEBUG",
        }

    # Initialize result dictionary
    result: Dict[str, Any] = {
        "command": "",
        "exit_code": None,
        "stdout": [],
        "stderr": [],
        "output_files": [],
    }

    try:
        # Get absolute paths
        script_path = Path("scripts/stress/start.py").absolute()
        project_root = Path(__file__).parent.parent.parent.absolute()

        # Build command
        cmd = [
            sys.executable,
            str(script_path),
            params.get("scenario", "login"),
            "--num_clients",
            str(params.get("num_clients", 3)),
            "--timeout_sec",
            str(params.get("timeout_sec", 10)),
            "--log_level",
            str(params.get("log_level", "DEBUG")),
        ]

        result["command"] = " ".join(cmd)
        print(f"Running sync test: {result['command']}")

        # Set up environment
        env = os.environ.copy()
        if "PYTHONPATH" in env:
            env["PYTHONPATH"] = f"{project_root}:{env['PYTHONPATH']}"
        else:
            env["PYTHONPATH"] = str(project_root)

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            universal_newlines=True,
            env=env,
            cwd=project_root,
        )

        # Read output in real-time
        while process.poll() is None:
            if process.stdout:
                output = process.stdout.readline()
                if output:
                    print(f"STDOUT: {output.strip()}")
                    result["stdout"].append(output.strip())

            if process.stderr:
                error = process.stderr.readline()
                if error:
                    print(f"STDERR: {error.strip()}")
                    result["stderr"].append(error.strip())

        # Get any remaining output
        if process.stdout:
            for line in process.stdout:
                result["stdout"].append(line.strip())

        if process.stderr:
            for line in process.stderr:
                result["stderr"].append(line.strip())

        result["exit_code"] = process.returncode

        # Check for output files
        output_dir = Path("scripts/stress/output")
        if output_dir.exists():
            result["output_files"] = [str(f) for f in output_dir.glob("*.json")]

    except Exception as e:
        result["error"] = str(e)

    return result


@app.route("/api/run_test_sync")
def api_run_test_sync() -> Dict[str, Any]:
    """API endpoint to run a stress test synchronously.

    Returns:
        Dictionary with test results
    """
    return run_test_sync()


if __name__ == "__main__":
    socketio.run(app, debug=True, host="0.0.0.0", port=53142)
