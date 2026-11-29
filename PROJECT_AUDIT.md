# Bid2Build AI — Project Audit (Phase 0)

**Audit Date:** 2026-11-29  
**Repository Root:** `c:\Users\Lenovo\Downloads\AIbid2build-main\AIbid2build-main`  
**Target Hardware:** Windows 11, AMD Ryzen 7 7435HS (16 logical cores), 16 GB RAM target constraint (25.44 GB physical detected), NVIDIA GeForce RTX 4050 Laptop GPU (6141 MiB VRAM total, 4788 MiB free), SSD (77.76 GB free), `qwen3-vl:4b-instruct` via Ollama.

---

## 1. Repository Structure Overview

- **Entry points & core client:**
  - `main.py` — CLI with interactive agent mode and `--mode {validate, judge, leaderboard, report}`.
  - `ollama_client.py` — Ollama wrapper (`qwen3-vl:4b-instruct`, `temperature=0`, `num_ctx=6144`).
  - `tool_registry.py` — Registers 12 tools for interactive agent mode.
- **Evaluation & Pipeline (`tools/`):** 21 modules covering repo download/analysis, website/UI/Lighthouse/topic/visual/AI-judge/security/plagiarism evaluation, batch runner, scoring engine, score integrator, report generator, and leaderboard.
- **Configuration & Inputs:** `topic_configs/lost_and_found.json`, `input/submissions.csv`, `input/sample_submissions.csv`.
- **Sample Data & Artifacts:** `sample_repos/`, `test_website/`, `test_websites/`, `reports/`, `reports_fixed/`, `reports_test/`.
- **Tests:** `tests/` (7 test files) + root `test_topic_evaluator.py` (ad-hoc script).

---

## 2. Environment & Dependency Findings

1. **Missing Python dependencies in active environment (`Python 3.13.7`):**
   - `ollama` and `playwright` are listed in `requirements.txt` but not installed in the active Python environment, causing 6/7 `tests/*.py` files and `test_topic_evaluator.py` to fail pytest collection.
   - `psutil` (7.2.2) and `pynvml` are installed globally, but **missing from `requirements.txt`**.
2. **Missing External CLIs on host:**
   - `ollama`, `lighthouse`, `gitleaks`, `semgrep`, `dolos` are not currently on `PATH` (Node.js/npm and Git are available).
3. **Broken Root Test Script:**
   - `test_topic_evaluator.py` executes Playwright against `http://127.0.0.1:8000/index.html` at import time (no `if __name__ == "__main__":`), breaking `pytest` discovery.

---

## 3. Architectural, Security & Performance Findings

1. **No Laptop Resource Protection (Phase 1 Gap):**
   - No `resource_manager.py`, `execution_controller.py`, `evaluation_queue.py`, `checkpoint_manager.py`, or `cleanup_manager.py`.
   - `batch_runner.py` runs sequentially, which is good, but does not monitor RAM/CPU/GPU/VRAM/disk, cannot pause under resource pressure, and has no centralized timeout or cleanup controller.
2. **SSRF & External URL Gap (Phase 3I Security Gap):**
   - `tool_registry.py` and `lighthouse_evaluator.py` enforce `localhost`/`127.0.0.1` only.
   - **However**, `tools/website_evaluator.py` (`validate_website_url`) allows **any** `http`/`https` URL without blocking private IP ranges, cloud metadata endpoints (`169.254.169.254`), DNS-rebinding/redirects, or oversized downloads.
3. **AI Judge Limitations (Phase 2 Gap):**
   - `tools/ai_judge.py` implements 3-run median, `temperature=0`, and `<UNTRUSTED_CONTENT>` tags, but lacks problem-statement/difficulty-level awareness, evidence references, contradiction detection, confidence/uncertainty indicators, and human-review flags.
4. **Incomplete Evaluation Depth (Phase 3 Gaps):**
   - `website_evaluator.py` / `interaction_tester.py` inspect DOM elements and basic click/form existence, but do not check broken links (HTTP status), API/network failures, or real form/button behavioral outcomes.
   - `code_inspector.py` / `source_analyzer.py` lack dead-code/duplication metrics, error-handling inspection, and frontend/backend integration evidence.
   - `security_evaluator.py` lacks dependency vulnerability/hygiene checks.
5. **Competition Management & Organizer Dashboard (Phase 4 & 5 Gaps):**
   - No deadline validation or competition config file.
   - No failed-stage retry mechanism in `batch_runner.py` (other than full re-run).
   - No Organizer Dashboard or Human Review workflow (override with reason, audit trail, original AI score preservation).
6. **Duplicate/Legacy Output Folders:**
   - `reports/`, `reports_fixed/`, `reports_test/`, and `test_website/` vs `test_websites/` exist in the workspace.

---

## 4. Baseline Test Run Result

- `pytest -v` (full suite): **7 collection errors** (`ModuleNotFoundError: No module named 'ollama'` / `'playwright'`).
- `pytest tests/test_score_integrator.py -v`: **1 passed** in 0.14s.
