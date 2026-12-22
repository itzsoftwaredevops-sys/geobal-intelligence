# Contributing to GEOBAL INTELLIGENCE

Thank you for contributing to GEOBAL INTELLIGENCE. All contributions must uphold strict engineering quality, scientific honesty, security-by-design, and reviewer-friendly change discipline.

---

## 1. Core Engineering Principles

1. **Smallest correct change:** Satisfy the stated requirement or phase objective without unrelated refactors or scope expansion.
2. **Evidence over claims:** Never claim tests passed, builds succeeded, models are accurate, or features are manually verified without executing and recording actual evidence.
3. **Scientific honesty:** Never fabricate global agricultural statistics, synthetic observations presented as real farmer reports, or mocked AI predictions disguised as real inference.
4. **Backend-enforced security:** Frontend route protection alone is never acceptable. Every protected endpoint must enforce RBAC and organization/tenant isolation server-side.
5. **No silent failures:** Never use broad exception swallowing to hide errors, never delete tests to obtain a green CI run, and never suppress linter or type-checker rules without documented justification.

---

## 2. Branching Strategy

- `main` — Protected integration branch; always kept clean and reviewable.
- Feature branches: `feat/<scope>-<short-description>`
- Bug fixes: `fix/<scope>-<short-description>`
- Documentation: `docs/<scope>-<short-description>`
- Security fixes: `security/<scope>-<short-description>`
- Tests: `test/<scope>-<short-description>`

---

## 3. Conventional Commits

All commits must follow Conventional Commits:

```text
<type>(<scope>): <clear imperative short description>
```

Allowed types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `chore`, `build`, `ci`, `security`.

Examples:
- `docs(foundation): establish Phase 0 product, architecture, and governance specifications`
- `feat(cropvision): implement crop disease inference interface`
- `fix(auth): prevent cross-organization data access`
- `test(agroclimate): validate weather provider timeout handling`
- `security(api): enforce image magic-byte upload restrictions`

Rules:
- One logical change per commit.
- Never bundle unrelated cleanup or temporary files.
- Never commit secrets, `.env` files, raw datasets, or large model binaries.

---

## 4. Coding Standards

### TypeScript / Frontend (Phases 1+)
- Strict TypeScript mode enabled; do not use `any` indiscriminately.
- Follow semantic design tokens from [UX Specification](docs/product/UX_SPECIFICATION.md).
- Include explicit loading, empty, error, offline-stale, simulated-data, and uncertain-AI UI states.
- Meet WCAG 2.1 AA contrast and keyboard navigation standards.

### Python / Backend (Phases 2+)
- Full type annotations on domain services, API handlers, and adapters.
- Pydantic v2 schemas for all API requests and responses.
- SQLAlchemy 2.0 parameterized queries only; never construct raw interpolated SQL.
- Enforce clear separation between API routers, domain logic, external provider adapters, and ML inference.

### Machine Learning & Geospatial (Phases 5+)
- Document dataset licenses and provenance before use.
- Prevent data leakage via farm/plant/session/geographic grouped splits.
- Return explicit `NOT_TRAINED` or `MODEL_UNAVAILABLE` when no validated model artifact exists.
- Never assert that vegetation anomalies independently confirm crop disease.

---

## 5. Mandatory Quality Gates (Per Phase & PR)

Before merging any implementation PR or closing an engineering phase, verify all applicable gates:

1. Implementation completed within agreed scope.
2. Type checking passes.
3. Linting passes.
4. Unit tests pass.
5. Integration tests pass.
6. Relevant E2E tests pass.
7. Security review completed (RBAC, IDOR, upload validation, secrets scan).
8. Database migrations verified (upgrade and rollback path).
9. Responsive UI verified across mobile and desktop viewports.
10. Documentation updated to match actual code.
11. Git diff reviewed for cleanliness and scope.
12. Phase closure report produced (for phase milestones).

Use the repository [Pull Request Template](.github/PULL_REQUEST_TEMPLATE.md) for every PR.

---

## 6. Approval Boundaries

Automated agents and contributors must obtain explicit project owner approval before:
- Pushing code to remote repositories.
- Creating public releases or Git tags.
- Deploying to production or modifying production infrastructure.
- Running destructive database operations.
- Purchasing paid services, subscriptions, or external data licenses.
- Publishing public communications or rotating production secrets.
