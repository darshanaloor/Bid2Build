# Bid2Build AI — Final Live Validation Report

**Validation Date:** 2026-11-29  
**Host OS & Hardware:** Windows 11, AMD Ryzen 7 7435HS (16 logical cores), 23.69 GiB usable physical RAM (24 GB installed), NVIDIA GeForce RTX 4050 Laptop GPU (6141 MiB total VRAM), SSD (62.90 GB free)  
**Conclusion:** **READY FOR CONTROLLED COMPETITION PILOT**

---

## 1. Installed Software & Versions

| Component | Version / Detail | Verification |
|---|---|---|
| Python (`.venv`) | `3.13.7` | Verified (`pytest`: `71/71` passed) |
| Playwright + Chromium | `playwright==1.65.2`, Chromium `v1255` | Verified live (`Playwright OK`) |
| Ollama | `0.40.19` (daemon on `127.0.0.1:11434`) | Verified live |
| Ollama Model | `qwen3-vl:4b-instruct` (pulled, ~3.3 GB) | Verified live (`OLLAMA_LIVE_OK`) |
| Lighthouse CLI | `13.6.0` (via `npm install -g lighthouse`) | Verified live (desktop + mobile) |
| Dolos (`@dodona/dolos`) | Not installed | Cleanly reported `unavailable` |

---

## 2. Live Ollama & Lighthouse Verification

- **Ollama Direct Client Test (`ollama_client.ask_ollama`):**
  - Model: `qwen3-vl:4b-instruct`
  - Prompt: `Reply with exactly: OLLAMA_LIVE_OK`
  - Actual Response: `OLLAMA_LIVE_OK`
- **Lighthouse Live Audit (`TEAM001_lost_and_found`):**
  - Desktop scores: `performance=100`, `accessibility=100`, `best_practices=96`, `seo=90`
  - Mobile scores: `performance=100`, `accessibility=100`, `best_practices=96`, `seo=90`
  - Official formula used **mobile** Accessibility (`100.0`) and Best Practices (`96.0`) -> `lighthouse_avg = 98.0`.
  - Temporary Lighthouse JSONs are cleaned up after parsing; parsed scores are stored in the team report JSON/HTML under `scratch/live_final_out/run1/teams/TEAM001_lost_and_found_report.{json,html}`.

---

## 3. Live End-to-End Evaluation (`TEAM001_lost_and_found`)

- **Elapsed Time:** `122.53s` (sequential single-team execution)
- **Overall Status:** `success` (`eligible_for_ranking: true`)
- **Stage Statuses:**
  - `repo_analysis`: `success` (README avg `7.2/10` -> `28.8/40`, project structure `8.0/20`)
  - `website`: `success` (`4/4` checks passed, desktop + mobile loaded, `0` JS errors)
  - `ui`: `success`
  - `lighthouse`: `success` (mobile Accessibility `100`, Best Practices `96`)
  - `topic`: `success` (`5/5` features found)
  - `visual`: `success` (`42/50` -> `8.4/10`)
  - `ai_judge`: `success` (3 sequential runs completed)
  - `security`: `success` (`40.0/40`)
  - `plagiarism`: `unavailable` (Dolos not installed; 1-team batch; no penalty invented)
- **Official Easy Score Breakdown:**
  - Design & Approach: `21.65 / 25.0`
  - Functionality: `40.0 / 40.0`
  - Topic-Specific: `15.0 / 15.0`
  - Innovation: `5.0 / 10.0`
  - Code & README: `7.68 / 10.0`
  - **Total App Score:** `89.33 / 100`
  - **Unspent Points Bonus:** `+2` (`unspent_points=10`)
  - **Final Score:** `91.33`
- **Artifacts Generated:**
  - Team JSON & HTML reports (`TEAM001_lost_and_found_report.{json,html}`)
  - Leaderboard HTML & CSV (`leaderboard.{html,csv}`)
- **Checkpoint Recovery:** Deliberate shutdown interruption produced `overall_status=paused`; resuming preserved completed stages and finished with `overall_status=success`, `eligible_for_ranking=true`.

---

## 4. Judging-Quality Review (`qwen3-vl:4b-instruct`)

- **3-Run Reproducibility:**
  - Run 1: `understanding_feasibility=8`, `ui_look=7`, `innovation=5` (`confidence=high`)
  - Run 2: `understanding_feasibility=8`, `ui_look=7`, `innovation=5` (`confidence=high`)
  - Run 3: `understanding_feasibility=8`, `ui_look=7`, `innovation=5` (`confidence=high`)
  - Spread: `0` on all 3 dimensions; medians: `8.0`, `7.0`, `5.0`.
- **Evidence & Official Rules:**
  - Cited `README.md`, `src/app.js`, and `Visual design total_score: 42/50` in `evidence_references`.
  - Properly avoided inflating `innovation` (`5/10` for a standard CRUD form/listing app).
  - Preserved all official Easy/Hard formulas and `incomplete` handling when runs fail.
- **Quality Observation (Technical Verification vs. Judging Accuracy):**
  - While numeric scores and reproducibility were strong, `qwen3-vl:4b-instruct` listed overlapping items in both `verified_features` (e.g., keyword search/filtering, item detail view) and `missing_implementations` (e.g., full search/category filtering as described in README), while returning `contradictions=[]` and `needs_human_review=false`.
  - Therefore, technical pipeline verification does **not** replace human organizer spot-checking of top/borderline teams using the Organizer Dashboard.

---

## 5. Laptop Resource Measurements & Calibration

- **Hardware Calibration Finding:** During the first live run, loading `qwen3-vl:4b-instruct` into the RTX 4050 (6141 MiB VRAM) used ~5,174 MiB total VRAM (including desktop DWM), leaving `747 MiB` free VRAM. The initial `min_free_vram_mb=800.0` threshold triggered a safe resource-pressure pause and checkpoint save. `min_free_vram_mb` was calibrated to `350.0 MB` in `tools/resource_manager.py` and `competition_config.json` to match measured RTX 4050 headroom while `qwen3-vl:4b-instruct` is resident.
- **Measured Usage (Before vs. After Live Evaluation):**
  - CPU: `18.3%` -> `42.2%`
  - RAM: `49.4%` (`12,274.3 MB` avail) -> `52.2%` (`11,592.9 MB` avail; `-681.4 MB` delta)
  - GPU VRAM: `5,422.1 MB` used (`718.9 MB` free) -> `5,607.2 MB` used (`533.8 MB` free)
  - Disk Free: `62.94 GB` -> `62.90 GB`
  - Leftover Playwright/Headless Chromium Processes: `0`

---

## 6. Limitations & Final Recommendation

- **Limitations:**
  1. Dolos (`@dodona/dolos`) is not installed; cross-team AST plagiarism detection remains `unavailable` until installed.
  2. `qwen3-vl:4b-instruct` (4B) can occasionally overlap `verified_features` and `missing_implementations` without flagging `contradictions`, so organizers should spot-check top/contested submissions via the Dashboard.
  3. Untrusted student websites should only be evaluated in `isolated_public` mode inside a network-isolated container/VM.
- **Final Verdict:** **READY FOR CONTROLLED COMPETITION PILOT**
