# GEOBAL INTELLIGENCE — Phase 25 Operational Security

**SEC-001 Status:** `ACTIVE` (operational hold remains enforced; Pillow `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` remains unfixed upstream and visible in the unwaived CI audit step).

## 1. Security Controls Implemented in Phase 25

| Area | Control | Status |
| --- | --- | --- |
| Configuration | Placeholder credential rejection in `staging`/`production`; secret-safe `Settings.__repr__` | Verified (unit) |
| Storage | `follow_redirects=False`, bounded streamed `GET`, constant-time `SHA-256` verification, fail-closed `503` on integrity failure | Verified (unit) |
| Backups | `AES-256-CBC` (`PBKDF2-600000`) + v2.0 Encrypt-then-MAC `HMAC-SHA256`, wrong-key & manifest-tamper rejection, non-local restore guard | Verified (CI drill) |
| CropVision Worker | Secret-free child env allowlist, no `pickle`/shell, IPC frame size caps, timeout kill/reap, crash-loop guard | Verified (unit + Linux container CI) |
| Upload Admission | Auth before slot acquisition, bounded concurrency, immediate `503 UPLOAD_OVERLOADED`, compensating cleanup | Verified (unit) |
| Container Hardening | Non-root `uid=10001`, `--read-only`, `--cap-drop=ALL`, `no-new-privileges`, `tmpfs /tmp`, `--memory=256m`, `--pids-limit=64` | Verified (CI `verify_infra_and_proxy_ci.py`) |
| Reverse Proxy | Nginx `11 MiB` body limit, timeouts, `403` on `/metrics` | Verified (CI `nginx -t` + assertions) |
| Observability | Bounded allowlisted Prometheus label values; zero PII/secret/UUID leakage | Verified (unit + E2E-25) |

## 2. Preserved Supply-Chain Controls

- All 6 GitHub Actions jobs run with `permissions: contents: read`, `ubuntu-latest`, and Node 24-compatible action pins.
- Both unwaived (advisory visibility) and filtered (required gate) `pip-audit` steps execute across all 4 Python lockfiles.
- Hadolint, Trivy image scans (`CRITICAL,HIGH`, fixable), and CycloneDX SBOM generation remain intact.
- Static security audit (`scripts/security_audit.py`) remains a mandatory required gate with `0` findings.
