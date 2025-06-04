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
        Path("scripts/stress/output").mkdir(parents=True, exist_ok=True)

        # Build command with proper parameters
        cmd: List[str] = [
            "python",
            "scripts/stress/start.py",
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

            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True,
            )

            # Read output in real-time
            while self.is_running and self.process.poll() is None:
                if self.process.stdout:
                    output = self.process.stdout.readline()
                    if output:
                        self.parse_and_emit_data(output.strip())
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
                # Filter out noise and send important logs
                if (
                    output_line.strip()
                    and not output_line.startswith("DEBUG")
                    and (
                        "INFO" in output_line
                        or "WARNING" in output_line
                        or "ERROR" in output_line
                    )
                ):
                    socketio.emit("test_log", {"message": output_line})

        except Exception as e:
            print(f"解析输出失败: {e}, 原始输出: {output_line}")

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

        # Estimate connections from context
        if "Login" in line or "Connection" in line:
            metrics["connections"] = 1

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


if __name__ == "__main__":
    socketio.run(app, debug=True, host="0.0.0.0", port=5000)
