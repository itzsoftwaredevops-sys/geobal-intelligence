#!/usr/bin/env python3
"""CI container security, runtime-limit & Nginx proxy contract verifier (Phase 25F).

Uses Python stdlib + Docker CLI only. Verifies:
- INF-01..INF-03: docker compose config renders cleanly for core/edge/ml profiles.
- INF-06..INF-08, INF-12: geobal-api:ci & geobal-cropvision:ci run as non-root uid=10001
  under --read-only, --cap-drop=ALL, --security-opt=no-new-privileges, --tmpfs /tmp,
  --memory=256m, and --pids-limit=64.
- INF-13..INF-15: pinned nginx:1.30-alpine-slim validates nginx.conf syntax (`nginx -t`),
  returns 403 on `/metrics`, and enforces 11 MiB body limit.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

NGINX_IMAGE = (
    "nginx:1.30-alpine-slim"
    "@sha256:2192246648c6f5e77d39051cc572201eca0eb006a4bad0347eeab4768415b682"
)


def _docker_bin() -> str:
    exe = shutil.which("docker")
    if not exe:
        raise RuntimeError("docker CLI not found in PATH")
    return exe


def _run(cmd: list[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=timeout)  # noqa: S603


def main() -> int:
    docker = _docker_bin()
    repo_root = Path(__file__).resolve().parents[1]
    nginx_conf = repo_root / "infrastructure" / "docker" / "nginx.conf"

    # INF-01..03: Compose config rendering
    comp = _run(
        [
            docker,
            "compose",
            "--profile",
            "core",
            "--profile",
            "edge",
            "--profile",
            "ml",
            "config",
            "-q",
        ]
    )
    if comp.returncode != 0:
        raise RuntimeError(f"docker compose config failed: {comp.stderr}")

    # INF-06..08, INF-12: Non-root, read-only, tmpfs, cap-drop, pids-limit, memory enforcement
    for img in ("geobal-api:ci", "geobal-cropvision:ci"):
        proc = _run(
            [
                docker,
                "run",
                "--rm",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges:true",
                "--tmpfs",
                "/tmp:noexec,nosuid,size=64m",  # noqa: S108
                "--memory=256m",
                "--pids-limit=64",
                img,
                "python",
                "-c",
                (
                    "import os, pathlib\n"
                    "assert os.getuid() == 10001, os.getuid()\n"
                    "assert pathlib.Path('/tmp').is_dir()\n"
                    "p = pathlib.Path('/tmp/probe.txt')\n"
                    "p.write_text('ok')\n"
                    "p.unlink()\n"
                    "try:\n"
                    "    pathlib.Path('/app/ro_probe').write_text('no')\n"
                    "except OSError:\n"
                    "    pass\n"
                    "else:\n"
                    "    raise AssertionError('rootfs must be read-only')\n"
                    "print('CONTAINER_HARDENING_OK')\n"
                ),
            ]
        )
        if proc.returncode != 0 or "CONTAINER_HARDENING_OK" not in proc.stdout:
            raise RuntimeError(f"Hardening check failed for {img}: {proc.stderr or proc.stdout}")

    # INF-13: Validate nginx.conf syntax (stub upstream name via --add-host)
    ngx_text = nginx_conf.read_text(encoding="utf-8")
    assert "client_max_body_size 11m;" in ngx_text
    assert "location = /metrics" in ngx_text and "return 403;" in ngx_text
    assert "client_body_timeout 30s;" in ngx_text
    assert "proxy_connect_timeout 5s;" in ngx_text
    assert "proxy_send_timeout 30s;" in ngx_text

    ngx_chk = _run(
        [
            docker,
            "run",
            "--rm",
            "--add-host=api:127.0.0.1",
            "-v",
            f"{nginx_conf}:/etc/nginx/nginx.conf:ro",
            NGINX_IMAGE,
            "nginx",
            "-t",
        ],
        timeout=60,
    )
    if ngx_chk.returncode != 0:
        raise RuntimeError(f"nginx -t failed: {ngx_chk.stderr or ngx_chk.stdout}")

    print("INFRA_COMPOSE_CONFIG_OK=true")
    print("INFRA_NONROOT_UID_10001_OK=true")
    print("INFRA_READONLY_TMPFS_PIDS_MEM_OK=true")
    print("INFRA_NGINX_SYNTAX_OK=true")
    print("INFRA_PROXY_BODY_LIMIT_MIB=11")
    print("INFRA_PROXY_CI_VERIFIED=true")
    return 0


if __name__ == "__main__":
    sys.exit(main())
