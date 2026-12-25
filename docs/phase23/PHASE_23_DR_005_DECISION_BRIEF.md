# Phase 23 Decision Brief — `DR-005`: Recovery Ownership & RACI Matrix

**Review Sequence:** **`#7 of 8`** | **Readiness:** `READY_FOR_OWNER_REVIEW` | **Register Status:** **`PENDING_OWNER_DECISION`**

---

- **Decision ID:** `DR-005`
- **Decision title:** Recovery Ownership, Separation of Duties & Escalation Accountability
- **Executive summary:** Approve the 7-role recovery accountability model (RACI), separation-of-duties boundaries, and escalation path **before** any real data or pilot incident can occur. **Zero real individuals assigned; zero 24/7 coverage claimed.**
- **Business justification:** Unassigned incidents risk exceeding RTO, losing backup decryption keys, or causing unauthorized destructive restores.
- **Current implementation state:** 14 operator runbooks (`A`–`N`) written in [RECOVERY_RUNBOOKS.md](../phase22/RECOVERY_RUNBOOKS.md), `ADR-001` AEAD v2 proposed, `least_privilege_roles.sql` template ready — **zero named people assigned, zero private escalation vault populated**.
- **Verified technical evidence:** [DR_RPO_RTO_OWNER_DECISIONS.md](../phase22/DR_RPO_RTO_OWNER_DECISIONS.md), [DR_001_TO_DR_005_OWNER_DECISION_PACKAGES.md](../phase22/DR_001_TO_DR_005_OWNER_DECISION_PACKAGES.md), [least_privilege_roles.sql](../../infrastructure/database/templates/least_privilege_roles.sql).
- **Evidence limitations:** No named primary/secondary staff, no break-glass dry-run, no live PG 16 execution of `least_privilege_roles.sql`, no KMS/key-escrow test.
- **Dependencies:** Gates `DR-001`, `DR-002`, `DR-003`, `ADR-001`, `ADR-002`, and `PILOT-003` (Gate 16).
- **Available alternatives:** **(A)** Internal Primary + Secondary + IC with separation of duties (at least 2 distinct individuals); **(B)** External managed SRE/DevOps contract; **(C)** Single owner (high bus-factor risk — unsuitable beyond internal dry-runs).
- **Proposed 12-Responsibility RACI Matrix *(Role Placeholders Only — NO Real Names; NO 24/7 Claim)*:**

| # | Responsibility | R (Responsible) | A (Accountable) | C (Consulted) | I (Informed) | Backup Role | Escalation | Required Access | SoD Limitation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Incident declaration | Incident Commander | System Owner | App / Security Lead | All Ops | Secondary IC | System Owner | Alerts / dashboards | Cannot self-waive SLA |
| 2 | Database recovery | DB Recovery Op | Incident Commander | Security / Key Cust. | System Owner | Secondary DB Op | IC → Owner | Scoped PG vault | **≠ Key Custodian** |
| 3 | Object storage recovery | Storage Recovery Op | Incident Commander | Security / Key Cust. | DB Recovery Op | Secondary Storage | IC → Owner | Scoped S3 keys | Separate media/backup tokens |
| 4 | Redis recovery | App Operator | Incident Commander | DB Recovery Op | System Owner | Secondary App Op | IC → Owner | Runtime / `cli_dlq` | No `FLUSHALL` |
| 5 | Application recovery | App Operator | Incident Commander | Security / ML Owner | Comms Approver | Secondary App Op | IC → Owner | Deploy / logs | MFA enforced |
| 6 | Security incident response | Security / Key Cust. | System Owner | IC, Legal Counsel | Comms Approver | Secondary Sec. | Owner → Legal | Audit logs | Independent from App Op |
| 7 | Privacy incident response | Privacy / Erasure Owner | System Owner | Legal Counsel, Sec. | Comms Approver | Secondary Privacy | Owner → NDPC* | Redacted audits | Independent from DB Op |
| 8 | Backup verification | DB / Storage Op | Security / Key Cust. | Incident Commander | System Owner | Secondary Op | IC → Owner | Read-only verify | Verifier ≠ writer token |
| 9 | Erasure reconciliation (`ADR-002`) | Privacy / Erasure Owner | System Owner | DB Recovery Op, Legal | IC | Secondary Privacy | Owner → Legal | Ledger replay CLI | Blocks traffic until pass |
| 10 | Service restoration approval | Incident Commander | System Owner | Security, Privacy, DB | All Stakeholders | Secondary IC | System Owner | Health / checks | Dual sign-off for prod |
| 11 | Stakeholder communication | Comms Approver | System Owner | Legal, Privacy, IC | Coop / Users | Secondary Comms | System Owner | Approved templates | No unverified SLA claims |
| 12 | Post-incident review | Incident Commander | System Owner | All involved roles | Entire team | Secondary IC | System Owner | Timeline / logs | Blameless + tracked fixes |

