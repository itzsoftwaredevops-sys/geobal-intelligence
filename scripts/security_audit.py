"""Automated OWASP static security scanner for GEOBAL Python and TypeScript sources."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SKIP_PARTS = {".venv", "node_modules", ".next", "__pycache__", ".git", "dist", "coverage"}

PYTHON_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("PY_EVAL", re.compile(r"(?<![.\w])(?<!def )eval\s*\(")),
    ("PY_EXEC", re.compile(r"(?<![.\w])(?<!def )exec\s*\(")),
    ("PY_SHELL_TRUE", re.compile(r"shell\s*=\s*True")),
    ("PY_SUBPROCESS_POPEN", re.compile(r"subprocess\.Popen\s*\(")),
    ("PY_PICKLE_LOADS", re.compile(r"pickle\.loads?\s*\(")),
    ("PY_YAML_UNSAFE_LOAD", re.compile(r"yaml\.load\s*\(")),
    (
        "PY_PIL_IMAGEMATH",
        re.compile(
            r"(?:from\s+PIL\s+import\b.*\bImageMath\b|\bimport\s+PIL\.ImageMath\b|\bImageMath\s*\.\s*\w+)"
        ),
    ),
    ("SECRET_AWS_KEY", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("SECRET_RSA_KEY", re.compile(r"BEGIN RSA PRIVATE KEY")),
]

TS_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("TS_DANGEROUS_HTML", re.compile(r"dangerouslySetInnerHTML")),
    ("TS_INNER_HTML", re.compile(r"\.innerHTML\s*=")),
    ("TS_EVAL", re.compile(r"\beval\s*\(")),
    ("TS_NEW_FUNCTION", re.compile(r"\bnew\s+Function\s*\(")),
    ("SECRET_AWS_KEY", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("SECRET_RSA_KEY", re.compile(r"BEGIN RSA PRIVATE KEY")),
]

# Test files legitimately use dummy AKIAEXAMPLE strings (not 16 random chars) or fixtures.
TEST_ONLY_ALLOW = {"test_storage_and_worker.py", "security_audit.py"}


def _should_skip(path: Path) -> bool:
    return any(part in SKIP_PARTS for part in path.parts)


def scan_repository(root: Path = REPO_ROOT) -> tuple[int, list[str]]:
    scanned = 0
    findings: list[str] = []

    for base in ("services", "ml", "scripts"):
        target = root / base
        if not target.exists():
            continue
        for py_file in target.rglob("*.py"):
            if _should_skip(py_file) or py_file.name in TEST_ONLY_ALLOW:
                continue
            scanned += 1
            text = py_file.read_text(encoding="utf-8", errors="ignore")
            for idx, line in enumerate(text.splitlines(), start=1):
                for rule_id, pat in PYTHON_RULES:
                    if pat.search(line):
                        rel = py_file.relative_to(root)
                        findings.append(f"[{rule_id}] {rel}:{idx}: {line.strip()[:120]}")

    for base in ("packages", "apps"):
        target = root / base
        if not target.exists():
            continue
        for ext in ("*.ts", "*.tsx", "*.js", "*.mjs"):
            for ts_file in target.rglob(ext):
                if _should_skip(ts_file):
                    continue
                scanned += 1
                text = ts_file.read_text(encoding="utf-8", errors="ignore")
                for idx, line in enumerate(text.splitlines(), start=1):
                    for rule_id, pat in TS_RULES:
                        if pat.search(line):
                            rel = ts_file.relative_to(root)
                            findings.append(f"[{rule_id}] {rel}:{idx}: {line.strip()[:120]}")

    docker_dir = root / "infrastructure" / "docker"
    if docker_dir.exists():
        if not (root / ".dockerignore").exists():
            findings.append("[DOCKER_MISSING_DOCKERIGNORE] .dockerignore not found at repo root")
        for df in sorted(docker_dir.glob("*.Dockerfile")):
            scanned += 1
            text = df.read_text(encoding="utf-8", errors="ignore")
            rel = df.relative_to(root)
            has_user = False
            has_healthcheck = False
            for idx, line in enumerate(text.splitlines(), start=1):
                stripped = line.strip()
                if stripped.upper().startswith("FROM ") and ":latest" in stripped.lower():
                    findings.append(f"[DOCKER_LATEST_TAG] {rel}:{idx}: {stripped[:120]}")
                if stripped.upper().startswith("USER "):
                    user_val = stripped.split(None, 1)[1].strip()
                    if user_val in {"root", "0", "0:0"}:
                        findings.append(f"[DOCKER_ROOT_USER] {rel}:{idx}: {stripped[:120]}")
                    else:
                        has_user = True
                if stripped.upper().startswith("HEALTHCHECK "):
                    has_healthcheck = True
            if not has_user:
                findings.append(f"[DOCKER_MISSING_USER] {rel}: missing non-root USER instruction")
            if not has_healthcheck:
                findings.append(
                    f"[DOCKER_MISSING_HEALTHCHECK] {rel}: missing HEALTHCHECK instruction"
                )

    return scanned, findings


def main() -> int:
    scanned, findings = scan_repository(REPO_ROOT)
    print(f"SECURITY_AUDIT_SCANNED_FILES={scanned} FINDINGS={len(findings)}")
    for item in findings:
        print(item)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
