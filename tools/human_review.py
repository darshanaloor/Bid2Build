"""
tools/human_review.py

Authorized organizer human-review workflow:
- Inspect and approve evaluation results
- Override category scores with mandatory recorded reasons
- Preserve original AI / automated scores
- Request stage re-evaluation
- Maintain an immutable audit trail (audit_log.jsonl)
"""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.checkpoint_manager import load_checkpoint, save_checkpoint
from tools.competition_config import append_audit_event
from tools.scoring_engine import get_level_weights


def _team_file(output_dir: str | Path, eval_id: str) -> Path:
    return Path(output_dir) / "teams" / f"{eval_id}.json"


def _load_team_state(output_dir: str | Path, eval_id: str) -> dict[str, Any]:
    path = _team_file(output_dir, eval_id)
    if not path.is_file():
        raise FileNotFoundError(f"Team evaluation file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _save_team_state(output_dir: str | Path, eval_id: str, state: dict[str, Any]) -> None:
    path = _team_file(output_dir, eval_id)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, default=str), encoding="utf-8")
    tmp.replace(path)


def approve_submission(
    output_dir: str | Path,
    eval_id: str,
    reviewer: str,
    note: str = "",
) -> dict[str, Any]:
    """Mark a submission's evaluation as approved by an authorized organizer."""
    if not reviewer or not reviewer.strip():
        raise ValueError("reviewer is required.")

    state = _load_team_state(output_dir, eval_id)
    review = state.setdefault("human_review", {})
    review["status"] = "approved"
    review["reviewer"] = reviewer.strip()
    review["note"] = note.strip()
    review["reviewed_at"] = datetime.now(timezone.utc).isoformat()

    _save_team_state(output_dir, eval_id, state)
    append_audit_event(
        output_dir,
        "human_review_approved",
        reviewer.strip(),
        {"eval_id": eval_id, "note": note.strip()},
    )
    return state


def override_score(
    output_dir: str | Path,
    eval_id: str,
    category: str,
    new_score: float,
    reason: str,
    reviewer: str,
) -> dict[str, Any]:
    """
    Override a single category score while preserving original automated/AI scores
    and recording an immutable audit entry.
    """
    if not reviewer or not reviewer.strip():
        raise ValueError("reviewer is required.")
    if not reason or not reason.strip():
        raise ValueError("Override reason is required.")

    state = _load_team_state(output_dir, eval_id)
    level = state.get("submission", {}).get("level", "easy")
    weights = get_level_weights(level)

    if category not in weights:
        raise ValueError(f"Invalid category '{category}'. Must be one of {list(weights.keys())}.")

    max_marks = float(weights[category])
    val = float(new_score)
    if val < 0.0 or val > max_marks:
        raise ValueError(f"new_score must be between 0 and {max_marks} for {category} ({level}).")

    scores = state.setdefault("scores", {})
    # Preserve original scores once before any override
    if "original_scores" not in state:
        state["original_scores"] = copy.deepcopy(scores)

    app_score = scores.setdefault("app_score", {})
    breakdown = app_score.setdefault("breakdown", {})
    cat_entry = breakdown.setdefault(category, {"max_marks": max_marks})
    old_val = cat_entry.get("score")
    cat_entry["score"] = round(val, 2)
    cat_entry["overridden"] = True

    total_app = round(sum(float(v.get("score", 0.0) or 0.0) for v in breakdown.values()), 2)
    app_score["total_app_score"] = total_app

    final_block = scores.setdefault("final_score", {})
    unspent_bonus = float(final_block.get("unspent_bonus", 0) or 0)
    penalty = float(final_block.get("penalty", 0) or 0)
    final_block["final_score"] = round(total_app + unspent_bonus - penalty, 2)

    review = state.setdefault("human_review", {})
    review["status"] = "overridden"
    review["reviewer"] = reviewer.strip()
    review["reviewed_at"] = datetime.now(timezone.utc).isoformat()
    review.setdefault("overrides", []).append(
        {
            "category": category,
            "old_score": old_val,
            "new_score": round(val, 2),
            "reason": reason.strip(),
            "reviewer": reviewer.strip(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )

    _save_team_state(output_dir, eval_id, state)
    append_audit_event(
        output_dir,
        "score_override",
        reviewer.strip(),
        {
            "eval_id": eval_id,
            "category": category,
            "old_score": old_val,
            "new_score": round(val, 2),
            "reason": reason.strip(),
        },
    )
    return state


def request_reevaluation(
    output_dir: str | Path,
    eval_id: str,
    stage: str,
    reason: str,
    reviewer: str,
) -> dict[str, Any]:
    """Reset a stage in the checkpoint to 'pending' so retry/judge re-evaluates it."""
    if not reviewer or not reviewer.strip():
        raise ValueError("reviewer is required.")
    if not reason or not reason.strip():
        raise ValueError("Re-evaluation reason is required.")

    cp_dir = Path(output_dir) / "checkpoints"
    cp = load_checkpoint(cp_dir, eval_id)
    if cp is None:
        raise FileNotFoundError(f"Checkpoint not found for {eval_id}")

    if stage == "all":
        cp["stages"] = {}
    else:
        cp.setdefault("stages", {}).pop(stage, None)
    cp["overall_status"] = "pending"
    save_checkpoint(cp_dir, eval_id, cp)

    append_audit_event(
        output_dir,
        "reevaluation_requested",
        reviewer.strip(),
        {"eval_id": eval_id, "stage": stage, "reason": reason.strip()},
    )
    return cp
