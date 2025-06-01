"""
Statistics collector for stress tests.

This module provides a class for collecting, analyzing, and reporting
metrics from stress tests.
"""

import asyncio
import statistics
import time
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple


class StatsCollector:
    """
    Collects and analyzes metrics from stress tests.

    This class provides methods for recording events, calculating statistics,
    and generating reports on test performance.
    """

    def __init__(self) -> None:
        """Initialize the statistics collector."""
        self.lock = asyncio.Lock()
        # Store each event type's data: List[Tuple(start_time, end_time, success, client_id, error_details)]
        self.event_data: Dict[
            str, List[Tuple[float, float, bool, int, Optional[str]]]
        ] = defaultdict(list)
        # Store custom metrics like active users
        self.custom_metrics: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

        # Track pending events by (event_type, client_id) -> start_time
        self._pending_events: Dict[Tuple[str, int], float] = {}

    async def record_event_start(
        self, event_type: str, client_id: int, timestamp: Optional[float] = None
    ) -> None:
        """
        Record the start of an event.

        Args:
            event_type: Type of the event (e.g., "login", "connection", "message_send")
            client_id: ID of the client performing the event
            timestamp: Optional timestamp (uses current time if not provided)
        """
        async with self.lock:
            self._pending_events[(event_type, client_id)] = (
                timestamp or time.monotonic()
            )

    async def record_event_end(
        self,
        event_type: str,
        client_id: int,
        success: bool,
        error: Optional[str] = None,
        timestamp: Optional[float] = None,
    ) -> None:
        """
        Record the end of an event.

        Args:
            event_type: Type of the event (e.g., "login", "connection", "message_send")
            client_id: ID of the client performing the event
            success: Whether the event was successful
            error: Optional error message if the event failed
            timestamp: Optional timestamp (uses current time if not provided)
        """
        async with self.lock:
            start_time = self._pending_events.pop((event_type, client_id), None)
            end_time = timestamp or time.monotonic()
            if start_time is None:  # If no start event was recorded
                start_time = end_time  # Duration will be 0
                # logger.warning(f"Event '{event_type}' for client {client_id} ended without a start.")

            self.event_data[event_type].append(
                (start_time, end_time, success, client_id, error)
            )

    async def record_custom_metric(
        self, metric_name: str, value: Any, timestamp: Optional[float] = None
    ) -> None:
        """
        Record a custom metric.

        Args:
            metric_name: Name of the metric
            value: Value of the metric
            timestamp: Optional timestamp (uses current time if not provided)
        """
        async with self.lock:
            ts = timestamp or time.monotonic()
            self.custom_metrics[metric_name].append({"timestamp": ts, "value": value})

    def get_summary(self) -> Dict[str, Any]:
        """
        Generate a summary of all recorded metrics.

        Returns:
            Dictionary containing summary statistics for all events and custom metrics
        """
        summary: Dict[str, Any] = {}
        for event_type, data_points in self.event_data.items():
            if not data_points:
                continue

            durations = [
                (dp[1] - dp[0]) for dp in data_points if dp[2]
            ]  # Only successful events
            successful_count = sum(1 for dp in data_points if dp[2])
            failed_count = len(data_points) - successful_count

            type_summary: Dict[str, Any] = {
                "total_events": len(data_points),
                "successful": successful_count,
                "failed": failed_count,
                "success_rate": (successful_count / len(data_points) * 100)
                if data_points
                else 0,
            }

            # Add duration statistics if we have successful events
            if durations:
                type_summary["avg_duration_ms"] = statistics.mean(durations) * 1000
                type_summary["median_duration_ms"] = statistics.median(durations) * 1000
                type_summary["min_duration_ms"] = min(durations) * 1000
                type_summary["max_duration_ms"] = max(durations) * 1000
                p95 = self._percentile(durations, 0.95)
                if p95 is not None:
                    type_summary["p95_duration_ms"] = p95 * 1000

            # Collect error details
            errors: Dict[str, int] = defaultdict(int)
            for dp in data_points:
                if not dp[2] and dp[4]:  # If failed and has error info
                    errors[dp[4]] += 1
            if errors:
                type_summary["error_breakdown"] = dict(errors)

            summary[event_type] = type_summary

        summary["custom_metrics_summary"] = self._summarize_custom_metrics()
        return summary

    def _percentile(self, data: List[float], percent: float) -> Optional[float]:
        """
        Calculate the percentile value from a list of data.

        Args:
            data: List of values
            percent: Percentile to calculate (0.0 to 1.0)

        Returns:
            The calculated percentile value or None if data is empty
        """
        if not data:
            return None
        data_sorted = sorted(data)
        k = (len(data_sorted) - 1) * percent
        f = int(k)
        c = k - f
        if f + 1 < len(data_sorted):
            return data_sorted[f] + (data_sorted[f + 1] - data_sorted[f]) * c
        else:
            return data_sorted[f]

    def _summarize_custom_metrics(self) -> Dict[str, Any]:
        """
        Summarize custom metrics.

        Returns:
            Dictionary containing summary statistics for custom metrics
        """
        custom_summary: Dict[str, Any] = {}
        for name, values_with_ts in self.custom_metrics.items():
            if not values_with_ts:
                continue

            try:
                raw_values = [item["value"] for item in values_with_ts]
                custom_summary[name] = {
                    "count": len(raw_values),
                    "avg": statistics.mean(raw_values) if raw_values else None,
                    "min": min(raw_values) if raw_values else None,
                    "max": max(raw_values) if raw_values else None,
                }
            except (TypeError, ValueError):  # value is not a number
                custom_summary[name] = {
                    "count": len(values_with_ts),
                    "values_preview": values_with_ts[:5],
                }
        return custom_summary
