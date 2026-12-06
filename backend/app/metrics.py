"""Tiny in-memory HTTP telemetry and optional Prometheus /metrics exposition.

Designed for 1 GB RAM deployments: zero external dependencies, fixed histogram buckets, and
bounded route cardinality (paths are aggregated by FastAPI route template, never raw URLs).
"""

import os
import resource
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

BUCKETS_S: tuple[float, ...] = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
MAX_ROUTES = 300


@dataclass
class _RouteStat:
    requests: int = 0
    errors_5xx: int = 0
    rate_limited_429: int = 0
    duration_ms: float = 0.0


def _process_memory_mb() -> tuple[float, float]:
    """Return (current_rss_mb, peak_rss_mb) using Linux /proc and stdlib resource."""
    peak_mb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    current_mb = peak_mb
    try:
        with open("/proc/self/statm", encoding="utf-8") as fh:
            parts = fh.read().split()
        if len(parts) >= 2:
            rss_pages = int(parts[1])
            page_bytes = os.sysconf("SC_PAGE_SIZE")
            current_mb = round((rss_pages * page_bytes) / (1024 * 1024), 1)
    except (OSError, ValueError):
        pass
    return current_mb, peak_mb


class Collector:
    """Thread-safe, O(1)-memory HTTP request & latency tracker."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._boot = time.monotonic()
            self._in_flight = 0
            self._requests_total = 0
            self._status_classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
            self._rate_limited_429 = 0
            self._duration_sum_s = 0.0
            self._buckets = [0] * (len(BUCKETS_S) + 1)
            self._recent_ms: deque[float] = deque(maxlen=256)
            self._routes: dict[tuple[str, str], _RouteStat] = {}

    def enter(self) -> None:
        with self._lock:
            self._in_flight += 1

    def leave(self, method: str, route_path: str, status_code: int, duration_ms: float) -> None:
        duration_s = max(0.0, duration_ms / 1000.0)
        cls_key = f"{max(1, min(5, status_code // 100))}xx"
        bucket_idx = len(BUCKETS_S)
        for i, upper in enumerate(BUCKETS_S):
            if duration_s <= upper:
                bucket_idx = i
                break

        with self._lock:
            self._in_flight = max(0, self._in_flight - 1)
            self._requests_total += 1
            if cls_key in self._status_classes:
                self._status_classes[cls_key] += 1
            if status_code == 429:
                self._rate_limited_429 += 1
            self._duration_sum_s += duration_s
            self._buckets[bucket_idx] += 1
            self._recent_ms.append(max(0.0, duration_ms))

            key = (method.upper(), route_path or "unmatched")
            if key not in self._routes and len(self._routes) >= MAX_ROUTES:
                key = ("*", "other")
            stat = self._routes.get(key)
            if stat is None:
                stat = _RouteStat()
                self._routes[key] = stat
            stat.requests += 1
            if status_code >= 500:
                stat.errors_5xx += 1
            if status_code == 429:
                stat.rate_limited_429 += 1
            stat.duration_ms += max(0.0, duration_ms)

    def _p95_ms(self) -> float | None:
        if not self._recent_ms:
            return None
        ordered = sorted(self._recent_ms)
        idx = min(len(ordered) - 1, max(0, int(0.95 * (len(ordered) - 1))))
        return round(ordered[idx], 1)

    def snapshot(self) -> dict[str, Any]:
        rss_mb, peak_rss_mb = _process_memory_mb()
        with self._lock:
            routes_sorted = sorted(
                self._routes.items(), key=lambda item: item[1].requests, reverse=True
            )[:8]
            return {
                "uptime_seconds": int(time.monotonic() - self._boot),
                "in_flight": self._in_flight,
                "requests_total": self._requests_total,
                "errors_4xx": self._status_classes["4xx"],
                "errors_5xx": self._status_classes["5xx"],
                "rate_limited_429": self._rate_limited_429,
                "p95_ms": self._p95_ms(),
                "rss_mb": rss_mb,
                "peak_rss_mb": peak_rss_mb,
                "top_routes": [
                    {
                        "method": method,
                        "path": path,
                        "requests": stat.requests,
                        "avg_ms": round(stat.duration_ms / stat.requests, 1),
                        "errors_5xx": stat.errors_5xx,
                        "rate_limited_429": stat.rate_limited_429,
                    }
                    for (method, path), stat in routes_sorted
                ],
            }

    def render_prometheus(
        self,
        *,
        services: dict[str, str],
        worker: dict[str, Any],
        users: int,
        open_jobs: int,
        submitted: int,
    ) -> str:
        rss_mb, _ = _process_memory_mb()
        rss_bytes = int(rss_mb * 1024 * 1024)
        with self._lock:
            uptime = round(time.monotonic() - self._boot, 1)
            in_flight = self._in_flight
            total = self._requests_total
            classes = dict(self._status_classes)
            rate_limited = self._rate_limited_429
            duration_sum = self._duration_sum_s
            buckets = list(self._buckets)

        lines = [
            "# HELP findintern_up Whether the FastAPI process is responding.",
            "# TYPE findintern_up gauge",
            "findintern_up 1",
            "# HELP findintern_uptime_seconds Process uptime in seconds.",
            "# TYPE findintern_uptime_seconds gauge",
            f"findintern_uptime_seconds {uptime}",
            "# HELP findintern_process_resident_memory_bytes Current process RSS in bytes.",
            "# TYPE findintern_process_resident_memory_bytes gauge",
            f"findintern_process_resident_memory_bytes {rss_bytes}",
            "# HELP findintern_http_in_flight_requests HTTP requests currently being served.",
            "# TYPE findintern_http_in_flight_requests gauge",
            f"findintern_http_in_flight_requests {in_flight}",
            "# HELP findintern_http_requests_total Total HTTP requests handled.",
            "# TYPE findintern_http_requests_total counter",
        ]
        for cls_key, count in classes.items():
            lines.append(f'findintern_http_requests_total{{status_class="{cls_key}"}} {count}')
        lines.extend(
            [
                "# HELP findintern_http_rate_limited_total Total HTTP 429 responses returned.",
                "# TYPE findintern_http_rate_limited_total counter",
                f"findintern_http_rate_limited_total {rate_limited}",
                "# HELP findintern_http_request_duration_seconds HTTP latency histogram.",
                "# TYPE findintern_http_request_duration_seconds histogram",
            ]
        )
        cumulative = 0
        for i, upper in enumerate(BUCKETS_S):
            cumulative += buckets[i]
            lines.append(
                f'findintern_http_request_duration_seconds_bucket{{le="{upper}"}} {cumulative}'
            )
        cumulative += buckets[-1]
        lines.extend(
            [
                f'findintern_http_request_duration_seconds_bucket{{le="+Inf"}} {cumulative}',
                f"findintern_http_request_duration_seconds_sum {round(duration_sum, 6)}",
                f"findintern_http_request_duration_seconds_count {total}",
                "# HELP findintern_dependency_up Dependency readiness (1 = ok, 0 = degraded).",
                "# TYPE findintern_dependency_up gauge",
            ]
        )
        for name, state in sorted(services.items()):
            lines.append(
                f'findintern_dependency_up{{service="{name}"}} {1 if state == "ok" else 0}'
            )

        queued = worker.get("queued")
        if isinstance(queued, int):
            lines.extend(
                [
                    "# HELP findintern_worker_queued_jobs Jobs currently queued in Redis.",
                    "# TYPE findintern_worker_queued_jobs gauge",
                    f"findintern_worker_queued_jobs {queued}",
                ]
            )
        hb = worker.get("heartbeat")
        if isinstance(hb, str):
            try:
                age = max(0.0, (datetime.now(UTC) - datetime.fromisoformat(hb)).total_seconds())
                lines.extend(
                    [
                        "# HELP findintern_worker_heartbeat_age_seconds Worker heartbeat age (s).",
                        "# TYPE findintern_worker_heartbeat_age_seconds gauge",
                        f"findintern_worker_heartbeat_age_seconds {round(age, 1)}",
                    ]
                )
            except ValueError:
                pass

        lines.extend(
            [
                "# HELP findintern_users_total Total user accounts.",
                "# TYPE findintern_users_total gauge",
                f"findintern_users_total {users}",
                "# HELP findintern_open_jobs_total Currently open internship/job listings.",
                "# TYPE findintern_open_jobs_total gauge",
                f"findintern_open_jobs_total {open_jobs}",
                "# HELP findintern_applications_submitted_total Submitted applications recorded.",
                "# TYPE findintern_applications_submitted_total gauge",
                f"findintern_applications_submitted_total {submitted}",
                "",
            ]
        )
        return "\n".join(lines)


metrics = Collector()
