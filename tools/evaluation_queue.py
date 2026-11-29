"""
tools/evaluation_queue.py

Sequential team evaluation queue with persistent state and crash recovery.
Processes one team at a time and records per-stage progress.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class EvaluationQueue:
    """Persistent FIFO queue for sequential team evaluations."""

    def __init__(self, queue_file: str | Path | None = None) -> None:
        self.queue_file = Path(queue_file) if queue_file else None
        self.items: list[dict[str, Any]] = []
        if self.queue_file and self.queue_file.is_file():
            self.load()

    def load(self) -> None:
        if not self.queue_file or not self.queue_file.is_file():
            return
        try:
            data = json.loads(self.queue_file.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self.items = data
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("Could not load queue file %s: %s", self.queue_file, exc)

    def save(self) -> None:
        if not self.queue_file:
            return
        self.queue_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.queue_file.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self.items, indent=2, default=str), encoding="utf-8")
            tmp.replace(self.queue_file)
        except OSError as exc:
            logger.warning("Could not save queue file %s: %s", self.queue_file, exc)

    def enqueue_batch(self, submissions: list[dict[str, Any]]) -> None:
        """Add submissions to the queue, preserving existing items with matching eval_id."""
        existing = {item["eval_id"]: item for item in self.items if "eval_id" in item}
        updated: list[dict[str, Any]] = []

        for sub in submissions:
            eval_id = f"{sub['team_id']}_{sub['problem_id']}"
            prev = existing.get(eval_id)
            if prev and prev.get("submission") == sub:
                updated.append(prev)
            else:
                updated.append(
                    {
                        "eval_id": eval_id,
                        "team_id": sub["team_id"],
                        "problem_id": sub["problem_id"],
                        "status": "pending",
                        "current_stage": None,
                        "stages": {},
                        "submission": sub,
                        "updated_at": _now_iso(),
                    }
                )
        self.items = updated
        self.save()

    def recover_interrupted(self) -> list[str]:
        """Reset any interrupted 'running' or 'paused' entries back to 'pending'."""
        recovered: list[str] = []
        for item in self.items:
            if item.get("status") in ("running", "paused"):
                item["status"] = "pending"
                item["updated_at"] = _now_iso()
                recovered.append(item["eval_id"])
        if recovered:
            self.save()
        return recovered

    def next_pending(self) -> dict[str, Any] | None:
        """Return the next pending item without removing it."""
        for item in self.items:
            if item.get("status") == "pending":
                return item
        return None

    def _find(self, eval_id: str) -> dict[str, Any] | None:
        for item in self.items:
            if item.get("eval_id") == eval_id:
                return item
        return None

    def mark_running(self, eval_id: str, current_stage: str | None = None) -> None:
        item = self._find(eval_id)
        if item is not None:
            item["status"] = "running"
            item["current_stage"] = current_stage
            item["updated_at"] = _now_iso()
            self.save()

    def update_stage(self, eval_id: str, stage: str, status: str) -> None:
        item = self._find(eval_id)
        if item is not None:
            item.setdefault("stages", {})[stage] = status
            item["current_stage"] = stage
            item["updated_at"] = _now_iso()
            self.save()

    def mark_paused(self, eval_id: str, reason: str) -> None:
        item = self._find(eval_id)
        if item is not None:
            item["status"] = "paused"
            item["pause_reason"] = reason
            item["updated_at"] = _now_iso()
            self.save()

    def mark_completed(self, eval_id: str, overall_status: str) -> None:
        item = self._find(eval_id)
        if item is not None:
            item["status"] = "completed"
            item["overall_status"] = overall_status
            item["current_stage"] = None
            item["updated_at"] = _now_iso()
            self.save()

    def get_summary(self) -> dict[str, Any]:
        counts = {"pending": 0, "running": 0, "paused": 0, "completed": 0}
        for item in self.items:
            st = item.get("status", "pending")
            counts[st] = counts.get(st, 0) + 1
        return {
            "total": len(self.items),
            **counts,
        }
