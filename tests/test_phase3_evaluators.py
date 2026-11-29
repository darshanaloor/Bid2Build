"""Tests for Phase 3 evaluation engine upgrades (code quality, security, URL safety)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.code_inspector import inspect_source_code
from tools.security_evaluator import evaluate_security
from tools.topic_evaluator import load_topic_config
from tools.url_safety import validate_target_url


def test_code_inspector_quality_metrics(tmp_path):
    (tmp_path / "app.py").write_text(
        "import os\nimport unused_mod\n\ndef route():\n    try:\n        return 1\n    except Exception:\n        return 0\n",
        encoding="utf-8",
    )
    (tmp_path / "client.js").write_text(
        "async function load() { return fetch('/api/items'); }\n",
        encoding="utf-8",
    )
    (tmp_path / "server.py").write_text(
        "@app.get('/api/items')\ndef items():\n    return []\n",
        encoding="utf-8",
    )
    res = json.loads(inspect_source_code(str(tmp_path)))
    assert res["status"] == "success"
    qm = res["quality_metrics"]
    assert qm["error_handling_blocks"] >= 1
    assert qm["has_fe_be_integration_evidence"] is True
    assert any("unused_mod" in u for u in qm["unused_python_imports"])


def test_security_dependency_hygiene(tmp_path):
    (tmp_path / "requirements.txt").write_text(
        "flask==3.0.0\npycrypto==2.6.1\nhttp://insecure.example.com/pkg.whl\n",
        encoding="utf-8",
    )
    (tmp_path / "package.json").write_text(
        json.dumps({"dependencies": {"express": "latest"}}),
        encoding="utf-8",
    )
    res = evaluate_security(tmp_path)
    assert res["status"] == "success"
    dep_issues = res["findings"]["dependency_issues"]
    labels = {d["label"] for d in dep_issues}
    assert "known_risky_package" in labels
    assert "insecure_http_dependency" in labels
    assert "unpinned_or_insecure_npm_dep" in labels


def test_url_safety_ssrf_blocking():
    ok_local, _ = validate_target_url("http://127.0.0.1:8000/index.html", mode="localhost_only")
    assert ok_local is True

    bad_pub_in_dev, _ = validate_target_url("https://example.com", mode="localhost_only")
    assert bad_pub_in_dev is False

    for ssrf_url in (
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/admin",
        "http://192.168.1.10/",
        "http://127.0.0.1:8080/",
        "http://metadata.google.internal/",
        "file:///etc/passwd",
        "http://user:pass@example.com/",
    ):
        ok, reason = validate_target_url(ssrf_url, mode="isolated_public", resolve_dns=False)
        assert ok is False, f"Expected {ssrf_url} to be blocked, got ok=True ({reason})"


def test_multiple_topic_configs_load():
    root = Path(__file__).resolve().parent.parent / "topic_configs"
    cfg1 = load_topic_config(str(root / "lost_and_found.json"))
    cfg2 = load_topic_config(str(root / "campus_events.json"))
    assert cfg1["total_features"] == 5
    assert cfg2["total_features"] == 5
