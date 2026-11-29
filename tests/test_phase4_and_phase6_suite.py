"""Phase 4 & Phase 6 tests: competition config, deadlines, failure modes, security, and sequential performance."""

import io
import json
import sys
import time
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.batch_runner import retry_failed_stages, run_batch_evaluation
from tools.competition_config import load_competition_config
from tools.repository_downloader import download_github_repository
from tools.resource_manager import ResourceManager, ResourceThresholds, get_system_metrics
from tools.scoring_engine import score_functionality
from tools.security_evaluator import evaluate_security
from tools.submission_loader import load_submissions


def test_competition_config_and_deadline_validation(tmp_path):
    cfg_file = tmp_path / "competition_config.json"
    cfg_file.write_text(
        json.dumps({"competition_name": "TestHack", "submission_deadline": "2026-12-01T10:00:00Z", "late_submission_policy": "reject"}),
        encoding="utf-8",
    )
    cfg = load_competition_config(cfg_file)
    assert cfg.competition_name == "TestHack"
    assert cfg.late_submission_policy == "reject"

    csv_file = tmp_path / "subs.csv"
    csv_file.write_text(
        "team_id,level,problem_id,repo_url,site_url,submitted_at,unspent_points\n"
        "T1,easy,lost_and_found,https://github.com/a/b,http://127.0.0.1:8000,2026-12-01T09:00:00Z,0\n"
        "T2,easy,lost_and_found,https://github.com/a/c,http://127.0.0.1:8000,2026-12-01T11:00:00Z,0\n",
        encoding="utf-8",
    )
    loaded_reject = load_submissions(str(csv_file), deadline="2026-12-01T10:00:00Z", late_policy="reject")
    assert len(loaded_reject["valid"]) == 1
    assert len(loaded_reject["invalid"]) == 1

    loaded_flag = load_submissions(str(csv_file), deadline="2026-12-01T10:00:00Z", late_policy="flag")
    assert len(loaded_flag["valid"]) == 2
    assert loaded_flag["valid"][1]["is_late"] is True


def test_failure_invalid_scoring_data_and_missing_repo():
    with pytest.raises(ValueError):
        score_functionality(6, 5, 40)
    with pytest.raises(ValueError):
        score_functionality(True, 5, 40)

    sec = evaluate_security("nonexistent_dir_xyz_123")
    assert sec["status"] == "unavailable"
    assert sec["security_score_40"] is None


def test_security_archive_path_traversal_blocked():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../../evil.txt", "pwned")
    zip_bytes = buf.getvalue()

    class _FakeResp:
        def __init__(self, data: bytes):
            self._data = data
        def read(self, n: int = -1) -> bytes:
            return self._data if n < 0 else self._data[:n]
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    responses = iter([
        _FakeResp(json.dumps({"default_branch": "main"}).encode("utf-8")),
        _FakeResp(zip_bytes),
    ])
    with patch("tools.repository_downloader.urlopen", side_effect=lambda *a, **kw: next(responses)):
        out = download_github_repository("https://github.com/owner/repo")
    assert "Unsafe archive path" in out


def test_security_secret_leakage_detected(tmp_path):
    (tmp_path / "config.py").write_text('AWS_KEY = "AKIA1234567890ABCDEF"\n', encoding="utf-8")
    res = evaluate_security(tmp_path)
    assert res["status"] == "success"
    assert res["summary"]["secrets_found"] >= 1
    assert res["security_score_40"] < 40.0


def test_retry_failed_stages_and_sequential_5_team_performance(tmp_path):
    csv_file = tmp_path / "subs.csv"
    rows = ["team_id,level,problem_id,repo_url,site_url,submitted_at,unspent_points"]
    for i in range(1, 6):
        rows.append(
            f"T{i:03d},easy,lost_and_found,https://github.com/octocat/Hello-World,http://127.0.0.1:8000,2026-12-01T09:00:00Z,5"
        )
    csv_file.write_text("\n".join(rows) + "\n", encoding="utf-8")

    ok_stage = {"status": "success", "result": {}}
    before_metrics = get_system_metrics(tmp_path)
    t0 = time.perf_counter()

    with patch("tools.batch_runner._run_repo_analysis", return_value=ok_stage), \
         patch("tools.batch_runner._run_website", return_value={"status": "failed", "error": "down"}), \
         patch("tools.batch_runner._run_ui", return_value=ok_stage), \
         patch("tools.batch_runner._run_lighthouse", return_value=ok_stage), \
         patch("tools.batch_runner._run_topic", return_value=ok_stage), \
         patch("tools.batch_runner._run_visual", return_value={"status": "skipped"}), \
         patch("tools.batch_runner._run_ai_judge", return_value=ok_stage), \
         patch("tools.batch_runner._run_security", return_value=ok_stage):
        summary = run_batch_evaluation(
            str(csv_file),
            output_dir=str(tmp_path / "out"),
            resource_thresholds=ResourceThresholds(max_ram_percent=99.9, min_available_ram_mb=1.0, max_cpu_percent=99.9, min_free_disk_gb=0.01),
        )

    elapsed = time.perf_counter() - t0
    after_metrics = get_system_metrics(tmp_path)
    assert summary["total_valid"] == 5
    assert elapsed < 10.0
    assert (tmp_path / "out" / "audit_log.jsonl").is_file()
    assert after_metrics["ram"]["total_mb"] == before_metrics["ram"]["total_mb"]

    # Retry failed website stage for T001_lost_and_found
    with patch("tools.batch_runner._run_website", return_value=ok_stage), \
         patch("tools.batch_runner._run_visual", return_value=ok_stage):
        ret = retry_failed_stages(output_dir=str(tmp_path / "out"), eval_id="T001_lost_and_found")
    assert ret["retried_count"] == 1
