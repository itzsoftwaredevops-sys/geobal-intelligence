#!/usr/bin/env python3
"""Isolated Redis 7 AOF persistence controlled-restart verifier (Phase 25D, JOB-19).

Uses Python stdlib + Docker CLI only. Launches a disposable Redis 7 container with a temp AOF
volume (never touching CI's shared Redis service), writes synthetic state, performs a controlled
``docker restart``, verifies recovery, and cleans up on exit.
"""

from __future__ import annotations

import shutil
import socket
import subprocess
import sys
import time
import uuid


def _docker_bin() -> str:
    exe = shutil.which("docker")
    if not exe:
        raise RuntimeError("docker CLI not found in PATH")
    return exe


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _resp_cmd(port: int, *args: str) -> str:
    payload = f"*{len(args)}\r\n".encode("ascii")
    for arg in args:
        b = arg.encode("utf-8")
        payload += f"${len(b)}\r\n".encode("ascii") + b + b"\r\n"
    with socket.create_connection(("127.0.0.1", port), timeout=5.0) as sock:
        sock.settimeout(5.0)
        sock.sendall(payload)
        return sock.recv(4096).decode("utf-8", "replace").strip()


def _wait_ping(port: int, deadline_s: float = 15.0) -> None:
    end = time.monotonic() + deadline_s
    while time.monotonic() < end:
        try:
            if "PONG" in _resp_cmd(port, "PING"):
                return
        except OSError:
            pass
        time.sleep(0.25)
    raise RuntimeError(f"Isolated Redis did not respond PONG within {deadline_s}s")


def main() -> int:
    docker = _docker_bin()
    tag = uuid.uuid4().hex[:8]
    name = f"geobal-p25-redis-aof-{tag}"
    vol_name = f"geobal-p25-redis-aof-vol-{tag}"
    port = _free_port()
    image = "redis:7-alpine"
    key = f"geobal:p25:aof:{tag}"
    val = f"durable-job-intent-{tag}"

    try:
        vol_create = subprocess.run(  # noqa: S603
            [docker, "volume", "create", vol_name],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        if vol_create.returncode != 0:
            raise RuntimeError(f"Failed to create isolated Redis volume: {vol_create.stderr}")
        start = subprocess.run(  # noqa: S603
            [
                docker,
                "run",
                "-d",
                "--name",
                name,
                "-p",
                f"127.0.0.1:{port}:6379",
                "-v",
                f"{vol_name}:/data",
                image,
                "redis-server",
                "--appendonly",
                "yes",
                "--appendfsync",
                "always",
                "--save",
                "",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        if start.returncode != 0:
            raise RuntimeError(f"Failed to start isolated Redis AOF container: {start.stderr}")
        _wait_ping(port)
        ver_reply = _resp_cmd(port, "INFO", "server")
        assert "redis_version:7." in ver_reply, f"Unexpected Redis version: {ver_reply[:120]}"
        assert "+OK" in _resp_cmd(port, "SET", key, val)

        # Controlled graceful restart (explicitly NOT abrupt crash/host loss/failover)
        rst = subprocess.run(  # noqa: S603
            [docker, "restart", name],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        if rst.returncode != 0:
            raise RuntimeError(f"Failed to restart isolated Redis: {rst.stderr}")
        _wait_ping(port)
        got = _resp_cmd(port, "GET", key)
        assert val in got, f"Expected AOF value after restart, got {got!r}"
        print("LIVE_REDIS_AOF_PERSISTENCE_MODE=controlled_graceful_restart")
        print("LIVE_REDIS_AOF_PERSISTENCE_VERIFIED=true")
        return 0
    finally:
        subprocess.run(  # noqa: S603
            [docker, "rm", "-f", name],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        subprocess.run(  # noqa: S603
            [docker, "volume", "rm", "-f", vol_name],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )


if __name__ == "__main__":
    sys.exit(main())
