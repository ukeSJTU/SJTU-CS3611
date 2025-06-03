"""
Parameter sweep analyzer for stress testing.
Automatically varies input parameters and generates performance analysis.
"""

import asyncio
import argparse
import json
import numpy as np
import matplotlib.pyplot as plt
import subprocess
import socket
import time
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Union, Optional, Sequence
import sys

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from scripts.stress.scenarios.group_chat_scenario import GroupChatScenario
from scripts.stress.scenarios.private_chat_scenario import PrivateChatScenario
from src.common.config import load_client_config
from src.common.logger import setup_logging, logger


class ParameterSweepAnalyzer:
    """Automated parameter sweep with real-time visualization and server management."""

    def __init__(self, scenario_type: str):
        self.scenario_type = scenario_type
        self.results: List[Dict[str, Any]] = []
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.server_process = None  # 服务器进程

    async def _start_server(self, server_config: Dict[str, Any]) -> bool:
        """启动测试服务器"""
        try:
            # 检查服务器是否已在运行
            if self._is_server_running(
                server_config["server_host"], server_config["server_port"]
            ):
                logger.info(
                    f"🔄 Server already running on {server_config['server_host']}:{server_config['server_port']}"
                )
                return True

            logger.info(
                f"🚀 Starting server on {server_config['server_host']}:{server_config['server_port']}"
            )

            # 启动服务器进程
            server_script = Path(
                server_config.get("server_script", "src/server/main.py")
            )
            if not server_script.exists():
                logger.error(f"❌ Server script not found: {server_script}")
                return False

            # ✅ 关键修改：让服务端使用测试数据库
            cmd = [
                "python",
                str(server_script),
                "--host",
                server_config["server_host"],
                "--port",
                str(server_config["server_port"]),
                "--database",
                "stress_test.db",  # ✅ 指定测试数据库
                "--test_mode",  # ✅ 启用测试模式
            ]

            # 或者通过环境变量
            env = os.environ.copy()
            env["DB_PATH"] = "stress_test.db"  # ✅ 设置测试数据库路径
            env["TEST_MODE"] = "1"  # ✅ 启用测试模式

            self.server_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,  # ✅ 传递环境变量
            )

            # 等待服务器启动
            await self._wait_for_server_ready(
                server_config["server_host"], server_config["server_port"]
            )

            logger.info(
                f"✅ Server started successfully (PID: {self.server_process.pid})"
            )
            return True

        except Exception as e:
            logger.error(f"❌ Failed to start server: {e}")
            return False

    def _is_server_running(self, host: str, port: int) -> bool:
        """检查服务器是否在运行"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(2)
                result = sock.connect_ex((host, port))
                return result == 0
        except Exception:
            return False

    async def _wait_for_server_ready(
        self, host: str, port: int, timeout: int = 30
    ) -> None:
        """等待服务器就绪"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            if self._is_server_running(host, port):
                logger.info(f"✅ Server is ready on {host}:{port}")
                return
            await asyncio.sleep(1)

        raise TimeoutError(f"Server failed to start within {timeout} seconds")

    async def _stop_server(self) -> None:
        """停止测试服务器"""
        if self.server_process:
            try:
                logger.info(f"🛑 Stopping server (PID: {self.server_process.pid})")

                # 优雅关闭
                self.server_process.terminate()

                # 等待进程结束
                try:
                    self.server_process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    # 强制结束
                    logger.warning("Server didn't stop gracefully, forcing shutdown")
                    self.server_process.kill()
                    self.server_process.wait()

                logger.info("✅ Server stopped successfully")

            except Exception as e:
                logger.error(f"❌ Error stopping server: {e}")
            finally:
                self.server_process = None

    async def _restart_server(self, server_config: Dict[str, Any]) -> bool:
        """重启服务器"""
        logger.info("🔄 Restarting server for clean state...")
        await self._stop_server()
        await asyncio.sleep(2)  # 短暂等待
        return await self._start_server(server_config)

    async def sweep_parameter(
        self,
        param_name: str,
        param_values: Sequence[Union[int, float]],
        fixed_params: Dict[str, Any],
        base_config: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Sweep a single parameter across multiple values."""

        logger.info(f"🔄 Parameter sweep: {param_name}")
        logger.info(f"📊 Values: {param_values}")
        logger.info(f"🔧 Fixed params: {fixed_params}")

        # 启动服务器（如果启用了服务器管理）
        if base_config.get("manage_server", False):
            if not await self._start_server(base_config):
                raise RuntimeError("Failed to start server")

        sweep_results: List[Dict[str, Any]] = []

        try:
            for i, param_value in enumerate(param_values, 1):
                logger.info(f"\n{'=' * 50}")
                logger.info(
                    f"🧪 Test {i}/{len(param_values)}: {param_name}={param_value}"
                )
                logger.info(f"{'=' * 50}")

                # 重启服务器确保干净状态（除了第一次测试）
                if base_config.get("manage_server", False) and i > 1:
                    if not await self._restart_server(base_config):
                        logger.error(f"❌ Failed to restart server for test {i}")
                        continue

                # Combine parameters
                test_params = {**fixed_params, param_name: param_value}

                try:
                    result = await self._run_single_test(test_params, base_config)
                    result["sweep_param"] = param_name
                    result["sweep_value"] = param_value
                    result["sweep_index"] = i

                    sweep_results.append(result)

                    # Real-time plotting
                    if len(sweep_results) >= 2:
                        self._update_live_plot(param_name, sweep_results)

                    # Small delay between tests
                    await asyncio.sleep(3)

                except Exception as e:
                    logger.error(f"❌ Test failed: {e}")
                    continue

        finally:
            # 清理：停止服务器
            if base_config.get("manage_server", False):
                await self._stop_server()

        self.results.extend(sweep_results)
        return sweep_results

    async def _run_single_test(
        self, params: Dict[str, Any], base_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Run a single stress test."""

        # Create test configuration
        test_config = argparse.Namespace(**{**base_config, **params})

        # Load client configuration
        client_config = load_client_config()
        client_config.server_host = test_config.server_host
        client_config.server_port = test_config.server_port

        # Create appropriate scenario
        if self.scenario_type == "group_chat":
            scenario = GroupChatScenario(client_config, test_config)
        elif self.scenario_type == "private_chat":
            scenario = PrivateChatScenario(client_config, test_config)
        else:
            raise ValueError(f"Unknown scenario: {self.scenario_type}")

        try:
            # Run test
            await scenario.setup()
            await scenario.run_test_logic()
            report = scenario.generate_report()  # ✅ 移除了 await

            # 验证报告是否为字典
            if not isinstance(report, dict):
                logger.error(f"Expected dict report, got {type(report)}")
                raise ValueError(f"Invalid report type: {type(report)}")

            # Extract key metrics
            metrics = self._extract_metrics(report, params)

            result = {
                "parameters": params,
                "metrics": metrics,
                "raw_report": report,
                "timestamp": datetime.now().isoformat(),
            }

            logger.info(f"✅ Test completed: {self._format_metrics(metrics)}")
            return result

        except Exception as e:
            logger.error(f"Test execution failed: {e}")
            raise

        finally:
            try:
                await scenario.teardown()
                self._cleanup_files()
            except Exception as cleanup_error:
                logger.debug(f"Cleanup warning: {cleanup_error}")

    def _extract_metrics(
        self, report: Dict[str, Any], params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Extract key metrics from test report."""
        metrics = {
            # Input parameters
            "num_clients": params.get("num_clients", 0),
            "messages_per_client": params.get("messages_per_client", 0),
            "message_interval_sec": params.get("message_interval_sec", 1.0),
            "total_messages": params.get("num_clients", 0)
            * params.get("messages_per_client", 0),
            # Performance metrics
            "connection_avg_latency": report.get("connection", {}).get(
                "avg_duration_ms", 0.0
            ),
            "connection_p95_latency": report.get("connection", {}).get(
                "p95_duration_ms", 0.0
            ),
            "login_avg_latency": report.get("login", {}).get("avg_duration_ms", 0.0),
            "login_p95_latency": report.get("login", {}).get("p95_duration_ms", 0.0),
            # Success rates
            "connection_success_rate": report.get("connection", {}).get(
                "success_rate", 0.0
            ),
            "login_success_rate": report.get("login", {}).get("success_rate", 0.0),
            # Throughput
            "test_duration": report.get("total_scenario_duration_sec", 1.0),
            "messages_per_second": 0.0,
            "events_per_second": 0.0,
        }

        # Calculate message throughput
        if self.scenario_type == "group_chat":
            total_messages = (
                report.get("custom_metrics_summary", {})
                .get("group_messages_sent", {})
                .get("count", 0)
            )
            metrics["message_success_rate"] = report.get("group_message_send", {}).get(
                "success_rate", 0.0
            )
        else:
            total_messages = (
                report.get("custom_metrics_summary", {})
                .get("private_messages_sent", {})
                .get("count", 0)
            )
            metrics["message_success_rate"] = report.get(
                "private_message_send", {}
            ).get("success_rate", 0.0)

        metrics["messages_per_second"] = (
            total_messages / metrics["test_duration"]
            if metrics["test_duration"] > 0
            else 0.0
        )

        # Calculate events per second
        total_events = sum(
            metric.get("total_events", 0)
            for metric in report.values()
            if isinstance(metric, dict) and "total_events" in metric
        )
        metrics["events_per_second"] = (
            total_events / metrics["test_duration"]
            if metrics["test_duration"] > 0
            else 0.0
        )

        return metrics

    def _format_metrics(self, metrics: Dict[str, Any]) -> str:
        """Format metrics for logging display."""
        return (
            f"Login={metrics['login_avg_latency']:.1f}ms, "
            f"Success={metrics['login_success_rate']:.1f}%, "
            f"Throughput={metrics['messages_per_second']:.3f}msg/s"
        )

    def _cleanup_files(self) -> None:
        """Clean up test files."""
        try:
            patterns = [
                "stress_test_*.db",
                "*_metrics_*.json",
                "stress_test_report.json",
            ]
            for pattern in patterns:
                for file_path in Path(".").glob(pattern):
                    file_path.unlink()
        except Exception as e:
            logger.debug(f"Cleanup warning: {e}")

    def _update_live_plot(self, param_name: str, results: List[Dict[str, Any]]) -> None:
        """Update live plotting during sweep."""
        try:
            plt.ion()

            # Extract data
            x_values = [r["sweep_value"] for r in results]

            # Different Y metrics based on scenario
            if self.scenario_type == "group_chat":
                y_values = [r["metrics"]["login_avg_latency"] for r in results]
                y_label = "Login Avg Latency (ms)"
            else:
                y_values = [r["metrics"]["connection_avg_latency"] for r in results]
                y_label = "Connection Avg Latency (ms)"

            # Create live plot
            plt.figure(1)
            plt.clf()
            plt.plot(x_values, y_values, "o-", linewidth=2, markersize=8)
            plt.xlabel(param_name.replace("_", " ").title())
            plt.ylabel(y_label)
            plt.title(f"{self.scenario_type.title()} - Live Parameter Sweep")
            plt.grid(True, alpha=0.3)

            # Add trend line if enough points
            if len(results) >= 3:
                z = np.polyfit(x_values, y_values, 1)
                p = np.poly1d(z)
                plt.plot(
                    x_values,
                    p(x_values),
                    "--",
                    alpha=0.8,
                    label=f"Trend: {z[0]:.2f}x + {z[1]:.2f}",
                )
                plt.legend()

            plt.draw()
            plt.pause(0.1)

        except Exception as e:
            logger.debug(f"Live plot error: {e}")

    def generate_comprehensive_analysis(
        self, param_name: str, results: List[Dict[str, Any]]
    ) -> None:
        """Generate comprehensive parameter analysis."""

        if len(results) < 2:
            logger.warning("⚠️ Not enough data for analysis")
            return

        # Extract data
        x_values = [r["sweep_value"] for r in results]

        # Create comprehensive dashboard
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))
        fig.suptitle(
            f"{self.scenario_type.title()} Parameter Sweep: {param_name.title()}",
            fontsize=16,
            fontweight="bold",
        )

        # 1. Primary metric vs parameter
        if self.scenario_type == "group_chat":
            y1_values = [r["metrics"]["login_avg_latency"] for r in results]
            y1_label = "Login Latency (ms)"
            color1 = "red"
        else:
            y1_values = [r["metrics"]["connection_avg_latency"] for r in results]
            y1_label = "Connection Latency (ms)"
            color1 = "blue"

        axes[0, 0].plot(
            x_values, y1_values, "o-", color=color1, linewidth=3, markersize=8
        )
        axes[0, 0].set_xlabel(param_name.replace("_", " ").title())
        axes[0, 0].set_ylabel(y1_label)
        axes[0, 0].set_title(f"{y1_label} vs {param_name.title()}")
        axes[0, 0].grid(True, alpha=0.3)

        # Add trend line
        if len(results) >= 3:
            z = np.polyfit(x_values, y1_values, 1)
            p = np.poly1d(z)
            axes[0, 0].plot(
                x_values,
                p(x_values),
                "--",
                alpha=0.8,
                color=color1,
                label=f"Trend: {z[0]:.2f}x + {z[1]:.2f}",
            )
            axes[0, 0].legend()

        # 2. Success rate analysis
        success_rates = [r["metrics"]["login_success_rate"] for r in results]
        axes[0, 1].plot(
            x_values, success_rates, "o-", color="green", linewidth=3, markersize=8
        )
        axes[0, 1].set_xlabel(param_name.replace("_", " ").title())
        axes[0, 1].set_ylabel("Success Rate (%)")
        axes[0, 1].set_title(f"Success Rate vs {param_name.title()}")
        axes[0, 1].set_ylim(0, 105)
        axes[0, 1].grid(True, alpha=0.3)

        # Highlight problem areas
        for i, (x, y) in enumerate(zip(x_values, success_rates)):
            if y < 90:
                axes[0, 1].scatter(
                    x, y, s=200, facecolors="none", edgecolors="red", linewidth=3
                )
                axes[0, 1].annotate(
                    "问题!",
                    (x, y),
                    xytext=(5, 10),
                    textcoords="offset points",
                    color="red",
                    fontweight="bold",
                )

        # 3. Throughput analysis
        throughput = [r["metrics"]["messages_per_second"] for r in results]
        axes[1, 0].plot(
            x_values, throughput, "o-", color="purple", linewidth=3, markersize=8
        )
        axes[1, 0].set_xlabel(param_name.replace("_", " ").title())
        axes[1, 0].set_ylabel("Throughput (msg/s)")
        axes[1, 0].set_title(f"Throughput vs {param_name.title()}")
        axes[1, 0].grid(True, alpha=0.3)

        # 4. Multi-metric correlation
        test_durations = [r["metrics"]["test_duration"] for r in results]
        events_per_sec = [r["metrics"]["events_per_second"] for r in results]

        # Scatter plot with multiple dimensions
        scatter = axes[1, 1].scatter(
            test_durations,
            events_per_sec,
            s=[r["metrics"]["total_messages"] * 10 for r in results],
            c=success_rates,
            cmap="RdYlGn",
            alpha=0.7,
            vmin=0,
            vmax=100,
        )

        axes[1, 1].set_xlabel("Test Duration (s)")
        axes[1, 1].set_ylabel("Events per Second")
        axes[1, 1].set_title(
            "Performance Correlation\n(Size=Messages, Color=Success Rate)"
        )
        axes[1, 1].grid(True, alpha=0.3)

        # Add colorbar
        cbar = plt.colorbar(scatter, ax=axes[1, 1])
        cbar.set_label("Success Rate (%)")

        plt.tight_layout()

        # Save analysis
        output_file = f"{self.scenario_type}_sweep_{param_name}_{self.timestamp}.png"
        plt.savefig(output_file, dpi=300, bbox_inches="tight")
        plt.show()

        logger.info(f"📊 Analysis saved: {output_file}")

        # Generate additional detailed plots
        self._generate_detailed_plots(param_name, results)

        # Save data
        data_file = f"{self.scenario_type}_sweep_{param_name}_{self.timestamp}.json"
        with open(data_file, "w") as f:
            json.dump(
                {
                    "sweep_parameter": param_name,
                    "scenario_type": self.scenario_type,
                    "results": results,
                    "summary": self._generate_summary(param_name, results),
                },
                f,
                indent=2,
                default=str,
            )

        logger.info(f"💾 Data saved: {data_file}")

    def _generate_detailed_plots(
        self, param_name: str, results: List[Dict[str, Any]]
    ) -> None:
        """Generate additional detailed analysis plots."""

        x_values = [r["sweep_value"] for r in results]

        # Create detailed latency analysis
        fig, axes = plt.subplots(2, 2, figsize=(16, 10))
        fig.suptitle(
            f"{self.scenario_type.title()} - Detailed Latency Analysis: {param_name.title()}",
            fontsize=16,
            fontweight="bold",
        )

        # 1. Connection vs Login Latency
        conn_latencies = [r["metrics"]["connection_avg_latency"] for r in results]
        login_latencies = [r["metrics"]["login_avg_latency"] for r in results]

        axes[0, 0].plot(
            x_values,
            conn_latencies,
            "o-",
            label="Connection",
            linewidth=2,
            markersize=6,
        )
        axes[0, 0].plot(
            x_values, login_latencies, "s-", label="Login", linewidth=2, markersize=6
        )
        axes[0, 0].set_xlabel(param_name.replace("_", " ").title())
        axes[0, 0].set_ylabel("Latency (ms)")
        axes[0, 0].set_title("Connection vs Login Latency")
        axes[0, 0].legend()
        axes[0, 0].grid(True, alpha=0.3)

        # 2. P95 Latency Analysis
        conn_p95 = [r["metrics"]["connection_p95_latency"] for r in results]
        login_p95 = [r["metrics"]["login_p95_latency"] for r in results]

        axes[0, 1].plot(
            x_values, conn_p95, "o-", label="Connection P95", linewidth=2, markersize=6
        )
        axes[0, 1].plot(
            x_values, login_p95, "s-", label="Login P95", linewidth=2, markersize=6
        )
        axes[0, 1].set_xlabel(param_name.replace("_", " ").title())
        axes[0, 1].set_ylabel("P95 Latency (ms)")
        axes[0, 1].set_title("P95 Latency Trends")
        axes[0, 1].legend()
        axes[0, 1].grid(True, alpha=0.3)

        # 3. Success Rate Breakdown
        conn_success = [r["metrics"]["connection_success_rate"] for r in results]
        login_success = [r["metrics"]["login_success_rate"] for r in results]
        msg_success = [r["metrics"]["message_success_rate"] for r in results]

        axes[1, 0].plot(
            x_values, conn_success, "o-", label="Connection", linewidth=2, markersize=6
        )
        axes[1, 0].plot(
            x_values, login_success, "s-", label="Login", linewidth=2, markersize=6
        )
        axes[1, 0].plot(
            x_values, msg_success, "^-", label="Messages", linewidth=2, markersize=6
        )
        axes[1, 0].set_xlabel(param_name.replace("_", " ").title())
        axes[1, 0].set_ylabel("Success Rate (%)")
        axes[1, 0].set_title("Success Rate Breakdown")
        axes[1, 0].set_ylim(0, 105)
        axes[1, 0].legend()
        axes[1, 0].grid(True, alpha=0.3)

        # 4. Performance Efficiency (Throughput per Client)
        throughput_per_client = [
            r["metrics"]["messages_per_second"] / r["metrics"]["num_clients"]
            if r["metrics"]["num_clients"] > 0
            else 0
            for r in results
        ]

        axes[1, 1].bar(
            range(len(x_values)),
            throughput_per_client,
            alpha=0.7,
            color=[
                "green" if tpc > 0.05 else "orange" if tpc > 0.01 else "red"
                for tpc in throughput_per_client
            ],
        )
        axes[1, 1].set_xlabel("Test Index")
        axes[1, 1].set_ylabel("Throughput per Client (msg/s)")
        axes[1, 1].set_title("Per-Client Efficiency")
        axes[1, 1].set_xticks(range(len(x_values)))
        axes[1, 1].set_xticklabels([f"{param_name}={v}" for v in x_values], rotation=45)
        axes[1, 1].grid(True, alpha=0.3, axis="y")

        plt.tight_layout()

        # Save detailed analysis
        detailed_file = (
            f"{self.scenario_type}_sweep_{param_name}_{self.timestamp}_detailed.png"
        )
        plt.savefig(detailed_file, dpi=300, bbox_inches="tight")
        plt.show()

        logger.info(f"📈 Detailed analysis saved: {detailed_file}")

    def _generate_summary(
        self, param_name: str, results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate summary statistics."""
        if not results:
            return {}

        # Extract key metrics
        latencies = [r["metrics"]["login_avg_latency"] for r in results]
        success_rates = [r["metrics"]["login_success_rate"] for r in results]
        throughputs = [r["metrics"]["messages_per_second"] for r in results]

        return {
            "parameter_range": {
                "min": min(r["sweep_value"] for r in results),
                "max": max(r["sweep_value"] for r in results),
                "count": len(results),
            },
            "latency_analysis": {
                "min": min(latencies),
                "max": max(latencies),
                "avg": float(np.mean(latencies)),
                "std": float(np.std(latencies)),
                "trend": "increasing" if latencies[-1] > latencies[0] else "decreasing",
            },
            "success_rate_analysis": {
                "min": min(success_rates),
                "max": max(success_rates),
                "avg": float(np.mean(success_rates)),
                "stable": all(sr >= 95 for sr in success_rates),
            },
            "throughput_analysis": {
                "min": min(throughputs),
                "max": max(throughputs),
                "avg": float(np.mean(throughputs)),
                "peak_param_value": results[throughputs.index(max(throughputs))][
                    "sweep_value"
                ],
            },
            "performance_recommendations": self._generate_recommendations(results),
        }

    def _generate_recommendations(self, results: List[Dict[str, Any]]) -> List[str]:
        """Generate performance recommendations based on results."""
        if not results:
            return ["⚠️ No test results available for analysis"]

        recommendations = []

        try:
            latencies = [
                float(r["metrics"].get("login_avg_latency", 0)) for r in results
            ]
            success_rates = [
                float(r["metrics"].get("login_success_rate", 0)) for r in results
            ]
            throughputs = [
                float(r["metrics"].get("messages_per_second", 0)) for r in results
            ]

            # Filter out invalid values
            latencies = [latency for latency in latencies if latency > 0]
            success_rates = [rate for rate in success_rates if rate >= 0]
            throughputs = [throughput for throughput in throughputs if throughput >= 0]

            # Latency recommendations
            if latencies and max(latencies) > 1000:
                recommendations.append(
                    "⚠️ High latency detected (>1000ms) - consider reducing concurrent load"
                )
            if latencies and len(latencies) > 1 and np.std(latencies) > 200:
                recommendations.append(
                    "📊 High latency variance - investigate system stability"
                )

            # Success rate recommendations
            if success_rates and min(success_rates) < 95:
                recommendations.append(
                    "🚨 Low success rate detected (<95%) - check system reliability"
                )
            if success_rates and any(sr < 100 for sr in success_rates):
                recommendations.append("⚠️ Some failures detected - monitor error logs")

            # Throughput recommendations
            if throughputs and max(throughputs) < 1.0:
                recommendations.append(
                    "🐌 Low throughput (<1 msg/s) - optimize message processing"
                )

            # Find optimal parameter value
            best_balance_idx = self._find_optimal_parameter(results)
            if best_balance_idx is not None and best_balance_idx < len(results):
                best_value = results[best_balance_idx]["sweep_value"]
                recommendations.append(
                    f"🎯 Optimal parameter value appears to be around {best_value}"
                )

        except Exception as e:
            logger.debug(f"Error generating recommendations: {e}")
            recommendations.append(
                "⚠️ Unable to generate recommendations due to data issues"
            )

        return (
            recommendations
            if recommendations
            else ["✅ All metrics within acceptable ranges"]
        )

    def _find_optimal_parameter(self, results: List[Dict[str, Any]]) -> Optional[int]:
        """Find the optimal parameter value based on balanced performance."""
        if not results:
            return None

        scores = []

        for result in results:
            metrics = result["metrics"]

            # Ensure all values are valid numbers
            latency_value = max(float(metrics.get("login_avg_latency", 1000)), 1.0)
            success_value = float(metrics.get("login_success_rate", 0))
            throughput_value = float(metrics.get("messages_per_second", 0))

            # Scoring: lower latency is better, higher success rate is better, higher throughput is better
            latency_score = 1000.0 / latency_value  # Inverse of latency
            success_score = success_value  # Direct success rate
            throughput_score = throughput_value * 100.0  # Scaled throughput

            # Weighted combined score
            combined_score = (
                latency_score * 0.4 + success_score * 0.4 + throughput_score * 0.2
            )
            scores.append(combined_score)

        if not scores:
            return None

        # Find index of maximum score
        try:
            max_score = max(scores)
            return scores.index(max_score)
        except ValueError:
            return None


async def main():
    parser = argparse.ArgumentParser(description="Parameter Sweep Stress Test Analyzer")

    # Scenario selection
    parser.add_argument(
        "scenario", choices=["group_chat", "private_chat"], help="Scenario to test"
    )

    # Parameter sweep configuration
    parser.add_argument(
        "--sweep_param",
        required=True,
        choices=["num_clients", "messages_per_client", "message_interval_sec"],
        help="Parameter to sweep",
    )

    # Parameter values (will be parsed based on type)
    parser.add_argument(
        "--values", required=True, nargs="+", help="Values to test (space-separated)"
    )

    # Fixed parameters
    parser.add_argument(
        "--fixed_clients",
        type=int,
        default=5,
        help="Fixed number of clients (when not sweeping)",
    )
    parser.add_argument(
        "--fixed_messages",
        type=int,
        default=3,
        help="Fixed messages per client (when not sweeping)",
    )
    parser.add_argument(
        "--fixed_interval",
        type=float,
        default=1.0,
        help="Fixed message interval (when not sweeping)",
    )
    parser.add_argument(
        "--fixed_groups",
        type=int,
        default=2,
        help="Fixed groups per test (group chat only)",
    )

    # Test configuration
    parser.add_argument("--duration_sec", type=int, default=30, help="Test duration")
    parser.add_argument("--server_host", default="127.0.0.1", help="Server host")
    parser.add_argument("--server_port", type=int, default=12345, help="Server port")
    parser.add_argument(
        "--log_level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Log level",
    )

    # 服务器管理选项
    parser.add_argument(
        "--manage_server",
        action="store_true",
        help="Automatically start/stop server for each test",
    )
    parser.add_argument(
        "--server_script", default="src/server/main.py", help="Path to server script"
    )

    args = parser.parse_args()

    # Setup logging
    setup_logging(console_level=args.log_level, enable_console=True, enable_file=True)

    # Parse parameter values based on type
    try:
        if args.sweep_param in ["num_clients", "messages_per_client"]:
            param_values = [int(v) for v in args.values]
        else:  # message_interval_sec
            param_values = [float(v) for v in args.values]
    except ValueError as e:
        logger.error(f"❌ Invalid parameter values: {e}")
        return

    # Setup fixed parameters
    fixed_params = {"duration_sec": args.duration_sec, "login_timeout_sec": 15}

    # Add fixed parameters based on what we're NOT sweeping
    if args.sweep_param != "num_clients":
        fixed_params["num_clients"] = args.fixed_clients
    if args.sweep_param != "messages_per_client":
        fixed_params["messages_per_client"] = args.fixed_messages
    if args.sweep_param != "message_interval_sec":
        fixed_params["message_interval_sec"] = args.fixed_interval

    # Add scenario-specific parameters
    if args.scenario == "group_chat":
        fixed_params["groups_per_test"] = args.fixed_groups

    # Base configuration (包含服务器信息)
    base_config = {
        "server_host": args.server_host,
        "server_port": args.server_port,
        "manage_server": args.manage_server,
        "server_script": args.server_script,
    }

    # Create analyzer and run sweep
    analyzer = ParameterSweepAnalyzer(args.scenario)

    try:
        logger.info(f"🚀 Starting parameter sweep for {args.scenario}")
        logger.info(f"📊 Sweeping {args.sweep_param}: {param_values}")
        logger.info(f"🔧 Fixed parameters: {fixed_params}")

        if args.manage_server:
            logger.info(
                "🛠️ Server management enabled - will restart server between tests"
            )

        results = await analyzer.sweep_parameter(
            param_name=args.sweep_param,
            param_values=param_values,
            fixed_params=fixed_params,
            base_config=base_config,
        )

        if results:
            analyzer.generate_comprehensive_analysis(args.sweep_param, results)
            logger.info(
                f"🎉 Parameter sweep completed! Generated {len(results)} data points."
            )
        else:
            logger.error("❌ No successful tests completed")

    except KeyboardInterrupt:
        logger.info("\n⏹️ Parameter sweep interrupted by user")
        await analyzer._stop_server()  # 确保服务器被停止
    except Exception as e:
        logger.error(f"❌ Parameter sweep failed: {e}")
        await analyzer._stop_server()  # 确保服务器被停止
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
