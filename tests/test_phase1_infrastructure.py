"""Unit tests for Phase 1 laptop-safe execution infrastructure."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.checkpoint_manager import (
    compute_input_key,
    is_checkpoint_stale,
    load_checkpoint,
    save_checkpoint,
    validate_checkpoint,
)
from tools.cleanup_manager import CleanupManager
from tools.evaluation_queue import EvaluationQueue
from tools.execution_controller import ExecutionController
from tools.resource_manager import ResourceManager, ResourceThresholds, get_system_metrics


def test_resource_metrics_and_thresholds():
    metrics = get_system_metrics(".")
    assert "cpu" in metrics and "ram" in metrics and "disk" in metrics and "gpu" in metrics
    assert metrics["ram"]["total_mb"] > 0

    rm_ok = ResourceManager(ResourceThresholds(max_ram_percent=99.9, min_available_ram_mb=1.0, max_cpu_percent=99.9, min_free_disk_gb=0.01))
    res = rm_ok.check_resources(require_gpu=False)
    assert res["ok"] is True

    rm_pressure = ResourceManager(ResourceThresholds(max_ram_percent=0.1, max_wait_s=0.1, poll_interval_s=0.05))
    res_bad = rm_pressure.check_resources(require_gpu=False)
    assert res_bad["ok"] is False
    assert any("RAM" in r for r in res_bad["pressure_reasons"])


def test_checkpoint_save_load_and_validation(tmp_path):
    sub = {
        "team_id": "TEAM1",
        "problem_id": "lost_and_found",
        "level": "easy",
        "repo_url": "https://github.com/a/b",
        "site_url": "http://127.0.0.1:8000",
    }
    state = {
        "eval_id": "TEAM1_lost_and_found",
        "input_key": compute_input_key(sub),
        "submission": sub,
        "stages": {"repo_analysis": {"status": "success"}},
    }
    assert save_checkpoint(tmp_path, "TEAM1_lost_and_found", state) is True
    loaded = load_checkpoint(tmp_path, "TEAM1_lost_and_found")
    assert loaded is not None
    ok, _ = validate_checkpoint(loaded, sub, eval_id="TEAM1_lost_and_found")
    assert ok is True
    assert is_checkpoint_stale(loaded, sub) is False

    changed_sub = dict(sub, site_url="http://127.0.0.1:9000")
    assert is_checkpoint_stale(loaded, changed_sub) is True


def test_evaluation_queue_recovery(tmp_path):
    q_file = tmp_path / "queue.json"
    q = EvaluationQueue(q_file)
    subs = [
        {"team_id": "T1", "problem_id": "p1", "level": "easy", "repo_url": "r1", "site_url": "s1"},
        {"team_id": "T2", "problem_id": "p1", "level": "hard", "repo_url": "r2", "site_url": "s2"},
    ]
    q.enqueue_batch(subs)
    assert q.get_summary()["pending"] == 2

    nxt = q.next_pending()
    assert nxt["eval_id"] == "T1_p1"
    q.mark_running("T1_p1", "website")

    # Simulate crash & reload
    q2 = EvaluationQueue(q_file)
    recovered = q2.recover_interrupted()
    assert recovered == ["T1_p1"]
    assert q2.next_pending()["eval_id"] == "T1_p1"


def test_execution_controller_timeout_and_resource_pause():
    rm_pressure = ResourceManager(ResourceThresholds(max_ram_percent=0.1, max_wait_s=0.1, poll_interval_s=0.05))
    ctrl_pressure = ExecutionController(resource_manager=rm_pressure)
    res = ctrl_pressure.run_stage("website", lambda: {"status": "success"}, heavy=True, resource_wait_s=0.1)
    assert res["status"] == "paused_resource_pressure"

    rm_ok = ResourceManager(ResourceThresholds(max_ram_percent=99.9, min_available_ram_mb=1.0, max_cpu_percent=99.9, min_free_disk_gb=0.01))
    ctrl_ok = ExecutionController(resource_manager=rm_ok, default_timeout_s=0.2)

    def slow_fn():
        time.sleep(1.0)
        return {"status": "success"}

    res_to = ctrl_ok.run_stage("slow", slow_fn, timeout_s=0.2)
    assert res_to["status"] == "failed"
    assert "timed out" in res_to["error"]


def test_cleanup_manager_protects_reports(tmp_path):
    temp_root = tmp_path / "allowed_tmp"
    temp_root.mkdir()
    victim = temp_root / "scratch.txt"
    victim.write_text("temp", encoding="utf-8")

    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    report_file = reports_dir / "TEAM1.json"
    report_file.write_text("{}", encoding="utf-8")

    cm = CleanupManager(allowed_temp_roots=[temp_root])
    assert cm.register_temp_path(victim) is True
    assert cm.register_temp_path(report_file) is False

    out = cm.cleanup_temp_paths()
    assert str(victim.resolve()) in out["removed"]
    assert not victim.exists()
    assert report_file.exists()
