# Security Policy

## Supported Versions

| Version | Status |
| --- | --- |
| Phase 0 (`main` pre-release) | Documentation & architecture specifications only; no runtime services deployed. |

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