*(\*Statutory notification triggers/timelines require `LEG-001` counsel confirmation.)*

- **Benefits and disadvantages:** **Option A** balances zero vendor fee with dual-person resilience; **Option B** reduces internal workload at ongoing retainer cost; **Option C** leaves single-point-of-failure risk.
- **Financial implications:** Internal staff allocation/on-call or external SRE retainer + optional KMS fees (*no fabricated quotes; `COST_NOT_VERIFIED`*).
- **Security implications:** Enforces separation of duties (key custodian ≠ DB operator; backup verifier ≠ writer) and immediate offboarding revocation.
- **Privacy implications:** Ensures a dedicated privacy/erasure check gates restored traffic (`ADR-002`).
- **Operational implications:** Contacts must live in a **private operational vault — NEVER in Git**.
- **Agricultural safety implications:** Escalates unsafe advice or outage conditions swiftly to human coordinators.
- **Recommended option (`PROPOSED — NOT OWNER APPROVED`):** **Option A** (minimum 2 distinct named individuals before external pilot onboarding) plus explicit decision on `ADR-001` AEAD v2 migration.
- **Justification:** Satisfies basic separation of duties and eliminates bus-factor collapse without external retainer spend prematurely.
- **Residual risks:** Best-effort (not 24/7) pilot coverage must be honestly disclosed to partner cooperatives.
- **Conditions precedent:** Owner supplies named roster privately + executes tabletop walkthrough.
- **Required verification gates:** Signed roster in private vault + live PG 16 `least_privilege_roles.sql` test + tabletop drill.
- **Reversibility:** High (update roster & rotate break-glass keys).
- **Rollback strategy:** Immediately revoke credentials on role change/offboarding; pause pilot if IC coverage lapses.
- **Consequences of deferral:** Gate 16 stays `BLOCKED`; no owner exists for `DR-001`/`DR-003`/incidents.
- **Consequences of rejection:** Cannot operate pilot responsibly or safely.
- **Authorization boundaries:** **Does NOT** assign real names, claim 24/7 coverage, create secrets, or edit `least_privilege_roles.sql` / `backup.sh`.
- **Expiry or reassessment conditions:** Reassess quarterly and on any staff departure.
- **Explicit owner response template:** Use [PHASE_23_OWNER_RESPONSE_TEMPLATE.md](./PHASE_23_OWNER_RESPONSE_TEMPLATE.md) (`Decision ID: DR-005`).

---

## Phase 23.1 Owner Decision Addendum (`2026-12-25`)

- **Selected Option:** **`Option A`** — Dual-person recovery governance *(separate recovery execution & independent verification responsibilities; exact match with brief)*.
- **Separated Statuses:** `OWNER_DECISION_OUTCOME: APPROVE_WITH_CONDITIONS` | `PLANNING_AUTHORIZATION: AUTHORIZED_WITH_CONDITIONS` | `IMPLEMENTATION_AUTHORIZATION: NOT_AUTHORIZED` | `OPERATIONAL_VERIFICATION: NOT_VERIFIED` | `OPERATIONAL_BLOCKER: OPEN` | `DECISION_RECORD_STATUS: RECORDED`.
- **Owner Role / Date / Budget:** `Project Owner` | `2026-12-25` | `$0 — no spend authorized`.
- **Explicit Instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Key Boundary:** Planning only; zero confirmed personnel assignments, zero 24/7 coverage, zero outreach/hiring/contracting/credential changes/live recovery authorized. Full record: [PHASE_23_OWNER_DECISION_SESSION_RECORD.md](./PHASE_23_OWNER_DECISION_SESSION_RECORD.md).
