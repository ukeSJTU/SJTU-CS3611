import json
import re
import subprocess
import threading
import time
from datetime import datetime

from flask import Flask, render_template
from flask_socketio import SocketIO, emit

app = Flask(__name__)
app.config["SECRET_KEY"] = "test-key"
socketio = SocketIO(app, cors_allowed_origins="*")


class StressTestRunner:
    def __init__(self):
        self.is_running = False
        self.process = None
        self.current_progress = 0
        self.accumulated_data = {
            "connections": 0,
            "success": 0,
            "failed": 0,
            "avg_time": 0,
            "total_ops": 0,
        }

    def run_test(self, params):
        """运行实际的测试脚本"""
        self.is_running = True
        self.current_progress = 0
        self.accumulated_data = {
            "connections": 0,
            "success": 0,
            "failed": 0,
            "avg_time": 0,
            "total_ops": 0,
        }

        cmd = [
            "python",
            "test.py",
            "--scenario",
            params.get("scenario", "login"),
            "--num_clients",
            str(params.get("num_clients", 20)),
            "--duration",
            str(params.get("duration", 60)),
        ]

        try:
            print(cmd)
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True,
            )

            socketio.emit(
                "test_started",
                {"message": f"开始测试: {params.get('scenario', 'login')}"},
            )

            # 实时读取输出
            while self.is_running and self.process.poll() is None:
                output = self.process.stdout.readline()  # type: ignore
                if output:
                    self.parse_and_emit_data(output.strip())
                time.sleep(0.1)

            # 处理测试完成
            if self.process and self.process.poll() == 0:
                try:
                    with open("results.json", "r") as f:
                        final_results = json.load(f)
                    socketio.emit("test_completed", final_results)
                except FileNotFoundError:
                    socketio.emit(
                        "test_completed", {"message": "测试完成，但未找到结果文件"}
                    )
            elif self.process:
                error_output = self.process.stderr.read()  # type: ignore
                socketio.emit("test_error", {"error": error_output})

        except Exception as e:
            socketio.emit("test_error", {"error": str(e)})
        finally:
            self.is_running = False
            self.process = None

    def parse_and_emit_data(self, output_line):
        """解析测试脚本的输出并发送数据"""
        try:
            if output_line.startswith("PROGRESS:"):
                # 只更新进度，确保单调递增
                match = re.search(r"(\d+(?:\.\d+)?)%", output_line)
                if match:
                    new_progress = float(match.group(1))
                    if new_progress >= self.current_progress:  # 确保进度不倒退
                        self.current_progress = new_progress
                        socketio.emit(
                            "progress_update", {"progress": self.current_progress}
                        )

            elif output_line.startswith("STATS:"):
                # 解析统计数据并累积
                stats = self.parse_stats_line(output_line)
                if stats:  # 确保解析成功
                    # 累积数据而不是替换
                    self.accumulated_data["total_ops"] += stats.get(
                        "success", 0
                    ) + stats.get("failed", 0)

                    # 发送当前时刻的数据
                    current_data = {
                        "timestamp": datetime.now().isoformat(),
                        "active_connections": stats.get("connections", 0),
                        "successful_operations": stats.get("success", 0),
                        "failed_operations": stats.get("failed", 0),
                        "avg_response_time": stats.get("avg_time", 0),
                        "operations_per_second": stats.get("success", 0)
                        + stats.get("failed", 0),
                        "total_success": self.accumulated_data["total_ops"],
                        "progress": self.current_progress,
                    }

                    socketio.emit("realtime_data", current_data)

            elif output_line.startswith("DATA:"):
                try:
                    json_data = json.loads(output_line[5:])
                    # 确保数据完整性
                    if all(
                        key in json_data
                        for key in [
                            "active_connections",
                            "successful_operations",
                            "failed_operations",
                        ]
                    ):
                        enhanced_data = {
                            "timestamp": datetime.now().isoformat(),
                            "progress": self.current_progress,
                            **json_data,
                        }
                        socketio.emit("realtime_data", enhanced_data)
                except json.JSONDecodeError:
                    pass  # 忽略无效的JSON数据

            else:
                # 普通日志，不频繁发送
                if not output_line.strip():
                    return
                socketio.emit("test_log", {"message": output_line})

        except Exception as e:
            print(f"解析输出失败: {e}, 原始输出: {output_line}")

    def parse_stats_line(self, line):
        """更robust的统计信息解析"""
        stats = {}
        try:
            # 解析 "STATS: connections=20, success=18, failed=2, avg_time=150ms"
            pattern = r"(\w+)=([^,\s]+)"
            matches = re.findall(pattern, line)

            for key, value in matches:
                try:
                    if value.endswith("ms"):
                        stats[key] = float(value[:-2])
                    elif "." in value:
                        stats[key] = float(value)
                    elif value.isdigit():
                        stats[key] = int(value)
                    else:
                        stats[key] = value
                except ValueError:
                    continue  # 跳过无法解析的值

            return stats
        except Exception:
            return {}

    def stop_test(self):
        """停止测试"""
        self.is_running = False
        if self.process:
            self.process.terminate()
            self.process = None


test_runner = StressTestRunner()


@app.route("/")
def index():
    return render_template("index.html")


@socketio.on("start_test")
def handle_start_test(data):
    if test_runner.is_running:
        emit("error", {"message": "测试正在运行中"})
        return

    thread = threading.Thread(target=test_runner.run_test, args=(data,))
    thread.start()


@socketio.on("stop_test")
def handle_stop_test():
    test_runner.stop_test()
    emit("test_stopped", {"message": "测试已停止"})


if __name__ == "__main__":
    socketio.run(app, debug=True, port=5000)
