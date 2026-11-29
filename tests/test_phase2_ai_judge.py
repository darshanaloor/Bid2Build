"""Tests for Phase 2 evidence-based AI judge (mocked Ollama)."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.ai_judge import _build_prompt, run_ai_judge


def _mock_chat_response(payload: dict):
    return SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))


def test_prompt_includes_problem_and_rubric():
    p = _build_prompt(
        team_id="T1",
        readme_text="Lost and found app",
        source_summary="Flask app",
        problem_id="lost_and_found",
        problem_description="Lost and Found Management System",
        level="hard",
    )
    assert "lost_and_found" in p
    assert "HARD" in p
    assert "Functionality=60" in p


def test_three_run_median_and_contradiction_review_flag():
    runs_data = [
        {
            "understanding_feasibility": 8,
            "ui_look": 7,
            "innovation": 6,
            "confidence": "high",
            "reasoning": {"understanding_feasibility": "Clear", "ui_look": "Good", "innovation": "Standard"},
            "verified_features": ["search bar"],
            "missing_implementations": ["auth"],
            "contradictions": ["README claims auth, none found in code"],
            "evidence_references": ["app.py"],
        },
        {
            "understanding_feasibility": 7,
            "ui_look": 6,
            "innovation": 5,
            "confidence": "medium",
            "reasoning": {"understanding_feasibility": "Clear", "ui_look": "Ok", "innovation": "Basic"},
            "verified_features": ["search bar"],
            "missing_implementations": [],
            "contradictions": [],
            "evidence_references": ["index.html"],
        },
        {
            "understanding_feasibility": 9,
            "ui_look": 8,
            "innovation": 7,
            "confidence": "high",
            "reasoning": {"understanding_feasibility": "Solid", "ui_look": "Nice", "innovation": "Good"},
            "verified_features": ["listings"],
            "missing_implementations": [],
            "contradictions": [],
            "evidence_references": ["app.py"],
        },
    ]
    iter_responses = iter([_mock_chat_response(d) for d in runs_data])

    with patch("tools.ai_judge.chat", side_effect=lambda **kwargs: next(iter_responses)):
        res = run_ai_judge(
            team_id="T1",
            readme_text="Claims auth and search",
            source_summary="Python Flask",
            website_evidence="Website tests: desktop_loaded=true",
            problem_id="lost_and_found",
            level="easy",
        )

    assert res["status"] == "success"
    assert res["medians"] == {
        "understanding_feasibility": 8.0,
        "ui_look": 7.0,
        "innovation": 6.0,
    }
    assert res["needs_human_review"] is True
    assert any("Contradictions" in r for r in res["review_reasons"])
    assert res["reproducibility"]["required_runs"] == 3
    assert "prompt_sha256" in res["reproducibility"]


def test_incomplete_when_fewer_than_three_runs_succeed():
    def failing_chat(**kwargs):
        raise RuntimeError("Ollama offline")

    with patch("tools.ai_judge.chat", side_effect=failing_chat):
        res = run_ai_judge(
            team_id="T2",
            readme_text="Valid readme",
            source_summary="JS",
        )

    assert res["status"] == "incomplete"
    assert res["medians"] is None
    assert res["needs_human_review"] is True
