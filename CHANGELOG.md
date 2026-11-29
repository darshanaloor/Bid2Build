# Changelog

## [2.0.0] - 2026-11-29 (Phases 0–6 Upgrade)

### Phase 0 — Audit
- Added `PROJECT_AUDIT.md`, `DEVELOPMENT_ROADMAP.md`, and `IMPLEMENTATION_STATUS.md`.

### Phase 1 — Laptop-Safe Execution Infrastructure
- Added `tools/resource_manager.py`, `tools/execution_controller.py`, `tools/evaluation_queue.py`, `tools/checkpoint_manager.py`, and `tools/cleanup_manager.py`.
- Integrated sequential resource-gated execution, queue persistence, and atomic checkpointing into `tools/batch_runner.py`.
- Added `RESOURCE_POLICY.md` and `tests/test_phase1_infrastructure.py`.

### Phase 2 — Intelligent & Evidence-Based AI Judge
- Upgraded `tools/ai_judge.py` with problem statement/level/rubric context, verified vs. missing feature separation, contradiction detection, inter-run variance checks, confidence indicators, `needs_human_review` flags, and reproducibility metadata.
- Added `tests/test_phase2_ai_judge.py`.

### Phase 3 — Complete Evaluation Engine & URL Safety
- Added `tools/url_safety.py` (`localhost_only` and `isolated_public` SSRF/metadata/private-IP blocking + Playwright route isolation) and wired it into `tools/website_evaluator.py`.
- Enhanced `tools/code_inspector.py` with static quality metrics (duplication, error handling, FE/BE integration, unused Python imports).
- Enhanced `tools/security_evaluator.py` with dependency hygiene checks (`requirements.txt`, `package.json`).
- Enhanced `tools/website_evaluator.py` with API failure capture, broken internal link checks, and auth flow detection.
- Added `topic_configs/campus_events.json`, `SECURITY.md`, and `tests/test_phase3_evaluators.py`.
- Fixed Windows `platform.system()` subprocess mock collision in `tools/plagiarism_evaluator.py`.

### Phase 4 — Batch Processing & Competition Management
- Added `tools/competition_config.py`, `competition_config.json`, and `audit_log.jsonl` event logging.
- Enhanced `tools/submission_loader.py` with deadline validation (`flag`/`reject`) and topic config verification.
- Added `retry_failed_stages` to `tools/batch_runner.py` and `--mode retry` to `main.py`.

### Phase 5 — Scoring, Reports, Dashboard & Human Review
- Enhanced `tools/report_generator.py` with `evidence_summary` and `human_review` sections.
- Added `tools/human_review.py` and `tools/dashboard.py`, plus `--mode dashboard` in `main.py`.
- Added `tests/test_phase5_dashboard_and_scoring.py`.

### Phase 6 — Testing & Production Readiness
- Added `pytest.ini`, `ARCHITECTURE.md`, `TEST_REPORT.md`, `CHANGELOG.md`, and `tests/test_phase4_and_phase6_suite.py`.
- Updated `requirements.txt` with `psutil` and `nvidia-ml-py`.
