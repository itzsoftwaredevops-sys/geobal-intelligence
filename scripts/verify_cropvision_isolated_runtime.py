#!/usr/bin/env python3
"""Isolated CropVision container runtime verification (Phase 24F, CV-R03..10 & IRP-01..12).

Uses Python stdlib + Docker CLI only. Never mounts host Python packages or monorepo roots into
the container, never prints synthetic service credentials, and always stops/removes containers.
"""

from __future__ import annotations

import argparse
import http.client
import json
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
import zlib
from typing import Any


def _make_png(width: int = 32, height: int = 32) -> bytes:
    """Create a valid minimal RGB PNG using Python stdlib only."""

    def _chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

    raw_rows = b"".join(b"\x00" + (b"\x22\x8b\x22" * width) for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw_rows))
        + _chunk(b"IEND", b"")
    )


def _make_multipart(
    field_name: str, filename: str, content_type: str, data: bytes, boundary: str
) -> tuple[bytes, str]:
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode("ascii") + data + f"\r\n--{boundary}--\r\n".encode("ascii")
    return body, f"multipart/form-data; boundary={boundary}"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _http_req(
    port: int,
    method: str,
    path: str,
    *,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: float = 10.0,
) -> tuple[int, dict[str, str], str]:
    url = f"http://127.0.0.1:{port}{path}"
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return resp.status, dict(resp.headers.items()), resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers.items()), err.read().decode("utf-8", "replace")


def _raw_http_request(
    port: int,
    raw_bytes: bytes,
    *,
    timeout: float = 10.0,
) -> tuple[int, str]:
    """Send raw HTTP/1.1 bytes (e.g. duplicate headers or chunked stream overflow)."""
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(raw_bytes)
        chunks: list[bytes] = []
        while True:
            try:
                data = sock.recv(4096)
            except TimeoutError:
                break
            if not data:
                break
            chunks.append(data)
    text = b"".join(chunks).decode("utf-8", "replace")
    first_line = text.splitlines()[0] if text else ""
    parts = first_line.split()
    status_code = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
    return status_code, text


def _docker_bin() -> str:
    docker_exe = shutil.which("docker")
    if not docker_exe:
        raise RuntimeError("docker CLI not found in PATH")
    return docker_exe


def _start_container(image: str, name: str, port: int, env_map: dict[str, str]) -> None:
    cmd = [_docker_bin(), "run", "-d", "--name", name, "-p", f"127.0.0.1:{port}:8001"]
    for k, v in env_map.items():
        cmd.extend(["-e", f"{k}={v}"])
    cmd.append(image)
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=30)  # noqa: S603
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to start container {name}: {proc.stderr.strip()}")


def _wait_live(port: int, deadline_s: float = 20.0) -> None:
    end = time.monotonic() + deadline_s
    while time.monotonic() < end:
        try:
            code, _, _ = _http_req(port, "GET", "/health/live", timeout=2.0)
            if code == 200:
                return
        except (OSError, http.client.HTTPException):
            pass
        time.sleep(0.25)
    raise RuntimeError(f"Container on port {port} did not become live within {deadline_s}s")


