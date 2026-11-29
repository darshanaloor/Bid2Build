# Bid2Build AI — Test Report

**Date:** 2026-11-29  
**Platform:** Windows 11, Python 3.13.7, `pytest 9.1.1`  
**Hardware Observed:**
- GPU: NVIDIA GeForce RTX 4050 Laptop GPU (6141 MiB total VRAM, 4788 MiB free at baseline)
- CPU: 16 logical cores (AMD Ryzen 7 7435HS)
- RAM: 25.44 GB physical detected (`psutil`), 13.49 GB available at baseline (47.0% used)
- Disk: 77.76 GB free / 263.46 GB total

---

## Test Execution Summary

Command:
```powershell
pytest --ignore=tests/test_pipeline_regressions.py --ignore=tests/test_visual_evaluator.py -v
```

Result: **53 passed in 26.62s**

| Test Suite | Passed | Notes |
|---|---|---|
| `tests/test_ai_judge_unit.py` | 6/6 | Prompt sandboxing, JSON extraction, score validation |
| `tests/test_batch_runner.py` | 12/12 | Sequential batch, checkpoints, stale invalidation, error isolation |
| `tests/test_lighthouse_mobile.py` | 6/6 | Mobile-only Accessibility & Best Practices formula enforcement |
| `tests/test_phase1_infrastructure.py` | 5/5 | Resource thresholds, checkpoints, queue recovery, timeouts, cleanup |
| `tests/test_phase2_ai_judge.py` | 3/3 | Problem/rubric prompt, 3-run median, contradiction & review flags |
| `tests/test_phase3_evaluators.py` | 4/4 | Code quality metrics, dependency hygiene, SSRF blocking, multi-topic |
| `tests/test_phase4_and_phase6_suite.py` | 5/5 | Competition config, deadlines, ZIP slip traversal, secrets, 5-team sequential run & retry |
| `tests/test_phase5_dashboard_and_scoring.py` | 3/3 | Easy/Hard formulas, >100 bonus, reports, human review, dashboard auth |
| `tests/test_plagiarism_evaluator.py` | 8/8 | Dolos exclusions, configurable thresholds, unavailable handling |
| `tests/test_score_integrator.py` | 1/1 | Incomplete stages never invent scores |

### Skipped / Not Run Due to Missing Host Packages
- `tests/test_pipeline_regressions.py`: Requires `playwright` Python package + Chromium binary installed.
- `tests/test_visual_evaluator.py`: Requires `ollama` Python package (`ResponseError` import at test top-level).
- Live Ollama (`qwen3-vl:4b-instruct`), `lighthouse`, `gitleaks`, `semgrep`, and `@dodona/dolos` CLI integrations were tested with mocks because those external binaries are not currently installed on `PATH`.
