"""
tools/competition_config.py

Loads and validates competition-level settings (deadlines, thresholds,
URL safety mode, and laptop resource thresholds) and provides append-only
audit logging.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.resource_manager import ResourceThresholds

logger = logging.getLogger(__name__)


@dataclass
class CompetitionConfig:
    competition_name: str = "Bid2Build Hackathon"
    submission_deadline: str | None = None
    late_submission_policy: str = "flag"  # "flag" | "reject"
    plagiarism_threshold: float | None = None
    url_safety_mode: str = "localhost_only"
    topic_configs_dir: str = "topic_configs"
    resource_thresholds: ResourceThresholds = field(default_factory=ResourceThresholds)


def load_competition_config(config_path: str | Path = "competition_config.json") -> CompetitionConfig:
    """Load competition_config.json if present, else return safe defaults."""
    path = Path(config_path)
    if not path.is_file():
        return CompetitionConfig()

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Could not parse %s (%s); using defaults.", path, exc)
        return CompetitionConfig()

    if not isinstance(raw, dict):
        return CompetitionConfig()

    rt_raw = raw.get("resource_thresholds", {})
    if not isinstance(rt_raw, dict):
        rt_raw = {}

    rt = ResourceThresholds(
        max_ram_percent=float(rt_raw.get("max_ram_percent", 85.0)),
        min_available_ram_mb=float(rt_raw.get("min_available_ram_mb", 2048.0)),
        max_cpu_percent=float(rt_raw.get("max_cpu_percent", 90.0)),
        max_gpu_util_percent=float(rt_raw.get("max_gpu_util_percent", 92.0)),
        min_free_vram_mb=float(rt_raw.get("min_free_vram_mb", 800.0)),
        min_free_disk_gb=float(rt_raw.get("min_free_disk_gb", 2.0)),
        poll_interval_s=float(rt_raw.get("poll_interval_s", 2.0)),
        max_wait_s=float(rt_raw.get("max_wait_s", 60.0)),
    )

    policy = str(raw.get("late_submission_policy", "flag")).strip().lower()
    if policy not in ("flag", "reject"):
        policy = "flag"

    return CompetitionConfig(
        competition_name=str(raw.get("competition_name", "Bid2Build Hackathon")),
        submission_deadline=raw.get("submission_deadline"),
        late_submission_policy=policy,
        plagiarism_threshold=raw.get("plagiarism_threshold"),
        url_safety_mode=str(raw.get("url_safety_mode", "localhost_only")),
        topic_configs_dir=str(raw.get("topic_configs_dir", "topic_configs")),
        resource_thresholds=rt,
    )


def append_audit_event(
    output_dir: str | Path,
    event_type: str,
    actor: str,
    details: dict[str, Any],
) -> None:
    """Append an immutable JSONL audit record to <output_dir>/audit_log.jsonl."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    log_file = out / "audit_log.jsonl"
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "actor": actor,
        "details": details,
    }
    try:
        with log_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, default=str) + "\n")
    except OSError as exc:
        logger.warning("Failed to write audit log: %s", exc)
