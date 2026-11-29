import ast
import json
import re
from pathlib import Path


SOURCE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".html", ".css", ".java", ".c", ".cpp",
    ".h", ".hpp", ".php", ".go", ".rs",
    ".sql", ".vue", ".svelte"
}

IGNORED_DIRECTORIES = {
    ".git", ".venv", "venv", "__pycache__",
    "node_modules", "dist", "build",
    ".next", "coverage"
}

MAX_FILES = 20
MAX_FILE_SIZE = 100_000
MAX_TOTAL_CHARS = 50_000


def inspect_source_code(repo_path: str) -> str:
    """
    Read selected source files without executing student code.
    """

    root = Path(repo_path).resolve()

    if not root.exists() or not root.is_dir():
        return json.dumps({
            "status": "error",
            "message": "Repository folder does not exist."
        }, indent=2)

    results = {
        "status": "success",
        "project_path": str(root),
        "files_inspected": [],
        "files_skipped": [],
        "total_files_inspected": 0,
        "source_code": [],
        "errors": []
    }

    total_chars = 0

    for file_path in sorted(root.rglob("*")):

        if not file_path.is_file():
            continue

        # Skip generated, dependency and version-control folders
        if any(part in IGNORED_DIRECTORIES for part in file_path.parts):
            continue

        if file_path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue

        if len(results["files_inspected"]) >= MAX_FILES:
            results["files_skipped"].append(
                "Maximum file inspection limit reached."
            )
            break

        try:
            resolved_path = file_path.resolve()

            # Do not follow files outside the repository
            if not resolved_path.is_relative_to(root):
                results["files_skipped"].append(
                    str(file_path.relative_to(root))
                )
                continue

            if file_path.stat().st_size > MAX_FILE_SIZE:
                results["files_skipped"].append(
                    str(file_path.relative_to(root))
                )
                continue

            content = file_path.read_text(
                encoding="utf-8",
                errors="replace"
            )

            remaining = MAX_TOTAL_CHARS - total_chars

            if remaining <= 0:
                results["files_skipped"].append(
                    "Maximum total source text limit reached."
                )
                break

            truncated = len(content) > remaining
            content = content[:remaining]

            relative_path = str(file_path.relative_to(root))

            results["files_inspected"].append(relative_path)

            results["source_code"].append({
                "file": relative_path,
                "content": content,
                "truncated": truncated
            })

            total_chars += len(content)

            if truncated:
                results["files_skipped"].append(
                    "Remaining source text truncated at total limit."
                )
                break

        except OSError as error:
            results["errors"].append(
                f"{file_path.name}: {error}"
            )

    results["total_files_inspected"] = len(
        results["files_inspected"]
    )

    results["total_characters_read"] = total_chars
    results["quality_metrics"] = _compute_quality_metrics(results["source_code"])

    return json.dumps(results, indent=2)


def _compute_quality_metrics(source_items: list[dict]) -> dict:
    """
    Compute static maintainability, duplication, error-handling, and
    frontend/backend integration metrics without executing student code.
    """
    seen_lines: dict[str, int] = {}
    duplicate_lines = 0
    total_non_empty_lines = 0
    error_handling_blocks = 0
    bare_except_count = 0
    frontend_api_calls = 0
    backend_route_defs = 0
    unused_python_imports: list[str] = []

    for item in source_items:
        filename = item.get("file", "")
        content = item.get("content", "")
        if not content:
            continue

        for raw_line in content.splitlines():
            stripped = raw_line.strip()
            if not stripped or stripped.startswith(("#", "//", "/*", "*")):
                continue
            total_non_empty_lines += 1
            if len(stripped) >= 24:
                seen_lines[stripped] = seen_lines.get(stripped, 0) + 1
                if seen_lines[stripped] > 1:
                    duplicate_lines += 1

        error_handling_blocks += len(re.findall(r"\b(try\s*:|try\s*\{|\.catch\s*\()", content))
        bare_except_count += len(re.findall(r"^\s*except\s*:\s*$", content, flags=re.MULTILINE))
        frontend_api_calls += len(re.findall(r"\b(fetch\s*\(|axios\b|XMLHttpRequest|/api/)", content))
        backend_route_defs += len(
            re.findall(r"(@app\.(?:route|get|post|put|delete)|@(?:router|bp)\.|app\.(?:get|post|put|delete)\s*\()", content)
        )

        if filename.endswith(".py"):
            try:
                tree = ast.parse(content)
                imported: set[str] = set()
                used_names: set[str] = set()
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            imported.add(alias.asname or alias.name.split(".")[0])
                    elif isinstance(node, ast.ImportFrom):
                        for alias in node.names:
                            if alias.name != "*":
                                imported.add(alias.asname or alias.name)
                    elif isinstance(node, ast.Name):
                        used_names.add(node.id)
                for imp in sorted(imported - used_names):
                    unused_python_imports.append(f"{filename}:{imp}")
            except SyntaxError:
                pass

    duplication_ratio = (
        round(duplicate_lines / total_non_empty_lines, 3)
        if total_non_empty_lines > 0
        else 0.0
    )

    return {
        "total_non_empty_lines": total_non_empty_lines,
        "duplicate_lines": duplicate_lines,
        "duplication_ratio": duplication_ratio,
        "error_handling_blocks": error_handling_blocks,
        "bare_except_count": bare_except_count,
        "frontend_api_calls": frontend_api_calls,
        "backend_route_defs": backend_route_defs,
        "has_fe_be_integration_evidence": frontend_api_calls > 0 and backend_route_defs > 0,
        "unused_python_imports": unused_python_imports[:20],
    }
