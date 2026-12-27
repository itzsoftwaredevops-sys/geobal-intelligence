# Security Policy

## Supported Versions

| Version | Status |
| --- | --- |
| `0.1.0-alpha.1` (`main` pre-release, Phase 29 baseline) | Pre-release engineering baseline only; **no production deployment**, **`SEC-001` operational hold ACTIVE**, **`16/16` operational blockers OPEN**, and **`v1.0.0 GA = NO-GO`**. Not supported for production farmer data until pilot/GA gates close. |

## Reporting a Vulnerability

If you discover a security vulnerability, privacy flaw, cross-tenant data leak, unsafe AI advisory behavior, or exposed secret in GEOBAL INTELLIGENCE:

1. **Do NOT open a public issue** containing exploit details, credentials, or sensitive farmer data.
2. Report privately to the project owner / security contact designated for the repository (contact mailbox to be confirmed prior to public repository launch).
3. Include:
   - Affected component, endpoint, or document.
   - Clear reproduction steps or proof of concept.
   - Estimated severity and potential impact on farmers, organizations, or platform integrity.
   - Suggested remediation (if known).

## Priority Security Scope

GEOBAL INTELLIGENCE treats the following as critical security and safety domains:

- **Authentication & Sessions:** Password hashing, token handling, MFA enforcement for privileged roles, session revocation.
- **Authorization & Multi-Tenant Isolation:** IDOR vulnerabilities, cross-organization data access, privilege escalation across the 8 RBAC roles.
- **Farmer Privacy & Location Data:** Unauthorized exposure of farmer identities, contact details, or exact farm/field GPS polygons.
- **File Upload Safety:** Polyglot payloads, oversized files, MIME spoofing, decompression bombs, EXIF leaks, unauthorized object-storage access.
- **AI & Advisory Safety:** Any path allowing an LLM to fabricate pesticide dosages, unsafe chemical instructions, or authoritative medical/agronomic diagnoses without provenance or expert-review gates.
- **Supply Chain & Secrets:** Hardcoded credentials, vulnerable dependencies, unsafe container configurations.

## Standards Alignment

Security controls are aligned with OWASP Top 10 and OWASP ASVS principles. Detailed architecture is defined in [Security Architecture](docs/security/SECURITY_ARCHITECTURE.md) and [Privacy Policy Requirements](docs/security/PRIVACY_POLICY_REQUIREMENTS.md).

## Operational Approval Boundaries

No vulnerability remediation may automatically deploy to production, rotate production secrets, or perform destructive database operations without explicit owner approval.
