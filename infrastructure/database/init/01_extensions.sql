-- Initialize required PostgreSQL extensions for GEOBAL INTELLIGENCE
-- Note: Production deployments must run least-privilege migrations and backups.
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;
