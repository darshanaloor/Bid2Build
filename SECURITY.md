# Bid2Build AI — Security Architecture & Controls

## 1. Untrusted Submission Handling
- **Zero Code Execution:** Student repositories are never executed (`npm start`, `python app.py`, `pip install`, etc. are never run on the host). All repository, code quality, security, and Dolos plagiarism analyses are strictly static.
- **Prompt Injection Defence:** All student-supplied text (README, source summaries, code excerpts) is wrapped inside `<UNTRUSTED_CONTENT>` tags in `tools/ai_judge.py` and `tools/readme_evaluator.py`, with explicit system rules to ignore embedded instructions.
- **Archive & Path Traversal Protection (`tools/repository_downloader.py`):**
  - Enforces GitHub-only URL pattern (`https://github.com/<owner>/<repo>`).
  - Caps ZIP download at **25 MB**, file count at **5,000**, and extracted size at **100 MB**.
  - Validates every ZIP member with `target.resolve().is_relative_to(destination)` before writing.

## 2. Website & Browser Isolation (`tools/url_safety.py`)
- **Development Mode (`BID2BUILD_URL_MODE=localhost_only`, default):** Only `http`/`https` URLs on `localhost` or `127.0.0.1` without embedded credentials are permitted.
- **Public URL Mode (`BID2BUILD_URL_MODE=isolated_public`):**
  - Blocks loopback (`127.0.0.0/8`, `::1`), RFC1918 private networks (`10/8`, `172.16/12`, `192.168/16`), link-local/cloud metadata (`169.254.169.254`, `metadata.google.internal`), and DNS resolutions to those ranges.
  - Installs a Playwright route interceptor (`install_browser_isolation`) and disables downloads (`accept_downloads=False`) in browser contexts.
  - Note: For untrusted public student websites in production, run Bid2Build AI inside a network-isolated container/VM with egress firewall rules blocking RFC1918 and cloud metadata IPs.

## 3. Static Security Scanning (`tools/security_evaluator.py`)
- Scans for hardcoded secrets (AWS, GitHub PAT, Google API, Stripe, private keys, passwords), dangerous functions (`eval`, `exec`, `os.system`, `subprocess(..., shell=True)`, `pickle.load`), committed sensitive files (`.env`, `.pem`, `.key`, `id_rsa`, `credentials.json`), and dependency hygiene issues (`requirements.txt`, `package.json`).
- Supports optional `gitleaks` and `semgrep` when installed on `PATH`.

## 4. Organizer Dashboard Access Control (`tools/dashboard.py`)
- Binds to `127.0.0.1` only.
- Mutating actions (human review approval, score override, re-evaluation request) require a configured `BID2BUILD_ORGANIZER_TOKEN` (or auto-generated session token printed on startup) and record an immutable audit trail.
