# Bid2Build AI — System Architecture

## 1. Overview
Bid2Build AI is a sequential, laptop-safe automated hackathon judging platform designed for Windows 11 (AMD Ryzen 7 7435HS, 16 GB RAM target constraint, NVIDIA RTX 4050 6 GB VRAM, `qwen3-vl:4b-instruct` via Ollama).

## 2. Execution Flow
1. **CLI Entry (`main.py`)**: Supports interactive agent mode, `--mode validate`, `--mode judge`, `--mode leaderboard`, `--mode report`, `--mode retry`, and `--mode dashboard`.
2. **Submission Validation (`tools/submission_loader.py` + `tools/competition_config.py`)**: Validates CSV schema, duplicates, topic config existence, and optional submission deadlines (`flag` or `reject`).
3. **Laptop-Safe Batch Orchestration (`tools/batch_runner.py`)**:
   - `EvaluationQueue` (`tools/evaluation_queue.py`) persists FIFO queue state in `reports/queue.json` and recovers interrupted runs.
   - `ExecutionController` (`tools/execution_controller.py`) enforces a single-execution lock (no concurrent AI + browser), configurable timeouts, pause/resume, and pre-stage resource checks via `ResourceManager` (`tools/resource_manager.py`).
   - `CheckpointManager` (`tools/checkpoint_manager.py`) atomically saves per-stage checkpoints in `reports/checkpoints/<eval_id>.json` and invalidates stale checkpoints if inputs change.
   - `CleanupManager` (`tools/cleanup_manager.py`) closes Playwright browsers and removes explicitly registered temporary files without touching original submissions or reports.
4. **8-Stage Per-Team Pipeline + Batch Plagiarism**:
   - `repo_analysis`: GitHub ZIP download (25 MB / 5,000 files / 100 MB caps) + source structure + `code_inspector.py` (duplication, error-handling, FE/BE integration, unused imports) + `readme_evaluator.py`.
   - `website`: Playwright desktop (1366x768) + mobile (390x844) evaluation, JS errors, API failures, broken links, auth detection, screenshots, guarded by `tools/url_safety.py`.
   - `ui`: 5-dimension WCAG & layout checks (`tools/ui_evaluator.py`).
   - `lighthouse`: Desktop + Mobile Lighthouse audits (`tools/lighthouse_evaluator.py`).
   - `topic`: Configurable JSON feature tests (`topic_configs/*.json`).
   - `visual`: Qwen3-VL screenshot visual design evaluation (`tools/visual_evaluator.py`).
   - `ai_judge`: 3 independent `qwen3-vl:4b-instruct` runs (`temperature=0`), median scoring, problem/level rubric context, contradiction & variance detection, and human review flagging (`tools/ai_judge.py`).
   - `security`: Static secret, dangerous-pattern, sensitive-file, and dependency hygiene scan + optional Gitleaks/Semgrep (`tools/security_evaluator.py`).
   - `plagiarism`: Cross-team Dolos AST analysis (`tools/plagiarism_evaluator.py`).
5. **Scoring, Reporting, Dashboard & Human Review**:
   - `tools/scoring_engine.py` & `tools/score_integrator.py`: Official Easy/Hard formulas, mobile-only Lighthouse Accessibility/Best Practices, no invented scores on incomplete stages.
   - `tools/report_generator.py` & `tools/leaderboard.py`: JSON/HTML team reports and CSV/JSON/HTML leaderboard.
   - `tools/dashboard.py` & `tools/human_review.py`: Token-authenticated local web dashboard (`127.0.0.1`) with human approval, score overrides (preserving `original_scores`), re-evaluation requests, and `audit_log.jsonl`.
