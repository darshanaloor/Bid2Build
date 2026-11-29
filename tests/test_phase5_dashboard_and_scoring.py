"""Tests for Phase 5 scoring, reports, leaderboard, human review, and dashboard."""

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.dashboard import create_dashboard_server
from tools.human_review import approve_submission, override_score
from tools.leaderboard import build_rankings
from tools.report_generator import generate_report
from tools.scoring_engine import (
    calculate_final_score,
    get_level_weights,
    score_code_readme,
    score_design_approach,
    score_functionality,
    score_innovation,
    score_topic_specific,
)


def test_official_scoring_formulas_easy_and_hard():
    easy = get_level_weights("easy")
    assert easy == {"design_approach": 25, "functionality": 40, "topic_specific": 15, "innovation": 10, "code_readme": 10}
    hard = get_level_weights("hard")
    assert hard == {"design_approach": 15, "functionality": 60, "topic_specific": 10, "innovation": 10, "code_readme": 5}

    f = score_functionality(4, 5, 40)
    assert f["score"] == 32.0

    t = score_topic_specific(5, 15)
    assert t["score"] == 15.0

    cr = score_code_readme(40, 20, 40, 10)
    assert cr["score"] == 10.0

    da = score_design_approach(10, 10, 100, 100, 25)
    assert da["score"] == 25.0

    inn = score_innovation(10, 10, dolos_copy_flagged=False)
    assert inn["score"] == 10.0
    inn_copied = score_innovation(10, 10, dolos_copy_flagged=True)
    assert inn_copied["score"] == 5.0

    fin = calculate_final_score([98.0], unspent_points=15, penalty=0.0)
    assert fin["final_score"] == 101.0  # Not capped at 100


def test_report_leaderboard_and_human_review(tmp_path):
    teams_dir = tmp_path / "teams"
    teams_dir.mkdir()

    state = {
        "eval_id": "T1_lost_and_found",
        "overall_status": "success",
        "submission": {
            "team_id": "T1",
            "problem_id": "lost_and_found",
            "level": "easy",
            "repo_url": "https://github.com/a/b",
            "site_url": "http://127.0.0.1:8000",
            "submitted_at": "2026-12-01T09:00:00Z",
            "unspent_points": 5,
        },
        "stages": {
            "ai_judge": {
                "status": "success",
                "result": {
                    "needs_human_review": True,
                    "review_reasons": ["High variance"],
                    "verified_features": ["search"],
                    "evidence_references": ["app.py"],
                    "confidence": "medium",
                },
            }
        },
        "scores": {
            "eligible_for_ranking": True,
            "app_score": {
                "total_app_score": 80.0,
                "breakdown": {
                    "design_approach": {"score": 20.0, "max_marks": 25},
                    "functionality": {"score": 32.0, "max_marks": 40},
                    "topic_specific": {"score": 12.0, "max_marks": 15},
                    "innovation": {"score": 8.0, "max_marks": 10},
                    "code_readme": {"score": 8.0, "max_marks": 10},
                },
            },
            "final_score": {"final_score": 81.0, "unspent_bonus": 1, "penalty": 0},
        },
    }
    (teams_dir / "T1_lost_and_found.json").write_text(json.dumps(state), encoding="utf-8")

    rep = generate_report(state, output_dir=teams_dir)
    assert rep["status"] == "success"
    rep_json = json.loads(Path(rep["json_path"]).read_text(encoding="utf-8"))
    assert rep_json["human_review"]["needs_human_review"] is True
    assert rep_json["evidence_summary"]["verified_features"] == ["search"]

    lb = build_rankings([state])
    assert len(lb["ranked"]) == 1
    assert lb["ranked"][0]["final_score"] == 81.0

    updated = override_score(tmp_path, "T1_lost_and_found", "innovation", 9.0, "Verified novel algorithm", "alice")
    assert updated["original_scores"]["app_score"]["total_app_score"] == 80.0
    assert updated["scores"]["app_score"]["total_app_score"] == 81.0
    assert updated["scores"]["final_score"]["final_score"] == 82.0

    approved = approve_submission(tmp_path, "T1_lost_and_found", "alice", "Looks good")
    assert approved["human_review"]["status"] == "approved"
    assert (tmp_path / "audit_log.jsonl").is_file()


def test_dashboard_server_auth_and_endpoints(tmp_path):
    teams_dir = tmp_path / "teams"
    teams_dir.mkdir()
    (teams_dir / "T1_p1.json").write_text(
        json.dumps({"eval_id": "T1_p1", "overall_status": "success", "submission": {"level": "easy"}}),
        encoding="utf-8",
    )

    server, token = create_dashboard_server(output_dir=tmp_path, port=0, token="secret-test-token")
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/overview") as resp:
            ov = json.loads(resp.read().decode("utf-8"))
            assert ov["total_teams"] == 1

        req_no_auth = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/review/approve",
            data=json.dumps({"eval_id": "T1_p1", "reviewer": "bob"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urllib.request.urlopen(req_no_auth)
            assert False, "Expected 401"
        except urllib.error.HTTPError as e:
            assert e.code == 401

        req_auth = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/review/approve",
            data=json.dumps({"eval_id": "T1_p1", "reviewer": "bob"}).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-Organizer-Token": token},
            method="POST",
        )
        with urllib.request.urlopen(req_auth) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            assert res["status"] == "ok"
    finally:
        server.shutdown()
        server.server_close()
