"""
tools/checkpoint_manager.py

Atomic checkpoint persistence and validation for Bid2Build AI.
Preserves backward compatibility with existing batch_runner checkpoint files.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def checkpoint_path(checkpoint_dir: Path, eval_id: str) -> Path:
    """Return the canonical checkpoint file path for an evaluation ID."""
    return Path(checkpoint_dir) / f"{eval_id}.json"


def compute_input_key(submission: dict[str, Any]) -> str:
    """Return a stable JSON key that invalidates a checkpoint if inputs change."""
    return json.dumps(
        {
            "repo_url": submission.get("repo_url", ""),
            "site_url": submission.get("site_url", ""),
            "problem_id": submission.get("problem_id", ""),
            "level": submission.get("level", ""),
        },
        sort_keys=True,
    )


def is_checkpoint_stale(checkpoint: dict[str, Any], submission: dict[str, Any]) -> bool:
    """Return True if any submission input changed since the checkpoint was saved."""
    return checkpoint.get("input_key") != compute_input_key(submission)


def validate_checkpoint(
    checkpoint: dict[str, Any] | None,
    submission: dict[str, Any],
    eval_id: str | None = None,
) -> tuple[bool, str]:
    """Validate checkpoint structure, identity, and input freshness."""
    if not isinstance(checkpoint, dict):
        return False, "Checkpoint is missing or not a JSON object."

    if eval_id and checkpoint.get("eval_id") != eval_id:
        return False, f"Checkpoint eval_id mismatch (expected {eval_id})."

    if not isinstance(checkpoint.get("stages"), dict):
        return False, "Checkpoint missing valid 'stages' dictionary."

    if is_checkpoint_stale(checkpoint, submission):
        return False, "Submission inputs changed since checkpoint was saved."

    return True, "valid"


def load_checkpoint(checkpoint_dir: Path, eval_id: str) -> dict[str, Any] | None:
    """Load saved checkpoint dict, or return None if missing or unreadable."""
    path = checkpoint_path(checkpoint_dir, eval_id)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Failed to read checkpoint %s: %s", path, exc)
        return None


def save_checkpoint(checkpoint_dir: Path, eval_id: str, state: dict[str, Any]) -> bool:
    """Atomically write checkpoint JSON using a temporary file + replace."""
    cp_dir = Path(checkpoint_dir)
    cp_dir.mkdir(parents=True, exist_ok=True)
    path = checkpoint_path(cp_dir, eval_id)
    tmp = path.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps(state, indent=2, default=str), encoding="utf-8")
        tmp.replace(path)
        return True
    except OSError as exc:
        logger.error("Failed to save checkpoint %s: %s", path, exc)
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        return False


def list_checkpoints(checkpoint_dir: Path) -> list[dict[str, Any]]:
    """Return summary metadata for all valid checkpoints in checkpoint_dir."""
    cp_dir = Path(checkpoint_dir)
    if not cp_dir.is_dir():
        return []

    summaries: list[dict[str, Any]] = []
    for path in sorted(cp_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                summaries.append(
                    {
                        "eval_id": data.get("eval_id", path.stem),
                        "overall_status": data.get("overall_status", "unknown"),
                        "stages_completed": [
                            k
                            for k, v in data.get("stages", {}).items()
                            if isinstance(v, dict) and v.get("status") in ("success", "partial")
                        ],
                        "path": str(path),
                    }
                )
        except (json.JSONDecodeError, OSError):
            continue
    return summaries
