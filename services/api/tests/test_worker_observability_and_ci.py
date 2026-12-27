"""Deterministic tests for Phase 22 Track A worker observability metrics & CI Node 24."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import BackgroundJob, InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.core.observability import MetricsRegistry
from app.worker import TaskRegistry, WorkerRunner
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

REPO_ROOT = Path(__file__).resolve().parents[3]
CI_YML = REPO_ROOT / ".github" / "workflows" / "ci.yml"

SUPPLY_CHAIN_JOB_ID = "supply-chain-security"
UNWAIVED_AUDIT_STEP_NAME = "Python dependency audit (advisory, unwaived \u2014 all 4 lockfiles)"
FILTERED_AUDIT_STEP_NAME = "Python dependency audit (required gate \u2014 all 4 lockfiles)"
EXPECTED_LOCKFILES: tuple[str, ...] = (
    "services/api/requirements.lock",
    "services/cropvision/requirements.lock",
    "infrastructure/docker/requirements-geo.lock",
    "ml/requirements-train.lock",
)
EXPECTED_SCANNER_CMD = (
    'python -m pip_audit -r "$lockfile" --require-hashes --disable-pip --format columns'
)
_AUDIT_RESULT_RE = re.compile(
    r"^AUDIT_RESULT lockfile=(\S+) status=(\S+) audit_exit_code=(\S+)$"
)
_AUDIT_SUMMARY_RE = re.compile(
    r"^AUDIT_SUMMARY expected=(\d+) visited=(\d+) attempted=(\d+) "
    r"zero_exit=(\d+) nonzero_exit=(\d+) incomplete=(\d+) aggregate_exit_code=(\d+)$"
)


def test_worker_observability_metrics_lifecycle_and_low_cardinality() -> None:
    queue = InMemoryTaskQueue()
    metrics = MetricsRegistry()
    reg = TaskRegistry()
    reg.register("system.ping", lambda _p: {"pong": True})

    def _always_fail(_p: dict[str, object]) -> dict[str, object]:
        raise RuntimeError("transient_error")

    reg.register("job.fail_once", _always_fail)
    runner = WorkerRunner(queue, reg, metrics=metrics, visibility_timeout_seconds=1)

    # Idle worker still refreshes heartbeat and reports zero depths
    t_idle = time.time()
    runner.refresh_observability(now_ts=t_idle)
    idle_prom = metrics.render_prometheus_text()
    assert f"geobal_worker_heartbeat_timestamp_seconds {t_idle:.3f}" in idle_prom
    assert "geobal_worker_queue_depth 0" in idle_prom
    assert "geobal_worker_oldest_queued_job_age_seconds 0.000" in idle_prom
    assert "geobal_worker_active_processing 0" in idle_prom
    assert "geobal_worker_dlq_depth 0" in idle_prom

    # Oldest queued age reflects enqueued_at timestamp of head job
    old_job = BackgroundJob(
        task_name="system.ping",
        payload={"user_id": "pii-user-123", "email": "farmer@example.invalid"},
        enqueued_at=datetime.now(UTC) - timedelta(seconds=120),
    )
    queue.enqueue(old_job)
    age = queue.oldest_queued_age_seconds()
    assert 115.0 <= age <= 130.0
    assert runner.process_one() is True

    # Retry + DLQ failure accounting
    fail_job = BackgroundJob(task_name="job.fail_once", max_attempts=2)
    queue.enqueue(fail_job)
    assert runner.process_one() is True  # attempt 1 -> retry
    assert runner.process_one() is True  # attempt 2 -> DLQ

    # Unknown task -> DLQ with UNKNOWN_TASK reason
    queue.enqueue(BackgroundJob(task_name="unknown.task", max_attempts=1))
    assert runner.process_one() is True

    # Abandoned recovery counter
    metrics.record_worker_recovery(2)

    prom = metrics.render_prometheus_text()
    assert 'geobal_worker_jobs_total{task_name="system.ping",outcome="completed"} 1' in prom
    assert 'geobal_worker_job_failures_total{task_name="job.fail_once",reason="RETRY"} 1' in prom
    assert (
        'geobal_worker_job_failures_total{task_name="job.fail_once",'
        'reason="MAX_RETRIES_EXCEEDED"} 1' in prom
    )
    assert (
        'geobal_worker_job_failures_total{task_name="unknown.task",reason="UNKNOWN_TASK"} 1'
        in prom
    )
    assert "geobal_worker_dlq_depth 2" in prom
    assert "geobal_worker_recoveries_total 2" in prom
    assert 'geobal_worker_job_duration_seconds_count{task_name="system.ping"} 1' in prom

    # Zero PII, payloads, or high-cardinality IDs in rendered metrics
    for forbidden in ("pii-user-123", "farmer@example.invalid", old_job.id, fail_job.id):
        assert forbidden not in prom


def test_metrics_endpoint_refreshes_queue_gauges_and_idle_worker_keeps_api_ready(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str
) -> None:
    queue = InMemoryTaskQueue()
    queue.enqueue(
        BackgroundJob(
            task_name="system.ping",
            payload={"secret_token": "do-not-expose"},
            enqueued_at=datetime.now(UTC) - timedelta(seconds=45),
        )
    )
    queue.send_to_dlq(BackgroundJob(task_name="system.ping"), "err")

    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://test",
    )
    from app.main import create_app

    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=LocalFilesystemStorageAdapter(tmp_path / "media", healthy=True),
        queue=queue,
    )
    with TestClient(app) as client:
        # API readiness stays 200 even though no worker is consuming the queue
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["status"] == "healthy"

        text = client.get("/metrics").text
        assert "geobal_worker_queue_depth 1" in text
        assert "geobal_worker_dlq_depth 1" in text
        assert "do-not-expose" not in text


def test_ci_workflow_node24_modernization_preserves_six_jobs_and_gates() -> None:
    ci_text = CI_YML.read_text(encoding="utf-8")

    # Deprecated Node 20 action pins removed
    for old_pin in (
        "actions/checkout@v4",
        "actions/setup-python@v5",
        "actions/setup-node@v4",
        "pnpm/action-setup@v4",
        "actions/upload-artifact@v4",
    ):
        assert old_pin not in ci_text

    # Verified Node 24 pins present
    for new_pin in (
        "actions/checkout@v7",
        "actions/setup-python@v7",
        "actions/setup-node@v7",
        "pnpm/action-setup@v6",
        "actions/upload-artifact@v7",
    ):
        assert new_pin in ci_text

    # All 6 independent required jobs preserved with zero continue-on-error masking on required jobs
    for job_key in (
        "  frontend:",
        "  backend-static-and-unit:",
        "  postgres-migrations:",
        "  backup-restore-drill:",
        "  redis-worker-reliability:",
        "  supply-chain-security:",
    ):
        assert job_key in ci_text
    assert "permissions:\n  contents: read" in ci_text
    assert "version: 12.30.1" in ci_text

    for job_name, next_name in (
        ("  frontend:", "  backend-static-and-unit:"),
        ("  backend-static-and-unit:", "  postgres-migrations:"),
        ("  postgres-migrations:", "  backup-restore-drill:"),
        ("  backup-restore-drill:", "  redis-worker-reliability:"),
        ("  redis-worker-reliability:", "  supply-chain-security:"),
    ):
        block = ci_text[ci_text.index(job_name) : ci_text.index(next_name)]
        assert "continue-on-error" not in block


# ---------------------------------------------------------------------------
# Phase 24A.2.4 (SC-01): Unwaived Supply-Chain Audit Coverage & Preservation
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExtractedWorkflowStep:
    job_id: str
    step_name: str
    continue_on_error: bool | None
    run_body: str


@dataclass(frozen=True)
class AuditResultEntry:
    lockfile: str
    status: str
    audit_exit_code: str


@dataclass(frozen=True)
class AuditSummary:
    expected: int
    visited: int
    attempted: int
    zero_exit: int
    nonzero_exit: int
    incomplete: int
    aggregate_exit_code: int


@dataclass(frozen=True)
class HarnessExecution:
    returncode: int
    stdout: str
    stderr: str
    begins: tuple[str, ...]
    results: tuple[AuditResultEntry, ...]
    summary: AuditSummary
    invocations: tuple[tuple[str, ...], ...]
    unreadable_mode: str | None = None


def _extract_workflow_step_run(
    ci_text: str, job_id: str, step_name: str
) -> ExtractedWorkflowStep:
    """Narrowly scoped, fail-closed YAML step extractor (not a full YAML parser)."""
    lines = ci_text.splitlines()
    jobs_indices = [i for i, line in enumerate(lines) if line == "jobs:"]
    assert len(jobs_indices) == 1, f"Expected unique 'jobs:' key, found {len(jobs_indices)}"
    jobs_start = jobs_indices[0] + 1

    # Locate unique job block at 2-space indentation under jobs:.
    job_header = f"  {job_id}:"
    job_matches = [
        i for i in range(jobs_start, len(lines)) if lines[i] == job_header
    ]
    assert len(job_matches) == 1, f"Expected unique job '{job_id}', found {len(job_matches)}"
    job_start = job_matches[0] + 1
    job_end = len(lines)
    for i in range(job_start, len(lines)):
        line = lines[i]
        if line and not line.startswith("    ") and line.startswith("  ") and line[2] != " ":
            job_end = i
            break
        if line and not line.startswith(" "):
            job_end = i
            break

    job_lines = lines[job_start:job_end]
    steps_indices = [i for i, line in enumerate(job_lines) if line == "    steps:"]
    assert len(steps_indices) == 1, (
        f"Expected unique 'steps:' in job '{job_id}', found {len(steps_indices)}"
    )

    # Split steps by 6-space list entry marker "      - ".
    step_blocks: list[list[str]] = []
    current: list[str] | None = None
    for line in job_lines[steps_indices[0] + 1 :]:
        if line.startswith("      - "):
            if current is not None:
                step_blocks.append(current)
            current = [line]
        elif current is not None:
            current.append(line)
    if current is not None:
        step_blocks.append(current)

    name_line = f"      - name: {step_name}"
    matching = [block for block in step_blocks if block[0] == name_line]
    assert len(matching) == 1, (
        f"Expected unique step '{step_name}' in job '{job_id}', found {len(matching)}"
    )
    step_lines = matching[0]

    continue_on_error: bool | None = None
    run_idx: int | None = None
    for idx, line in enumerate(step_lines[1:], start=1):
        if line.startswith("        continue-on-error:"):
            raw_val = line.split(":", 1)[1].strip()
            assert raw_val in {"true", "false"}, f"Unexpected continue-on-error: {raw_val!r}"
            continue_on_error = raw_val == "true"
        elif line == "        run: |":
            assert run_idx is None, "Multiple 'run: |' blocks found in step"
            run_idx = idx
            break
        elif line.startswith("        ") and not line.startswith("          "):
            raise AssertionError(f"Unexpected metadata line in step '{step_name}': {line!r}")

    assert run_idx is not None, f"Step '{step_name}' must use block scalar 'run: |'"

    # Collect body lines strictly at >=10 spaces (preserving blank lines inside block).
    body_lines: list[str] = []
    for line in step_lines[run_idx + 1 :]:
        if line == "":
            body_lines.append("")
        elif line.startswith("          "):
            body_lines.append(line[10:])
        elif line.lstrip().startswith("#"):
            # Comment belonging to the following sibling step at 6-space indentation.
            if not line.startswith("      #"):
                raise AssertionError(f"Unexpected comment indentation after run block: {line!r}")
            break
        else:
            raise AssertionError(f"Unexpected trailing line in step '{step_name}': {line!r}")

    # Trim trailing blank lines produced by sibling-step separators.
    while body_lines and body_lines[-1] == "":
        body_lines.pop()
    assert body_lines, f"Extracted run body for step '{step_name}' is empty"

    return ExtractedWorkflowStep(
        job_id=job_id,
        step_name=step_name,
        continue_on_error=continue_on_error,
        run_body="\n".join(body_lines) + "\n",
    )


def _is_compatible_bash(candidate: Path) -> bool:
    if not candidate.is_file():
        return False
    lower = str(candidate).lower()
    if os.name == "nt" and ("\\system32\\bash.exe" in lower or "\\windowsapps\\" in lower):
        return False
    proc = subprocess.run(  # noqa: S603
        [str(candidate), "--noprofile", "--norc", "-c", "printf OK"],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    return proc.returncode == 0 and proc.stdout == "OK"


def _resolve_bash_executable() -> Path:
    candidates: list[Path] = []
    if os.name == "nt":
        candidates.extend(
            [
                Path(r"C:\Program Files\Git\bin\bash.exe"),
                Path(r"C:\Program Files\Git\usr\bin\bash.exe"),
            ]
        )
        which_bash = shutil.which("bash")
        if which_bash:
            candidates.append(Path(which_bash))
    else:
        which_bash = shutil.which("bash")
        if which_bash:
            candidates.append(Path(which_bash))
        candidates.append(Path("/bin/bash"))

    for candidate in candidates:
        if _is_compatible_bash(candidate):
            return candidate
    raise AssertionError(
        "No compatible Bash executable found for SC-01 synthetic audit harness "
        f"(checked: {[str(c) for c in candidates]})"
    )


def _validate_extracted_script_for_interception(run_body: str) -> None:
    assert EXPECTED_SCANNER_CMD in run_body, "Expected exact scanner command missing"
    assert "--ignore-vuln" not in run_body, "Unwaived step must not contain --ignore-vuln"
    assert "set +e" not in run_body, "Unwaived step must not disable errexit with 'set +e'"
    assert "pip-audit" not in run_body, "Unexpected pip-audit binary form could bypass stub"
    assert "python3" not in run_body, "Unexpected python3 invocation could bypass stub"
    assert "command python" not in run_body, "Unexpected 'command python' could bypass stub"
    assert "/python" not in run_body, "Unexpected absolute python path could bypass stub"
    assert run_body.count("python ") == 1, "Expected exactly one python invocation site"

    positions = [run_body.index(lf) for lf in EXPECTED_LOCKFILES]
    assert positions == sorted(positions), "Lockfile order differs from verified baseline"
    for lf in EXPECTED_LOCKFILES:
        assert run_body.count(lf) == 1, f"Expected lockfile {lf} exactly once"


def _parse_audit_output(
    stdout: str,
) -> tuple[tuple[str, ...], tuple[AuditResultEntry, ...], AuditSummary]:
    begins: list[str] = []
    results: list[AuditResultEntry] = []
    summaries: list[AuditSummary] = []

    for line in stdout.splitlines():
        if line.startswith("AUDIT_BEGIN lockfile="):
            begins.append(line.split("=", 1)[1].strip())
            continue
        res_match = _AUDIT_RESULT_RE.match(line)
        if res_match:
            results.append(
                AuditResultEntry(
                    lockfile=res_match.group(1),
                    status=res_match.group(2),
                    audit_exit_code=res_match.group(3),
                )
            )
            continue
        sum_match = _AUDIT_SUMMARY_RE.match(line)
        if sum_match:
            summaries.append(
                AuditSummary(
                    expected=int(sum_match.group(1)),
                    visited=int(sum_match.group(2)),
                    attempted=int(sum_match.group(3)),
                    zero_exit=int(sum_match.group(4)),
                    nonzero_exit=int(sum_match.group(5)),
                    incomplete=int(sum_match.group(6)),
                    aggregate_exit_code=int(sum_match.group(7)),
                )
            )

    assert len(summaries) == 1, f"Expected exactly 1 AUDIT_SUMMARY line, got {len(summaries)}"
    return tuple(begins), tuple(results), summaries[0]


def _run_unwaived_audit_harness(
    tmp_path: Path,
    *,
    exit_codes: dict[str, int] | None = None,
    missing: set[str] | None = None,
    directories: set[str] | None = None,
    unreadable: str | None = None,
    stdout_markers: dict[str, str] | None = None,
    stderr_markers: dict[str, str] | None = None,
    bash_flags: tuple[str, ...] = ("-e", "-o", "pipefail"),
) -> HarnessExecution:
    step = _extract_workflow_step_run(
        CI_YML.read_text(encoding="utf-8"),
        SUPPLY_CHAIN_JOB_ID,
        UNWAIVED_AUDIT_STEP_NAME,
    )
    assert step.continue_on_error is True
    script_body = step.run_body
    _validate_extracted_script_for_interception(script_body)

    bash_exe = _resolve_bash_executable()
    work_dir = tmp_path / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    log_path = tmp_path / "invocations.log"

    missing_set = missing or set()
    dir_set = directories or set()
    codes = exit_codes or {}
    out_map = stdout_markers or {}
    err_map = stderr_markers or {}

    unreadable_mode: str | None = None
    unreadable_path: Path | None = None
    try:
        for lf in EXPECTED_LOCKFILES:
            target = work_dir / lf
            if lf in missing_set:
                continue
            if lf in dir_set:
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("# synthetic test lockfile\n", encoding="utf-8", newline="\n")
            if lf == unreadable:
                unreadable_path = target
                os.chmod(target, 0o000)

        sanitized_env: dict[str, str] = {
            "PATH": "/usr/bin:/bin",
            "HOME": tmp_path.as_posix(),
            "LC_ALL": "C",
        }
        if unreadable is not None and unreadable_path is not None:
            probe = subprocess.run(  # noqa: S603
                [
                    str(bash_exe),
                    "--noprofile",
                    "--norc",
                    "-c",
                    '[[ ! -r "$1" ]]',
                    "_",
                    unreadable,
                ],
                cwd=work_dir,
                env=sanitized_env,
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            if probe.returncode == 0:
                unreadable_mode = "REAL_OS_PERMISSION_DENIAL"
            else:
                orig_pred = 'if [[ ! -r "$lockfile" ]]; then'
                sim_pred = (
                    'if [[ ! -r "$lockfile" || '
                    '"$lockfile" == "${SYNTHETIC_UNREADABLE_LOCKFILE:-}" ]]; then'
                )
                assert script_body.count(orig_pred) == 1, (
                    "Expected unique readability predicate for simulation"
                )
                script_body = script_body.replace(orig_pred, sim_pred, 1)
                sanitized_env["SYNTHETIC_UNREADABLE_LOCKFILE"] = unreadable
                unreadable_mode = "SIMULATED_UNREADABLE_INPUT"

        # Build deterministic Bash function stub; never delegates to real Python.
        case_branches: list[str] = []
        for lf in EXPECTED_LOCKFILES:
            rc = codes.get(lf, 0)
            out_msg = out_map.get(lf, f"STUB_STDOUT:{lf}")
            err_msg = err_map.get(lf, f"STUB_STDERR:{lf}")
            case_branches.extend(
                [
                    f'    "{lf}")',
                    f"      printf '%s\\n' '{out_msg}'",
                    f"      printf '%s\\n' '{err_msg}' >&2",
                    f"      return {rc}",
                    "      ;;",
                ]
            )

        log_posix = log_path.as_posix()
        stub_header = "\n".join(
            [
                "python() {",
                '  if [[ "$#" -ne 8 ]] ||',
                '     [[ "$1" != "-m" ]] ||',
                '     [[ "$2" != "pip_audit" ]] ||',
                '     [[ "$3" != "-r" ]] ||',
                '     [[ "$5" != "--require-hashes" ]] ||',
                '     [[ "$6" != "--disable-pip" ]] ||',
                '     [[ "$7" != "--format" ]] ||',
                '     [[ "$8" != "columns" ]]; then',
                '    printf "UNEXPECTED_SCANNER_ARGS:%s\\n" "$*" >&2',
                "    return 99",
                "  fi",
                f'  printf \'%s\\t%s\\t%s\\t%s\\t%s\\t%s\\t%s\\t%s\\n\' '
                f'"$1" "$2" "$3" "$4" "$5" "$6" "$7" "$8" >> "{log_posix}"',
                '  case "$4" in',
                *case_branches,
                "    *)",
                '      printf "UNEXPECTED_LOCKFILE:%s\\n" "$4" >&2',
                "      return 98",
                "      ;;",
                "  esac",
                "}",
                "",
            ]
        )

        harness_path = tmp_path / "harness.sh"
        harness_path.write_text(
            stub_header + script_body, encoding="utf-8", newline="\n"
        )

        proc = subprocess.run(  # noqa: S603
            [str(bash_exe), "--noprofile", "--norc", *bash_flags, harness_path.as_posix()],
            cwd=work_dir,
            env=sanitized_env,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    finally:
        if unreadable_path is not None and unreadable_path.exists():
            os.chmod(unreadable_path, 0o644)

    invocations: list[tuple[str, ...]] = []
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            if line:
                invocations.append(tuple(line.split("\t")))

    begins, results, summary = _parse_audit_output(proc.stdout)
    return HarnessExecution(
        returncode=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
        begins=begins,
        results=results,
        summary=summary,
        invocations=tuple(invocations),
        unreadable_mode=unreadable_mode,
    )


def test_ci_unwaived_audit_step_structure_and_filtered_gate_preservation() -> None:
    ci_text = CI_YML.read_text(encoding="utf-8")
    unwaived = _extract_workflow_step_run(
        ci_text, SUPPLY_CHAIN_JOB_ID, UNWAIVED_AUDIT_STEP_NAME
    )
    filtered = _extract_workflow_step_run(
        ci_text, SUPPLY_CHAIN_JOB_ID, FILTERED_AUDIT_STEP_NAME
    )

    assert unwaived.continue_on_error is True
    assert filtered.continue_on_error is None
    _validate_extracted_script_for_interception(unwaived.run_body)

    expected_filtered_lines = [
        (
            "python -m pip_audit -r services/api/requirements.lock "
            "--require-hashes --disable-pip --ignore-vuln GHSA-rr9w-vmjp-9cg9 --format columns"
        ),
        (
            "python -m pip_audit -r services/cropvision/requirements.lock "
            "--require-hashes --disable-pip --ignore-vuln GHSA-rr9w-vmjp-9cg9 --format columns"
        ),
        (
            "python -m pip_audit -r infrastructure/docker/requirements-geo.lock "
            "--require-hashes --disable-pip --format columns"
        ),
        (
            "python -m pip_audit -r ml/requirements-train.lock "
            "--require-hashes --disable-pip --ignore-vuln GHSA-rr9w-vmjp-9cg9 --format columns"
        ),
    ]
    assert filtered.run_body.splitlines() == expected_filtered_lines


@pytest.mark.parametrize(
    ("scenario_id", "code_tuple", "expected_agg_rc"),
    [
        ("SC01-T01", (0, 0, 0, 0), 0),
        ("SC01-T02", (1, 0, 0, 0), 1),
        ("SC01-T03", (0, 2, 0, 0), 1),
        ("SC01-T04", (0, 0, 0, 1), 1),
        ("SC01-T05", (1, 0, 3, 0), 1),
        ("SC01-T06", (1, 1, 1, 1), 1),
    ],
)
def test_sc01_t01_to_t06_scanner_exit_matrix(
    tmp_path: Path,
    scenario_id: str,
    code_tuple: tuple[int, int, int, int],
    expected_agg_rc: int,
) -> None:
    exit_codes = dict(zip(EXPECTED_LOCKFILES, code_tuple, strict=True))
    res = _run_unwaived_audit_harness(tmp_path, exit_codes=exit_codes)

    assert res.begins == EXPECTED_LOCKFILES, scenario_id
    assert len(res.invocations) == 4, scenario_id
    assert tuple(inv[3] for inv in res.invocations) == EXPECTED_LOCKFILES, scenario_id
    assert res.returncode == expected_agg_rc, scenario_id

    expected_zero = sum(1 for c in code_tuple if c == 0)
    expected_nonzero = 4 - expected_zero
    assert res.summary == AuditSummary(
        expected=4,
        visited=4,
        attempted=4,
        zero_exit=expected_zero,
        nonzero_exit=expected_nonzero,
        incomplete=0,
        aggregate_exit_code=expected_agg_rc,
    ), scenario_id
    for lf, expected_code, entry in zip(
        EXPECTED_LOCKFILES, code_tuple, res.results, strict=True
    ):
        expected_status = "AUDIT_EXIT_ZERO" if expected_code == 0 else "AUDIT_EXIT_NONZERO"
        assert entry == AuditResultEntry(lf, expected_status, str(expected_code)), scenario_id


@pytest.mark.parametrize(
    ("scenario_id", "missing_set"),
    [
        ("SC01-T07", {"services/api/requirements.lock"}),
        ("SC01-T08", {"infrastructure/docker/requirements-geo.lock"}),
        ("SC01-T09", set(EXPECTED_LOCKFILES)),
    ],
)
def test_sc01_t07_to_t09_missing_lockfiles(
    tmp_path: Path, scenario_id: str, missing_set: set[str]
) -> None:
    res = _run_unwaived_audit_harness(tmp_path, missing=missing_set)

    expected_present = tuple(lf for lf in EXPECTED_LOCKFILES if lf not in missing_set)
    assert res.begins == EXPECTED_LOCKFILES, scenario_id
    assert tuple(inv[3] for inv in res.invocations) == expected_present, scenario_id
    assert res.returncode == 1, scenario_id
    assert res.summary == AuditSummary(
        expected=4,
        visited=4,
        attempted=len(expected_present),
        zero_exit=len(expected_present),
        nonzero_exit=0,
        incomplete=len(missing_set),
        aggregate_exit_code=1,
    ), scenario_id
    for lf, entry in zip(EXPECTED_LOCKFILES, res.results, strict=True):
        if lf in missing_set:
            assert entry == AuditResultEntry(lf, "MISSING_LOCKFILE", "NOT_RUN"), scenario_id
        else:
            assert entry == AuditResultEntry(lf, "AUDIT_EXIT_ZERO", "0"), scenario_id


def test_sc01_t10_unreadable_lockfile(tmp_path: Path) -> None:
    target = "services/cropvision/requirements.lock"
    res = _run_unwaived_audit_harness(tmp_path, unreadable=target)

    assert res.unreadable_mode in {"REAL_OS_PERMISSION_DENIAL", "SIMULATED_UNREADABLE_INPUT"}
    expected_invoked = tuple(lf for lf in EXPECTED_LOCKFILES if lf != target)
    assert res.begins == EXPECTED_LOCKFILES
    assert tuple(inv[3] for inv in res.invocations) == expected_invoked
    assert res.returncode == 1
    assert res.summary == AuditSummary(
        expected=4,
        visited=4,
        attempted=3,
        zero_exit=3,
        nonzero_exit=0,
        incomplete=1,
        aggregate_exit_code=1,
    )
    assert res.results[1] == AuditResultEntry(target, "UNREADABLE_LOCKFILE", "NOT_RUN")


def test_sc01_t11_invalid_lockfile_type_directory(tmp_path: Path) -> None:
    target = "infrastructure/docker/requirements-geo.lock"
    res = _run_unwaived_audit_harness(tmp_path, directories={target})

    expected_invoked = tuple(lf for lf in EXPECTED_LOCKFILES if lf != target)
    assert res.begins == EXPECTED_LOCKFILES
    assert tuple(inv[3] for inv in res.invocations) == expected_invoked
    assert res.returncode == 1
    assert res.summary == AuditSummary(
        expected=4,
        visited=4,
        attempted=3,
        zero_exit=3,
        nonzero_exit=0,
        incomplete=1,
        aggregate_exit_code=1,
    )
    assert res.results[2] == AuditResultEntry(target, "INVALID_LOCKFILE_TYPE", "NOT_RUN")


def test_sc01_t12_scanner_execution_failure_exit_127(tmp_path: Path) -> None:
    target = "services/cropvision/requirements.lock"
    res = _run_unwaived_audit_harness(tmp_path, exit_codes={target: 127})

    assert res.begins == EXPECTED_LOCKFILES
    assert len(res.invocations) == 4
    assert res.returncode == 1
    assert res.summary == AuditSummary(
        expected=4,
        visited=4,
        attempted=4,
        zero_exit=3,
        nonzero_exit=1,
        incomplete=0,
        aggregate_exit_code=1,
    )
    assert res.results[1] == AuditResultEntry(target, "AUDIT_EXIT_NONZERO", "127")


def test_sc01_t13_mixed_missing_input_and_scanner_failure(tmp_path: Path) -> None:
    missing_lf = "services/api/requirements.lock"
    failing_lf = "ml/requirements-train.lock"
    res = _run_unwaived_audit_harness(
        tmp_path, missing={missing_lf}, exit_codes={failing_lf: 5}
    )

    assert res.begins == EXPECTED_LOCKFILES
    assert tuple(inv[3] for inv in res.invocations) == EXPECTED_LOCKFILES[1:]
    assert res.returncode == 1
    assert res.summary == AuditSummary(
        expected=4,
        visited=4,
        attempted=3,
        zero_exit=2,
        nonzero_exit=1,
        incomplete=1,
        aggregate_exit_code=1,
    )
    assert res.results[0] == AuditResultEntry(missing_lf, "MISSING_LOCKFILE", "NOT_RUN")
    assert res.results[3] == AuditResultEntry(failing_lf, "AUDIT_EXIT_NONZERO", "5")


def test_sc01_t14_scanner_stdout_and_stderr_preserved(tmp_path: Path) -> None:
    out_markers = {lf: f"UNIQUE_OUT_{idx}" for idx, lf in enumerate(EXPECTED_LOCKFILES)}
    err_markers = {lf: f"UNIQUE_ERR_{idx}" for idx, lf in enumerate(EXPECTED_LOCKFILES)}
    res = _run_unwaived_audit_harness(
        tmp_path,
        exit_codes={"services/api/requirements.lock": 1},
        stdout_markers=out_markers,
        stderr_markers=err_markers,
    )

    assert res.returncode == 1
    for marker in out_markers.values():
        assert marker in res.stdout
    for marker in err_markers.values():
        assert marker in res.stderr


def test_sc01_t15_exact_scanner_arguments_preserved(tmp_path: Path) -> None:
    res = _run_unwaived_audit_harness(tmp_path)

    assert res.returncode == 0
    assert len(res.invocations) == 4
    for lf, inv in zip(EXPECTED_LOCKFILES, res.invocations, strict=True):
        assert inv == (
            "-m",
            "pip_audit",
            "-r",
            lf,
            "--require-hashes",
            "--disable-pip",
            "--format",
            "columns",
        )


def test_sc01_t16_deterministic_order_and_uniqueness(tmp_path: Path) -> None:
    res = _run_unwaived_audit_harness(tmp_path)

    invoked_lfiles = tuple(inv[3] for inv in res.invocations)
    assert res.begins == EXPECTED_LOCKFILES
    assert invoked_lfiles == EXPECTED_LOCKFILES
    assert len(set(invoked_lfiles)) == 4
    assert tuple(r.lockfile for r in res.results) == EXPECTED_LOCKFILES


def test_sc01_t17_aggregate_summary_matches_actual_outcomes(tmp_path: Path) -> None:
    res = _run_unwaived_audit_harness(
        tmp_path,
        missing={"services/cropvision/requirements.lock"},
        directories={"infrastructure/docker/requirements-geo.lock"},
        exit_codes={"services/api/requirements.lock": 4},
    )

    zero_results = sum(1 for r in res.results if r.status == "AUDIT_EXIT_ZERO")
    nonzero_results = sum(1 for r in res.results if r.status == "AUDIT_EXIT_NONZERO")
    incomplete_results = sum(1 for r in res.results if r.audit_exit_code == "NOT_RUN")

    assert res.summary.expected == 4
    assert res.summary.visited == len(res.results) == 4
    assert res.summary.attempted == len(res.invocations) == 2
    assert res.summary.zero_exit == zero_results == 1
    assert res.summary.nonzero_exit == nonzero_results == 1
    assert res.summary.incomplete == incomplete_results == 2
    assert res.summary.aggregate_exit_code == res.returncode == 1


def test_sc01_t18_bash_errexit_does_not_short_circuit(tmp_path: Path) -> None:
    res = _run_unwaived_audit_harness(
        tmp_path,
        exit_codes={
            "services/api/requirements.lock": 1,
            "services/cropvision/requirements.lock": 2,
            "infrastructure/docker/requirements-geo.lock": 0,
            "ml/requirements-train.lock": 0,
        },
        bash_flags=("-e", "-u", "-o", "pipefail"),
    )

    assert len(res.invocations) == 4
    assert tuple(inv[3] for inv in res.invocations) == EXPECTED_LOCKFILES
    assert res.returncode == 1
    assert res.summary == AuditSummary(
        expected=4,
        visited=4,
        attempted=4,
        zero_exit=2,
        nonzero_exit=2,
        incomplete=0,
        aggregate_exit_code=1,
    )


def test_ci_phase24f_live_redis_and_isolated_cropvision_gates() -> None:
    """Section 40: verify mandatory Phase 24F live CI steps preserve all security invariants."""
    ci_text = CI_YML.read_text(encoding="utf-8")

    # Exactly 6 jobs preserved under top-level jobs:
    jobs_section = ci_text[ci_text.index("\njobs:\n") + len("\njobs:\n") :]
    job_ids = re.findall(r"^  ([a-z0-9-]+):$", jobs_section, flags=re.MULTILINE)
    assert job_ids == [
        "frontend",
        "backend-static-and-unit",
        "postgres-migrations",
        "backup-restore-drill",
        "redis-worker-reliability",
        "supply-chain-security",
    ]
    assert "pull_request_target" not in ci_text
    assert ci_text.count("runs-on: ubuntu-latest") == 6
    assert ci_text.count("runs-on:") == 6
    assert "secrets." not in ci_text
    assert "permissions:\n  contents: read" in ci_text

    # Mandatory live Redis 7 inference quota step (no continue-on-error, fail-closed env flag)
    assert "Run live Redis 7 inference quota verification (LR-01 to LR-32)" in ci_text
    assert 'GEOBAL_REQUIRE_LIVE_REDIS: "1"' in ci_text
    assert "pytest -v -s tests/test_live_inference_rate_limiting.py" in ci_text
    redis_block = ci_text[
        ci_text.index("  redis-worker-reliability:") : ci_text.index("  supply-chain-security:")
    ]
    assert "continue-on-error" not in redis_block
    assert "tests/test_redis_worker_reliability.py" in redis_block

    # Mandatory isolated CropVision runtime step (no continue-on-error, reuses geobal-cropvision:ci)
    sc_block = ci_text[ci_text.index("  supply-chain-security:") :]
    cv_step_header = (
        "      - name: Verify isolated CropVision runtime (CV-R03 to CV-R10 & IRP-01 to IRP-12)"
    )
    assert cv_step_header in sc_block
    cv_start = sc_block.index(cv_step_header)
    next_step = sc_block.index("\n      - name:", cv_start + len(cv_step_header))
    cv_step_block = sc_block[cv_start:next_step]
    assert "continue-on-error" not in cv_step_block
    assert (
        "python scripts/verify_cropvision_isolated_runtime.py --image geobal-cropvision:ci"
        in cv_step_block
    )

    # Supply-chain controls & Trivy gates remain intact
    assert "geobal-supply-chain-sboms" in sc_block
    assert "Trivy scan API image (required gate, CRITICAL/HIGH fixable)" in sc_block
    assert "Trivy scan Worker image (required gate, CRITICAL/HIGH fixable)" in sc_block
    assert "Trivy scan CropVision image (required gate, CRITICAL/HIGH fixable)" in sc_block


def test_ci_phase25_live_durability_aof_and_infra_proxy_gates() -> None:
    """Verify mandatory Phase 25 live CI steps exist without continue-on-error masking."""
    ci_text = CI_YML.read_text(encoding="utf-8")

    # Mandatory Redis durability & AOF persistence steps inside redis-worker-reliability
    redis_block = ci_text[
        ci_text.index("  redis-worker-reliability:") : ci_text.index("  supply-chain-security:")
    ]
    assert "continue-on-error" not in redis_block
    assert "Run live Redis 7 durable job reconciliation suite (DRJ-01 to DRJ-10)" in redis_block
    assert "pytest -v -s tests/test_live_redis_durability.py" in redis_block
    assert "Verify isolated Redis 7 AOF persistence across controlled restart" in redis_block
    assert "python ../../scripts/verify_redis_aof_persistence_ci.py" in redis_block

    # Mandatory container hardening & Nginx proxy step inside supply-chain-security
    sc_block = ci_text[ci_text.index("  supply-chain-security:") :]
    infra_header = (
        "      - name: Verify container hardening, compose contract & Nginx proxy safeguards"
    )
    assert infra_header in sc_block
    infra_start = sc_block.index(infra_header)
    next_step = sc_block.index("\n      - name:", infra_start + len(infra_header))
    infra_block = sc_block[infra_start:next_step]
    assert "continue-on-error" not in infra_block
    assert "python scripts/verify_infra_and_proxy_ci.py" in infra_block


def test_ci_phase26_synthetic_ml_and_onnx_parity_gate() -> None:
    """Verify mandatory Phase 26 ML CI verification runs inside the ML CPU venv step."""
    ci_text = CI_YML.read_text(encoding="utf-8")
    sc_block = ci_text[ci_text.index("  supply-chain-security:") :]
    ml_header = "      - name: Validate Python 3.12 Linux ML CPU lock & smoke tests"
    assert ml_header in sc_block
    ml_start = sc_block.index(ml_header)
    next_step = sc_block.index("\n      # Advisory visibility step", ml_start + len(ml_header))
    ml_block = sc_block[ml_start:next_step]
    assert "continue-on-error" not in ml_block
    assert "/tmp/ml-venv/bin/python scripts/verify_phase26_ml_ci.py" in ml_block  # noqa: S108
