"""Run an evaluator in an isolated, resource-bounded, no-network subprocess."""

from __future__ import annotations

import json
import resource
import subprocess
import sys
from typing import Any

DEFAULT_TIMEOUT_SECONDS = 5
MAX_TIMEOUT_SECONDS = 30
DEFAULT_MAX_MEMORY_MB = 512


def _preexec_limits(max_memory_mb: int, cpu_seconds: int) -> Any:
    def _apply() -> None:
        mem_bytes = max_memory_mb * 1024 * 1024
        for limit in (resource.RLIMIT_AS, resource.RLIMIT_DATA):
            try:
                resource.setrlimit(limit, (mem_bytes, mem_bytes))
            except (ValueError, OSError):
                pass
        try:
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        except (ValueError, OSError):
            pass
        try:
            resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))  # no filesystem writes
        except (ValueError, OSError):
            pass

    return _apply


def run_evaluator(
    source: str,
    sample_points: list[dict[str, Any]],
    precision_digits: int,
    *,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    max_memory_mb: int = DEFAULT_MAX_MEMORY_MB,
) -> dict[str, Any]:
    """Execute ``source`` against ``sample_points`` in a sandboxed child process."""
    timeout_seconds = max(1, min(int(timeout_seconds), MAX_TIMEOUT_SECONDS))
    payload = json.dumps(
        {"source": source, "sample_points": sample_points, "precision_digits": precision_digits}
    )
    preexec = _preexec_limits(max_memory_mb, timeout_seconds + 1) if sys.platform != "win32" else None
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "gpd_compute._restricted_runtime"],
            input=payload,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
            preexec_fn=preexec,
        )
    except subprocess.TimeoutExpired:
        return {"status": "rejected", "diagnostics": [f"evaluation exceeded {timeout_seconds}s wall-clock limit"]}

    if completed.returncode != 0 or not completed.stdout.strip():
        detail = (completed.stderr or "").strip()[-300:] or f"exit code {completed.returncode}"
        return {"status": "rejected", "diagnostics": [f"sandbox child failed: {detail}"]}

    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        return {"status": "rejected", "diagnostics": [f"could not parse sandbox output: {exc}"]}