def _stop_and_logs(name: str) -> tuple[int, str]:
    docker_exe = _docker_bin()
    logs_proc = subprocess.run(  # noqa: S603
        [docker_exe, "logs", name],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    combined_logs = (logs_proc.stdout or "") + "\n" + (logs_proc.stderr or "")
    stop_proc = subprocess.run(  # noqa: S603
        [docker_exe, "stop", "-t", "5", name],
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    subprocess.run(  # noqa: S603
        [docker_exe, "rm", "-f", name],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    return stop_proc.returncode, combined_logs


def _redact_check(texts: list[str], secrets_list: list[str]) -> bool:
    return all(tok not in txt for txt in texts for tok in secrets_list)


def _run_phase_a_in_container(image: str) -> tuple[bool, bool, bool]:
    """Run CV-R03, CV-R04, pre-body ASGI receive==0, and fake-worker saturation in isolation."""
    inline = (
        "import asyncio, importlib.util, json, sys, threading\n"
        "assert sys.version_info[:2] == (3, 12), sys.version\n"
        "for forbidden in ('sqlalchemy', 'alembic'):\n"
        "    assert importlib.util.find_spec(forbidden) is None, forbidden\n"
        "import ml.inference.engine as eng\n"
        "import app.main as cv_main\n"
        "from ml.inference.engine import NotTrainedInferenceBackend\n"
        "tok = 'cv-iso-inline-' + ('a' * 24)\n"
        "class _Gate(NotTrainedInferenceBackend):\n"
        "    def __init__(self):\n"
        "        self.entered = threading.Event()\n"
        "        self.release = threading.Event()\n"
        "    def predict(self, image_bytes, *, crop_code=None):\n"
        "        self.entered.set()\n"
        "        self.release.wait(timeout=5.0)\n"
        "        return super().predict(image_bytes, crop_code=crop_code)\n"
        "gate = _Gate()\n"
        "app = cv_main.create_cropvision_app(backend=gate, service_token=tok, "
        "max_in_flight=1, max_upload_bytes=16384, max_request_body_bytes=32768)\n"
        "async def _call(hdrs):\n"
        "    rc = 0; st = 0; parts = []\n"
        "    async def _recv():\n"
        "        nonlocal rc; rc += 1; return {'type': 'http.request', 'body': b'', "
        "'more_body': False}\n"
        "    async def _snd(m):\n"
        "        nonlocal st\n"
        "        if m['type'] == 'http.response.start': st = m['status']\n"
        "        elif m['type'] == 'http.response.body': parts.append(m.get('body', b''))\n"
        "    scope = {'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1', "
        "'method': 'POST', 'scheme': 'http', 'path': '/v1/infer', 'raw_path': b'/v1/infer', "
        "'query_string': b'', 'root_path': '', 'headers': hdrs, "
        "'client': ('127.0.0.1', 50000), 'server': ('127.0.0.1', 8001)}\n"
        "    await app(scope, _recv, _snd)\n"
        "    return st, rc, b''.join(parts).decode()\n"
        "async def _main():\n"
        "    st0, rc0, _ = await _call([])\n"
        "    assert st0 == 401 and rc0 == 0, (st0, rc0)\n"
        "    ah = [(b'x-cropvision-service-token', tok.encode('ascii'))]\n"
        "    t1 = asyncio.create_task(_call(ah))\n"
        "    assert await asyncio.to_thread(gate.entered.wait, 3.0)\n"
        "    st_sat, _, body_sat = await _call(ah)\n"
        "    assert st_sat == 503 and 'INFERENCE_OVERLOADED' in body_sat, (st_sat, body_sat)\n"
        "    gate.release.set()\n"
        "    st1, _, body1 = await t1\n"
        "    assert st1 == 200 and 'NOT_TRAINED' in body1, (st1, body1)\n"
        "    assert app.state.admission.active == 0\n"
        "asyncio.run(_main())\n"
        # ISO-28: Verify real isolated child subprocess execution, timeout kill & reaping in Linux
        "from app.worker_process import ProcessIsolatedInferenceSupervisor\n"
        "sup = ProcessIsolatedInferenceSupervisor(max_upload_bytes=16384, "
        "worker_timeout_seconds=10.0, worker_module='app.worker_process')\n"
        "out_iso = sup.predict(None, crop_code='maize')\n"
        "assert out_iso.status == 'NOT_TRAINED'\n"
        "assert sup.snapshot_counters()['process_reaped'] == 1\n"
        "sup_hang = ProcessIsolatedInferenceSupervisor(max_upload_bytes=1024, "
        "worker_timeout_seconds=0.3, worker_command_override=[sys.executable, '-c', "
        "'import time; time.sleep(30)'])\n"
        "out_hang = sup_hang.predict(b'x')\n"
        "assert 'WORKER_EXECUTION_TIMEOUT' in out_hang.uncertainty_flags\n"
        "assert sup_hang.snapshot_counters()['process_reaped'] == 1\n"
        "print(json.dumps({'cv_r03': True, 'cv_r04': True, 'pre_body_and_sat': True, "
        "'iso_28': True}))\n"
    )
    proc = subprocess.run(  # noqa: S603
        [_docker_bin(), "run", "--rm", image, "python", "-c", inline],
        capture_output=True,
        text=True,
        check=False,
        timeout=45,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Phase A isolated check failed: {proc.stderr or proc.stdout}")
    data: dict[str, Any] = json.loads(proc.stdout.strip().splitlines()[-1])
    if not data.get("iso_28"):
        raise RuntimeError("Isolated ISO-28 subprocess isolation check failed")
    print("CROPVISION_ISOLATED_ISO_28_VERIFIED=true")
    return bool(data["cv_r03"]), bool(data["cv_r04"]), bool(data["pre_body_and_sat"])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="geobal-cropvision:ci")
    args = parser.parse_args()
    image = args.image

    cv_r: dict[str, bool] = {f"CV-R{i:02d}": False for i in range(1, 11)}
    irp: dict[str, bool] = {f"IRP-{i:02d}": False for i in range(1, 13)}
    # CV-R01 (image exists/built) and CV-R02 (pinned runtime imports verified in Phase A)
    inspect_proc = subprocess.run(  # noqa: S603
        [_docker_bin(), "image", "inspect", image],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    if inspect_proc.returncode != 0:
        raise RuntimeError(f"Docker image {image!r} not found")
    cv_r["CV-R01"] = True

    active_tok = "cv-iso-act-" + secrets.token_hex(16)
    prev_tok = "cv-iso-prv-" + secrets.token_hex(16)
    retired_tok = "cv-iso-ret-" + secrets.token_hex(16)
    all_secrets = [active_tok, prev_tok, retired_tok]
    observed_bodies: list[str] = []
    observed_logs: list[str] = []
    png_bytes = _make_png()
    tag = uuid.uuid4().hex[:8]

    # Phase A: CV-R02/03/04 + ASGI pre-body receive==0 + controlled saturation
    ok03, ok04, ok_sat = _run_phase_a_in_container(image)
    cv_r["CV-R02"] = ok03 and ok04
    cv_r["CV-R03"] = ok03
    cv_r["CV-R04"] = ok04
    if not ok_sat:
        raise RuntimeError("Isolated pre-body/saturation check failed")

    # Phase B: Container 1 — unconfigured auth & unconfigured resource protection
    name_b = f"geobal-cv-iso-unconf-{tag}"
    port_b = _free_port()
    try:
        _start_container(image, name_b, port_b, {})
        _wait_live(port_b)
        cv_r["CV-R05"] = True
        st_live, _, b_live = _http_req(port_b, "GET", "/health/live")
        observed_bodies.append(b_live)
        cv_r["CV-R06"] = st_live == 200
        st_ready, _, b_ready = _http_req(port_b, "GET", "/health/ready")
        observed_bodies.append(b_ready)
        cv_r["CV-R07"] = st_ready == 503
        st_inf, _, b_inf = _http_req(port_b, "POST", "/v1/infer")
        observed_bodies.append(b_inf)
        irp["IRP-02"] = st_inf == 503 and "INFERENCE_NOT_CONFIGURED" in b_inf
    finally:
        rc_b, logs_b = _stop_and_logs(name_b)
        observed_logs.append(logs_b)
        if rc_b != 0:
            raise RuntimeError(f"Unconfigured container stop exit={rc_b}")

    # Phase C: Container 2 — configured auth + rotation + explicit resource limits
    name_c = f"geobal-cv-iso-cfg-{tag}"
    port_c = _free_port()
    env_c = {
        "CROPVISION_SERVICE_TOKEN": active_tok,
        "CROPVISION_SERVICE_PREVIOUS_TOKEN": prev_tok,
        "CROPVISION_MAX_IN_FLIGHT": "2",
        "CROPVISION_MAX_UPLOAD_BYTES": "16384",
        "CROPVISION_MAX_REQUEST_BODY_BYTES": "32768",
        "CROPVISION_EXECUTION_TIMEOUT_SECONDS": "10",
        "CROPVISION_SHUTDOWN_DRAIN_SECONDS": "2",
    }
    try:
        _start_container(image, name_c, port_c, env_c)
        _wait_live(port_c)

        # IRP-09: Health endpoints available while configured
        st_hl, _, b_hl = _http_req(port_c, "GET", "/health/live")
        st_hr, _, b_hr = _http_req(port_c, "GET", "/health/ready")
        observed_bodies.extend([b_hl, b_hr])
        irp["IRP-09"] = st_hl == 200 and st_hr == 200

        # CV-R08: Auth rejections (missing, invalid, retired, duplicate header, non-exempt routes)
        st_miss, _, b_miss = _http_req(port_c, "POST", "/v1/infer")
        st_ret, _, b_ret = _http_req(
            port_c, "POST", "/v1/infer", headers={"X-CropVision-Service-Token": retired_tok}
        )
        st_bad_hdr, _ = _raw_http_request(
            port_c,
            (
                f"POST /v1/infer HTTP/1.1\r\nHost: 127.0.0.1:{port_c}\r\n"
                f"X-CropVision-Service-Token: {active_tok}\r\n"
                f"X-CropVision-Service-Token: {active_tok}\r\n"
                "Content-Length: 0\r\nConnection: close\r\n\r\n"
            ).encode("ascii"),
        )
        st_post_hl, _, _ = _http_req(port_c, "POST", "/health/live")
        st_slash, _, _ = _http_req(port_c, "GET", "/health/live/")
        observed_bodies.extend([b_miss, b_ret])
        cv_r["CV-R08"] = all(
            code == 401 for code in (st_miss, st_ret, st_bad_hdr, st_post_hl, st_slash)
        )

        # CV-R09 / IRP-01 / IRP-08: Authenticated valid synthetic PNG -> 200 NOT_TRAINED
        mp_body, mp_ct = _make_multipart("file", "leaf.png", "image/png", png_bytes, "----iso1")
        st_ok, _, b_ok = _http_req(
            port_c,
            "POST",
            "/v1/infer",
            headers={"X-CropVision-Service-Token": active_tok, "Content-Type": mp_ct},
            body=mp_body,
        )
        observed_bodies.append(b_ok)
        ok_json = json.loads(b_ok)
        cv_r["CV-R09"] = st_ok == 200 and ok_json.get("status") == "NOT_TRAINED"
        irp["IRP-01"] = cv_r["CV-R09"]
        irp["IRP-08"] = cv_r["CV-R09"]

        # CV-R10: Previous rotation token accepted + secret redaction check (completed after logs)
        st_prev, _, b_prev = _http_req(
            port_c,
            "POST",
            "/v1/infer",
            headers={"X-CropVision-Service-Token": prev_tok, "Content-Type": mp_ct},
            body=mp_body,
        )
        observed_bodies.append(b_prev)
        prev_ok = st_prev == 200 and json.loads(b_prev).get("status") == "NOT_TRAINED"

        # IRP-04: Oversized declared Content-Length -> 413
        st_cl413, _, b_cl413 = _http_req(
            port_c,
            "POST",
            "/v1/infer",
            headers={
                "X-CropVision-Service-Token": active_tok,
                "Content-Length": "40000",
                "Content-Type": "application/octet-stream",
            },
            body=b"x" * 100,
        )
        observed_bodies.append(b_cl413)
        irp["IRP-04"] = st_cl413 == 413

        # IRP-05: Streamed chunked body exceeding max_request_body_bytes (32768) -> 413
        chunk_data = b"a" * 20000
        chunk_hex = f"{len(chunk_data):x}\r\n".encode("ascii")
        raw_chunked = (
            (
                f"POST /v1/infer HTTP/1.1\r\nHost: 127.0.0.1:{port_c}\r\n"
                f"X-CropVision-Service-Token: {active_tok}\r\n"
                "Content-Type: multipart/form-data; boundary=----iso-chunk\r\n"
                "Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n"
            ).encode("ascii")
            + chunk_hex
            + chunk_data
            + b"\r\n"
            + chunk_hex
            + chunk_data
            + b"\r\n0\r\n\r\n"
        )
        st_chunk413, txt_chunk = _raw_http_request(port_c, raw_chunked)
        observed_bodies.append(txt_chunk)
        irp["IRP-05"] = st_chunk413 == 413

        # IRP-06: Upload > max_upload_bytes (16384) inside 32768 body cap -> 413
        big_mp, big_ct = _make_multipart(
            "file", "big.bin", "application/octet-stream", b"x" * 20000, "----iso-up"
        )
        st_up413, _, b_up413 = _http_req(
            port_c,
            "POST",
            "/v1/infer",
            headers={"X-CropVision-Service-Token": active_tok, "Content-Type": big_ct},
            body=big_mp,
        )
        observed_bodies.append(b_up413)
        irp["IRP-06"] = st_up413 == 413

        # IRP-07: Invalid image (<svg></svg>) rejected cleanly (not 500)
        svg_mp, svg_ct = _make_multipart(
            "file", "bad.svg", "image/svg+xml", b"<svg></svg>", "----iso-svg"
        )
        st_svg, _, b_svg = _http_req(
            port_c,
            "POST",
            "/v1/infer",
            headers={"X-CropVision-Service-Token": active_tok, "Content-Type": svg_ct},
            body=svg_mp,
        )
        observed_bodies.append(b_svg)
        svg_json = json.loads(b_svg)
        irp["IRP-07"] = (
            st_svg == 200
            and "UNSUPPORTED_IMAGE_FORMAT" in (svg_json.get("quality_issues") or [])
        )

        # IRP-10: Sanitized unavailable/error response verified (no traceback/secret)
        irp["IRP-10"] = "Traceback" not in b_cl413 and "Traceback" not in b_up413
    finally:
        rc_c, logs_c = _stop_and_logs(name_c)
        observed_logs.append(logs_c)
        irp["IRP-12"] = rc_c == 0

    # Phase D: Container 3 — invalid resource config fails closed
    name_d = f"geobal-cv-iso-badcfg-{tag}"
    port_d = _free_port()
    try:
        _start_container(
            image,
            name_d,
            port_d,
            {
                "CROPVISION_SERVICE_TOKEN": active_tok,
                "CROPVISION_MAX_IN_FLIGHT": "invalid",
                "CROPVISION_MAX_REQUEST_BODY_BYTES": "32768",
            },
        )
        _wait_live(port_d)
        st_rd, _, b_rd = _http_req(port_d, "GET", "/health/ready")
        st_bd, _, b_bd = _http_req(
            port_d, "POST", "/v1/infer", headers={"X-CropVision-Service-Token": active_tok}
        )
        observed_bodies.extend([b_rd, b_bd])
        irp["IRP-03"] = st_rd == 503 and st_bd == 503 and "INFERENCE_NOT_CONFIGURED" in b_bd
    finally:
        _rc_d, logs_d = _stop_and_logs(name_d)
        observed_logs.append(logs_d)

    redacted_ok = _redact_check(observed_bodies + observed_logs, all_secrets)
    irp["IRP-11"] = redacted_ok
    cv_r["CV-R10"] = prev_ok and redacted_ok

    cv_passed = sum(1 for v in cv_r.values() if v)
    irp_passed = sum(1 for v in irp.values() if v)
    all_ok = cv_passed == 10 and irp_passed == 12

    print(f"CROPVISION_ISOLATED_CV_R_MAP={json.dumps(cv_r, sort_keys=True)}")
    print(f"CROPVISION_ISOLATED_IRP_MAP={json.dumps(irp, sort_keys=True)}")
    print(f"CROPVISION_ISOLATED_CV_R_PASSED={cv_passed}")
    print("CROPVISION_ISOLATED_CV_R_TOTAL=10")
    print(f"CROPVISION_ISOLATED_IRP_PASSED={irp_passed}")
    print("CROPVISION_ISOLATED_IRP_TOTAL=12")
    print(f"CROPVISION_ISOLATED_RUNTIME_VERIFIED={'true' if all_ok else 'false'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
