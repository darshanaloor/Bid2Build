"""
tools/resource_manager.py

Hardware resource monitor for Bid2Build AI on Windows 11 laptops.
Monitors CPU, RAM, NVIDIA GPU utilization, dedicated VRAM, and SSD disk space.
Pauses new heavy tasks when configurable thresholds are exceeded.
"""

from __future__ import annotations

import logging
import shutil
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil

logger = logging.getLogger(__name__)

try:
    import pynvml  # type: ignore
    _HAS_PYNVML = True
except ImportError:
    pynvml = None
    _HAS_PYNVML = False


@dataclass
class ResourceThresholds:
    """Configurable resource safety thresholds for laptop protection."""

    max_ram_percent: float = 85.0
    min_available_ram_mb: float = 2048.0
    max_cpu_percent: float = 90.0
    max_gpu_util_percent: float = 92.0
    min_free_vram_mb: float = 350.0
    min_free_disk_gb: float = 2.0
    poll_interval_s: float = 2.0
    max_wait_s: float = 60.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _read_gpu_metrics() -> dict[str, Any]:
    """Read NVIDIA GPU utilization and VRAM via pynvml, failing gracefully if unavailable."""
    if not _HAS_PYNVML or pynvml is None:
        return {
            "available": False,
            "reason": "pynvml not installed",
        }

    initialized = False
    try:
        pynvml.nvmlInit()
        initialized = True
        device_count = pynvml.nvmlDeviceGetCount()
        if device_count < 1:
            return {
                "available": False,
                "reason": "No NVIDIA GPU detected",
            }

        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        name = pynvml.nvmlDeviceGetName(handle)
        if isinstance(name, bytes):
            name = name.decode("utf-8", errors="replace")

        mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
        try:
            util = pynvml.nvmlDeviceGetUtilizationRates(handle)
            gpu_util = float(util.gpu)
        except Exception:
            gpu_util = None

        total_mb = round(mem_info.total / (1024 * 1024), 1)
        used_mb = round(mem_info.used / (1024 * 1024), 1)
        free_mb = round(mem_info.free / (1024 * 1024), 1)

        return {
            "available": True,
            "name": name,
            "utilization_percent": gpu_util,
            "vram_total_mb": total_mb,
            "vram_used_mb": used_mb,
            "vram_free_mb": free_mb,
        }
    except Exception as exc:
        return {
            "available": False,
            "reason": f"GPU monitoring unavailable: {exc}",
        }
    finally:
        if initialized:
            try:
                pynvml.nvmlShutdown()
            except Exception:
                pass


def get_system_metrics(disk_path: str | Path = ".") -> dict[str, Any]:
    """Collect current CPU, RAM, GPU/VRAM, and disk metrics."""
    vm = psutil.virtual_memory()
    cpu_pct = psutil.cpu_percent(interval=0.1)

    target_path = Path(disk_path)
    if not target_path.exists():
        target_path = Path(".")
    disk = shutil.disk_usage(target_path)

    gpu = _read_gpu_metrics()

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cpu": {
            "percent": round(float(cpu_pct), 1),
            "logical_cores": psutil.cpu_count(logical=True),
        },
        "ram": {
            "total_mb": round(vm.total / (1024 * 1024), 1),
            "available_mb": round(vm.available / (1024 * 1024), 1),
            "used_percent": round(float(vm.percent), 1),
        },
        "gpu": gpu,
        "disk": {
            "total_gb": round(disk.total / (1024 ** 3), 2),
            "free_gb": round(disk.free / (1024 ** 3), 2),
            "used_percent": round((disk.used / disk.total) * 100.0, 1) if disk.total else 0.0,
        },
    }


class ResourceManager:
    """Evaluates system resource health against configurable thresholds."""

    def __init__(
        self,
        thresholds: ResourceThresholds | None = None,
        disk_path: str | Path = ".",
    ) -> None:
        self.thresholds = thresholds or ResourceThresholds()
        self.disk_path = Path(disk_path)

    def check_resources(self, require_gpu: bool = False) -> dict[str, Any]:
        """Return whether resources are safe for starting a heavy evaluation stage."""
        metrics = get_system_metrics(self.disk_path)
        reasons: list[str] = []

        ram = metrics["ram"]
        cpu = metrics["cpu"]
        disk = metrics["disk"]
        gpu = metrics["gpu"]

        if ram["used_percent"] > self.thresholds.max_ram_percent:
            reasons.append(
                f"RAM usage {ram['used_percent']}% exceeds max {self.thresholds.max_ram_percent}%"
            )
        if ram["available_mb"] < self.thresholds.min_available_ram_mb:
            reasons.append(
                f"Available RAM {ram['available_mb']} MB below min {self.thresholds.min_available_ram_mb} MB"
            )
        if cpu["percent"] > self.thresholds.max_cpu_percent:
            reasons.append(
                f"CPU usage {cpu['percent']}% exceeds max {self.thresholds.max_cpu_percent}%"
            )
        if disk["free_gb"] < self.thresholds.min_free_disk_gb:
            reasons.append(
                f"Free disk {disk['free_gb']} GB below min {self.thresholds.min_free_disk_gb} GB"
            )

        if gpu.get("available"):
            vram_free = gpu.get("vram_free_mb")
            gpu_util = gpu.get("utilization_percent")
            if require_gpu and vram_free is not None and vram_free < self.thresholds.min_free_vram_mb:
                reasons.append(
                    f"Free VRAM {vram_free} MB below min {self.thresholds.min_free_vram_mb} MB"
                )
            if require_gpu and gpu_util is not None and gpu_util > self.thresholds.max_gpu_util_percent:
                reasons.append(
                    f"GPU utilization {gpu_util}% exceeds max {self.thresholds.max_gpu_util_percent}%"
                )

        return {
            "ok": len(reasons) == 0,
            "pressure_reasons": reasons,
            "metrics": metrics,
            "thresholds": self.thresholds.to_dict(),
        }

    def wait_for_resources(
        self,
        require_gpu: bool = False,
        timeout_s: float | None = None,
    ) -> dict[str, Any]:
        """Wait up to timeout_s for resource pressure to clear."""
        limit = self.thresholds.max_wait_s if timeout_s is None else max(0.0, float(timeout_s))
        deadline = time.monotonic() + limit
        status = self.check_resources(require_gpu=require_gpu)

        while not status["ok"] and time.monotonic() < deadline:
            logger.warning(
                "Resource pressure detected (%s); waiting %.1fs...",
                "; ".join(status["pressure_reasons"]),
                self.thresholds.poll_interval_s,
            )
            time.sleep(min(self.thresholds.poll_interval_s, max(0.1, deadline - time.monotonic())))
            status = self.check_resources(require_gpu=require_gpu)

        return status
