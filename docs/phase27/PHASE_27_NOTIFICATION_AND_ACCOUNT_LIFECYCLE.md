# GEOBAL INTELLIGENCE — Notification & Account Lifecycle (`27G`)

## Notifications (`IN_APP` Only)

- `/api/v1/alerts/` enforces tenant isolation (Tenant B cannot list or acknowledge Tenant A organization alerts; `404` returned to prevent enumeration).
- Acknowledgement (`PATCH /api/v1/alerts/{id}/acknowledge`) updates `Notification.status = "READ"` with `audit_logs` entry.
- **External Delivery:** `real_notifications_sent = false`. Zero real SMS, email, WhatsApp, or push provider calls were executed.

## Account Lifecycle

- `GET/PATCH /api/v1/users/me`: authenticated profile access and preference update (`preferred_language`).
- `GET /api/v1/users/me/export`: returns export payload with `Cache-Control: no-store`.
- `DELETE /api/v1/users/me`: requires explicit `X-Confirm-Deletion: CONFIRM_DELETE_ACCOUNT` (`400` on wrong token; farm data preserved). `GeobalApiClient.requestAccountDeletion()` enforces the same guard client-side.
- No real account deletion was performed; all checks executed against isolated synthetic SQLite test databases.
