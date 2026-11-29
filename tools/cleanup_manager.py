"""
tools/cleanup_manager.py

Controlled cleanup of temporary files and Playwright browser instances.
Never deletes original submissions, reports, or checkpoints.
"""

from __future__ import annotations

import gc
import logging
import shutil
import tempfile
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Directories whose contents may NEVER be deleted by cleanup_manager
PROTECTED_ROOT_NAMES = {
    "reports",
    "input",
    "sample_repos",
    "topic_configs",
    "tests",
    "tools",
    "test_website",
    "test_websites",
}


class CleanupManager:
    """Tracks temporary paths and browser resources for deterministic cleanup."""

    def __init__(self, allowed_temp_roots: list[Path] | None = None) -> None:
        system_tmp = Path(tempfile.gettempdir()).resolve()
        default_workspace_tmp = (Path("workspace") / "tmp").resolve()
        self.allowed_temp_roots = [
            Path(p).resolve() for p in (allowed_temp_roots or [system_tmp, default_workspace_tmp])
        ]
        self._registered_paths: list[Path] = []
        self._active_browsers: list[Any] = []

    def is_safe_temp_path(self, path: Path) -> bool:
        """Verify that a path is explicitly inside an allowed temp root and not protected."""
        resolved = path.resolve()
        if any(part.lower() in PROTECTED_ROOT_NAMES for part in resolved.parts):
            # Allow only if it is explicitly under an allowed temp root (e.g. system temp)
            if not any(resolved.is_relative_to(root) for root in self.allowed_temp_roots):
                return False
        return any(resolved.is_relative_to(root) and resolved != root for root in self.allowed_temp_roots)

    def register_temp_path(self, path: str | Path) -> bool:
        """Register an explicitly temporary file or directory for later cleanup."""
        p = Path(path).resolve()
        if not self.is_safe_temp_path(p):
            logger.warning("Refused to register non-temp path for cleanup: %s", p)
            return False
        if p not in self._registered_paths:
            self._registered_paths.append(p)
        return True

    def register_browser(self, browser: Any) -> None:
        """Track an active Playwright browser instance."""
        if browser is not None and browser not in self._active_browsers:
            self._active_browsers.append(browser)

    def close_browser(self, browser: Any) -> None:
        """Close a browser safely and remove it from active tracking."""
        if browser is None:
            return
        try:
            browser.close()
        except Exception as exc:
            logger.debug("Browser close warning: %s", exc)
        finally:
            if browser in self._active_browsers:
                self._active_browsers.remove(browser)

    def close_all_browsers(self) -> int:
        """Close all tracked browser instances."""
        closed = 0
        for browser in list(self._active_browsers):
            self.close_browser(browser)
            closed += 1
        return closed

    def cleanup_temp_paths(self) -> dict[str, Any]:
        """Remove registered temporary files/directories safely."""
        removed: list[str] = []
        skipped: list[str] = []

        for path in list(self._registered_paths):
            if not self.is_safe_temp_path(path):
                skipped.append(str(path))
                continue
            try:
                if path.is_dir():
                    shutil.rmtree(path, ignore_errors=False)
                    removed.append(str(path))
                elif path.is_file():
                    path.unlink()
                    removed.append(str(path))
            except OSError as exc:
                logger.warning("Could not remove temp path %s: %s", path, exc)
                skipped.append(str(path))
            finally:
                if path in self._registered_paths:
                    self._registered_paths.remove(path)

        gc.collect()
        return {"removed": removed, "skipped": skipped}

    def release_all(self) -> dict[str, Any]:
        """Close all tracked browsers and clean up registered temp paths."""
        closed = self.close_all_browsers()
        temp_res = self.cleanup_temp_paths()
        return {
            "browsers_closed": closed,
            **temp_res,
        }
