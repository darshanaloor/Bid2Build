# Bid2Build AI — Production Readiness Report

**Validation Date:** 2026-11-29  
**Platform:** Windows 11, Python 3.13.7 (`.venv`), `pytest 9.2.0`  
**Final Recommendation:** **CONDITIONALLY READY** (Not ready for live competition until Ollama + `qwen3-vl:4b-instruct` and Lighthouse CLI are installed and verified live on this host.)

---

## 1. Hardware & RAM Discrepancy Investigation

- **RAM Discrepancy Explained:** `psutil.virtual_memory().total` reports `25,439,199,232` bytes (`24,260.7 MiB` = **23.69 GiB** usable physical RAM). Earlier reporting displayed `25.44 GB` because it divided bytes by `10^9` (decimal GB) instead of `1024^3` (binary GiB). The machine physically has **24 GB RAM** installed (~312 MiB reserved by hardware/iGPU), not 16 GB.
- **GPU VRAM:** NVIDIA GeForce RTX 4050 Laptop GPU — **6141 MiB** total VRAM (`5015.9 MiB` free at validation baseline, `1125.1 MiB` used).
- **CPU & Disk:** AMD Ryzen 7 7435HS (16 logical cores), `71.12 GB` free SSD space on `C:` (`245.37 GB` total).

---

## 2. Automated Test Suite Results (`.venv\Scripts\pytest.exe -v`)

- **Passed:** **71 / 71** tests in **30.49s** (zero exclusions).
- **Failed:** **0**
- **Skipped:** **0**
- Includes `tests/test_pipeline_regressions.py` (10/10 passed) and `tests/test_visual_evaluator.py` (8/8 passed), plus all Phase 1–6 unit, integration, failure, security, and scoring tests.

---

## 3. Live Integration Results

| Integration | Status | Observed Result |
|---|---|---|
| Python `.venv` & `requirements.txt` | **VERIFIED** | Installed cleanly (`ollama==0.6.3`, `playwright==1.65.2`, `psutil==7.2.2`, `nvidia-ml-py`, `pydantic==2.14.4`, `pytest==9.2.0`) |
| Playwright Chromium (`v1255`) | **VERIFIED** | Installed and executed live against local HTTP server (`Playwright OK`) |
| Ollama & `qwen3-vl:4b-instruct` | **BLOCKED / NOT INSTALLED** | `ollama.exe` not found; `127.0.0.1:11434` actively refused connection (`WinError 10061`) |
| Lighthouse CLI | **BLOCKED / NOT INSTALLED** | `lighthouse` not found on `PATH` |
| Dolos (`@dodona/dolos`) | **NOT INSTALLED** | `dolos` not found on `PATH`; `plagiarism_evaluator` cleanly returned `unavailable` (`flagged=None`) |
| Gitleaks / Semgrep (Optional) | **NOT INSTALLED** | Built-in regex + dependency hygiene scanner ran cleanly |

---

## 4. One-Team End-to-End Evaluation (`TEAM001_lost_and_found`)

Executed sequentially against `sample_repos/team001_lost_and_found` and a live local HTTP server serving `test_websites/lost_and_found/index.html`:

- **Elapsed Time:** `14.23s`
- **Overall Status:** `partial` (correctly marked `incomplete` for ranking because AI Judge, Visual, and Lighthouse were unavailable)
- **Stage Results:**
  - `repo_analysis`: `success`
  - `website`: `success` (`desktop_loaded: true`, `mobile_loaded: true`, `mobile_horizontal_overflow: false`, `javascript_error_count: 0`)
  - `ui`: `success`
  - `topic`: `success` (`5/5` features found)
  - `security`: `success` (`40.0/40`)
  - `lighthouse`: `failed` (CLI missing)
  - `visual`: `unavailable` (Ollama offline)
  - `ai_judge`: `incomplete` (3 sequential runs attempted, all 3 failed to connect to Ollama; no scores invented)
  - `plagiarism`: `unavailable` (Dolos missing)
- **Reports & Leaderboard:** Per-team JSON/HTML report and CSV/JSON/HTML leaderboard generated cleanly (`status: success`).
- **Checkpoint Recovery:** Verified deliberate interruption (`overall_status: paused`) followed by resume preserving completed `repo_analysis` without re-execution.
- **Dashboard & Human Review:** Verified `401` on unauthorized POST, `200 ok` on authenticated `X-Organizer-Token` approval, and immutable `audit_log.jsonl` recording.

---

## 5. Actual Laptop Resource Measurements (During 1-Team Evaluation)

| Metric | Before Evaluation | After Evaluation | Delta |
|---|---|---|---|
| CPU Usage | `12.0%` | `15.8%` | `+3.8%` |
| RAM Available | `12,852.9 MB` (`47.0%` used) | `12,834.1 MB` (`47.1%` used) | `-18.8 MB` |
| GPU VRAM Free | `5,015.9 MB` / `6,141.0 MB` | `5,016.2 MB` / `6,141.0 MB` | `+0.3 MB` |
| SSD Free | `71.12 GB` | `71.11 GB` | `-0.01 GB` |
| Leftover Playwright Chromium Processes | — | `0` | Clean |

---

## 6. Security Findings

- **URL Isolation Verified:** `localhost_only` blocks public URLs; `isolated_public` blocks `169.254.169.254`, `192.168.1.1`, and `127.0.0.1` (`validate_target_url`).
- **Archive & Path Traversal Verified:** ZIP slip traversal blocked in `repository_downloader.py`; dashboard `/reports/` restricts reads to `output_dir`.
- **Limitations:**
  1. For untrusted public student websites in production, run inside a network-isolated container/VM with OS-level egress firewall rules (in addition to `url_safety.py`).
  2. Organizer Dashboard binds to `127.0.0.1` over HTTP (not HTTPS); keep local-only and always set `BID2BUILD_ORGANIZER_TOKEN`.

---

## 7. Remaining Blockers Before Live Competition

1. **Install & start Ollama + pull `qwen3-vl:4b-instruct`** (`ollama pull qwen3-vl:4b-instruct`), then run one live 3-run AI judge + visual evaluation to verify real VRAM usage and median scoring on the RTX 4050.
2. **Install Lighthouse CLI** (`npm install -g lighthouse`) and verify mobile Accessibility & Best Practices extraction on a live URL.
3. *(Optional)* Install `@dodona/dolos`, `gitleaks`, and `semgrep` if cross-team AST plagiarism and external secret/SAST scanning are required for the event.
