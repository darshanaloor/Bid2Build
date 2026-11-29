"""
tools/execution_controller.py

Sequential execution controller for Bid2Build AI.
Enforces one workload at a time (no concurrent AI + browser), configurable timeouts,
pre-stage resource checks, pause/resume, and graceful shutdown.
"""

from __future__ import annotations

import concurrent.futures
import gc
import logging
import threading
import time
from typing import Any, Callable

from tools.cleanup_manager import CleanupManager
from tools.resource_manager import ResourceManager

logger = logging.getLogger(__name__)


class ExecutionController:
    """Coordinates sequential, resource-safe stage execution."""

    def __init__(
        self,
        resource_manager: ResourceManager | None = None,
        cleanup_manager: CleanupManager | None = None,
        default_timeout_s: float = 300.0,
    ) -> None:
        self.resource_manager = resource_manager or ResourceManager()
        self.cleanup_manager = cleanup_manager or CleanupManager()
        self.default_timeout_s = default_timeout_s

        self._exec_lock = threading.Lock()
        self._pause_event = threading.Event()
        self._pause_event.set()  # set = running, clear = paused
        self._shutdown_requested = False

    @property
    def is_paused(self) -> bool:
        return not self._pause_event.is_set()

    @property
    def is_shutdown_requested(self) -> bool:
        return self._shutdown_requested

    def pause(self) -> None:
        """Pause before the next stage begins."""
        self._pause_event.clear()
        logger.info("ExecutionController paused.")

    def resume(self) -> None:
        """Resume stage execution."""
        self._pause_event.set()
        logger.info("ExecutionController resumed.")

    def request_shutdown(self) -> None:
        """Request graceful shutdown after the current stage finishes."""
        self._shutdown_requested = True
        self._pause_event.set()
        logger.info("Graceful shutdown requested.")

    def _wait_if_paused(self, max_wait_s: float = 30.0) -> bool:
        """Wait while paused; return True if resumed, False if still paused/shutdown."""
        if self._shutdown_requested:
            return False
        if self._pause_event.is_set():
            return True
        resumed = self._pause_event.wait(timeout=max_wait_s)
        return resumed and not self._shutdown_requested

    def run_stage(
        self,
        stage_name: str,
        fn: Callable[..., Any],
        *args: Any,
        timeout_s: float | None = None,
        heavy: bool = False,
        require_gpu: bool = False,
        resource_wait_s: float | None = None,
        propagate_exceptions: bool = False,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """
        Execute one stage sequentially with resource gating and timeout protection.
        """
        if self._shutdown_requested:
            return {
                "status": "paused",
                "stage": stage_name,
                "reason": "Graceful shutdown requested before stage started.",
            }

        if not self._wait_if_paused():
            return {
                "status": "paused",
                "stage": stage_name,
                "reason": "Execution paused.",
            }

        with self._exec_lock:
            if heavy:
                res_check = self.resource_manager.wait_for_resources(
                    require_gpu=require_gpu,
                    timeout_s=resource_wait_s,
                )
                if not res_check["ok"]:
                    return {
                        "status": "paused_resource_pressure",
                        "stage": stage_name,
                        "reason": "; ".join(res_check["pressure_reasons"]),
                        "metrics": res_check["metrics"],
                    }

            effective_timeout = self.default_timeout_s if timeout_s is None else timeout_s

            try:
                if effective_timeout and effective_timeout > 0:
                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                        future = pool.submit(fn, *args, **kwargs)
                        result = future.result(timeout=effective_timeout)
                else:
                    result = fn(*args, **kwargs)
            except concurrent.futures.TimeoutError:
                logger.error("Stage '%s' timed out after %.1fs.", stage_name, effective_timeout)
                return {
                    "status": "failed",
                    "stage": stage_name,
                    "error": f"Stage '{stage_name}' timed out after {effective_timeout}s.",
                }
            except Exception as exc:
                logger.error("Stage '%s' raised an error: %s", stage_name, exc)
                if propagate_exceptions:
                    raise
                return {
                    "status": "failed",
                    "stage": stage_name,
                    "error": str(exc),
                }
            finally:
                if heavy:
                    gc.collect()

            if isinstance(result, dict):
                return result
            return {"status": "success", "result": result}

    def shutdown(self) -> dict[str, Any]:
        """Request shutdown and release temporary resources."""
        self.request_shutdown()
        return self.cleanup_manager.release_all()
