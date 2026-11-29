# Bid2Build AI — Laptop Resource Policy

**Target Hardware:** Windows 11, AMD Ryzen 7 7435HS, 16 GB RAM target constraint, NVIDIA GeForce RTX 4050 Laptop GPU (6141 MiB VRAM), SSD, `qwen3-vl:4b-instruct` via Ollama.

---

## 1. Execution Guarantees
- **One team evaluation at a time:** `batch_runner.py` and `EvaluationQueue` process submissions strictly sequentially.
- **One browser evaluation at a time:** `ExecutionController` holds a single execution lock across Playwright, UI, Lighthouse, and Topic stages.
- **One AI inference at a time:** Visual evaluation and 3-run AI judging never run concurrently with each other or with browser stages.
- **No parallel model loading:** Only `qwen3-vl:4b-instruct` is used with `num_ctx=6144` and `temperature=0`.
- **No unrelated process termination:** `CleanupManager` only closes Playwright browser instances it owns and removes explicitly registered temporary paths.

## 2. Default Resource Thresholds (`tools/resource_manager.py`)

| Resource | Default Threshold | Action When Exceeded |
|---|---|---|
| System RAM usage | `max_ram_percent = 85.0%` | Pause before heavy stage; poll up to `max_wait_s` |
| Available RAM | `min_available_ram_mb = 2048.0 MB` | Pause before heavy stage |
| CPU usage | `max_cpu_percent = 90.0%` | Pause before heavy stage |
| NVIDIA GPU utilization | `max_gpu_util_percent = 92.0%` | Pause before AI/GPU stage (`require_gpu=True`) |
| Free dedicated VRAM | `min_free_vram_mb = 800.0 MB` | Pause before AI/GPU stage (`require_gpu=True`) |
| Free SSD space | `min_free_disk_gb = 2.0 GB` | Pause before heavy stage |

If pressure persists past `max_wait_s` (default `60s`), `ExecutionController` returns `paused_resource_pressure`, `batch_runner.py` saves the checkpoint atomically, and `EvaluationQueue` marks the team `paused` for clean resume.

## 3. Repository, Archive & Screenshot Limits
- GitHub ZIP download cap: **25 MB** (`tools/repository_downloader.py`)
- Extracted file count cap: **5,000 files**, extracted size cap: **100 MB**
- Source inspection cap: **20 files**, **100 KB/file**, **50,000 chars total** (`tools/code_inspector.py`)
- Browser page timeout: **30s**; Lighthouse timeout: **120s**
- Protected directories (`reports/`, `input/`, `sample_repos/`, `topic_configs/`, `tests/`, `tools/`) are never deleted by `CleanupManager`.
