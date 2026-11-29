# Bid2Build AI — Development Roadmap

Development proceeds strictly sequentially across Phases 0–6. Each phase must pass its acceptance tests before the next phase begins.

---

## Phase 0: Full Project Audit (Complete)
- Inspect all files, `tools/`, `topic_configs/`, `tests/`, `requirements.txt`, `README.md`.
- Produce `PROJECT_AUDIT.md`, `DEVELOPMENT_ROADMAP.md`, and `IMPLEMENTATION_STATUS.md`.

## Phase 1: Laptop-Safe Execution Infrastructure
- Implement:
  - `tools/resource_manager.py` (CPU, RAM, GPU, VRAM, disk monitoring via `psutil` & `pynvml`, configurable thresholds, graceful fallback).
  - `tools/execution_controller.py` (sequential execution lock, timeouts, pause/resume, graceful shutdown, pre-stage resource checks).
  - `tools/evaluation_queue.py` (persistent team queue, stage status tracking, interrupted work recovery).
  - `tools/checkpoint_manager.py` (atomic checkpoints, input hash validation, backward-compatible loading).
  - `tools/cleanup_manager.py` (browser close tracking, safe temp cleanup, never deletes original submissions/reports).
- Integrate into `tools/batch_runner.py`.
- Add `RESOURCE_POLICY.md` and Phase 1 unit tests.

## Phase 2: Intelligent & Evidence-Based AI Judge
- Enhance `tools/ai_judge.py`:
  - Problem statement & difficulty (`easy`/`hard`) context + official rubric awareness.
  - Evidence references, confidence/uncertainty indicators, contradiction detection, hallucination safeguards.
  - Human review flags (`needs_human_review`, reasons) & reproducible evaluation metadata.
  - Preserve 3-run sequential median & `incomplete` status when `<3` runs succeed.
- Add Phase 2 unit tests.

## Phase 3: Complete Submission Evaluation Engine
- **3A (Repo & Code):** Dead-code/duplication heuristics, error-handling inspection, frontend/backend integration evidence, maintainability metrics.
- **3B (Website Functionality):** Broken link checks, API/network failure monitoring, form/button behavioral verification.
- **3C (Topic-Specific):** Richer behavioral assertions & evidence; additional topic config support.
- **3D/3E/3F (UI, Lighthouse, Visual):** Verify mobile Accessibility & Best Practices wiring, screenshot size/resolution caps.
- **3G (Security):** Dependency vulnerability/hygiene checks alongside regex + optional Gitleaks/Semgrep.
- **3H (Plagiarism):** Verify Dolos wrapper, threshold rules, `unavailable` status preservation.
- **3I (External Website Safety):** Implement `tools/url_safety.py` (SSRF protection, private/loopback/metadata IP blocking, redirect validation, response size/download caps, isolated browser context options) with explicit `development_localhost_only` vs `isolated_public` modes.
- Update `SECURITY.md` and add Phase 3 tests.

## Phase 4: Batch Processing & Competition Management
- Add competition config (`competition_config.json` / loader) for deadlines, thresholds, and resource policy.
- Enhance `submission_loader.py` (deadline validation, duplicate detection).
- Enhance `batch_runner.py` (queue integration, failed-stage retry, evaluation logs, audit history).

## Phase 5: Scoring, Reports, Dashboard & Leaderboard
- Verify `scoring_engine.py` & `score_integrator.py` against all official Easy/Hard formulas.
- Enhance `report_generator.py` with evidence references, human review flags, security/code quality findings.
- Enhance `leaderboard.py` with official tie-breakers and unranked/incomplete handling.
- Build lightweight local Organizer Dashboard (`tools/dashboard.py` using Python `http.server` / standard library + clean HTML/JS) with Human Review workflow (approve, override with reason, preserve AI scores, audit trail, organizer auth token).

## Phase 6: Testing, Security & Production Readiness
- Complete unit, integration, failure, security, and small-scale sequential performance tests.
- Create `ARCHITECTURE.md`, `TEST_REPORT.md`, `CHANGELOG.md`, update `README.md` & `requirements.txt`.
- Run full test suite and record actual laptop resource measurements.
