-- ============================================================================
-- GEOBAL INTELLIGENCE — LEAST-PRIVILEGE POSTGRESQL 16 ROLE & GRANT TEMPLATE
-- ============================================================================
-- STATUS: TEMPLATE ONLY — DO NOT EXECUTE DIRECTLY AGAINST PRODUCTION.
--
-- Instructions:
--   1. Substitute ALL __PLACEHOLDER__ identifiers explicitly before execution:
--        __GEOBAL_DB__
--        __GEOBAL_OWNER_ROLE__      (owns database & schema objects; NOLOGIN)
--        __GEOBAL_MIGRATOR_ROLE__   (runs Alembic DDL migrations; LOGIN)
--        __GEOBAL_API_ROLE__        (FastAPI runtime DML only; LOGIN)
--        __GEOBAL_WORKER_ROLE__     (Background worker DML only; LOGIN)
--        __GEOBAL_READONLY_ROLE__   (Reporting/analytics read-only; LOGIN)
--        __GEOBAL_BACKUP_ROLE__     (Logical pg_dump read-only; LOGIN)
--   2. NEVER hardcode passwords in this file. Provision passwords out-of-band
--      via your secret manager, IAM DB auth, or interactive psql \password.
--   3. Execute extensions (postgis, pgcrypto) under a DBA/admin role once per
--      database, NOT under runtime or migration roles.
--   4. Review and approve under Phase 19 governance (DR-005 / INF-001) before
--      applying to staging or production.
-- ============================================================================

-- 1. Create roles (least-privilege, no superuser, no implicit inheritance)
CREATE ROLE __GEOBAL_OWNER_ROLE__ NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION;
CREATE ROLE __GEOBAL_MIGRATOR_ROLE__ LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION CONNECTION LIMIT 5;
CREATE ROLE __GEOBAL_API_ROLE__ LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION CONNECTION LIMIT 40;
CREATE ROLE __GEOBAL_WORKER_ROLE__ LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION CONNECTION LIMIT 10;
CREATE ROLE __GEOBAL_READONLY_ROLE__ LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION CONNECTION LIMIT 5;
CREATE ROLE __GEOBAL_BACKUP_ROLE__ LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION CONNECTION LIMIT 2;

-- Migrator may assume object owner only for DDL execution (manual SET ROLE)
GRANT __GEOBAL_OWNER_ROLE__ TO __GEOBAL_MIGRATOR_ROLE__;

-- 2. Lock down public schema creation (PostgreSQL 15+ hardened default)
REVOKE ALL ON DATABASE __GEOBAL_DB__ FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT CONNECT ON DATABASE __GEOBAL_DB__ TO
    __GEOBAL_MIGRATOR_ROLE__,
    __GEOBAL_API_ROLE__,
    __GEOBAL_WORKER_ROLE__,
    __GEOBAL_READONLY_ROLE__,
    __GEOBAL_BACKUP_ROLE__;

GRANT USAGE ON SCHEMA public TO
    __GEOBAL_OWNER_ROLE__,
    __GEOBAL_MIGRATOR_ROLE__,
    __GEOBAL_API_ROLE__,
    __GEOBAL_WORKER_ROLE__,
    __GEOBAL_READONLY_ROLE__,
    __GEOBAL_BACKUP_ROLE__;

GRANT CREATE ON SCHEMA public TO __GEOBAL_OWNER_ROLE__;

-- 3. Extensions (DBA/admin executes once; extensions remain owned by DBA/postgres)
-- CREATE EXTENSION IF NOT EXISTS postgis;
-- CREATE EXTENSION IF NOT EXISTS pgcrypto;
-- Allow application/worker/readonly/backup roles to read PostGIS CRS catalog
GRANT SELECT ON TABLE public.spatial_ref_sys TO
    __GEOBAL_API_ROLE__,
    __GEOBAL_WORKER_ROLE__,
    __GEOBAL_READONLY_ROLE__,
    __GEOBAL_BACKUP_ROLE__;

-- 4. Runtime API privileges (DML only — NO DDL, NO TRUNCATE, NO REFERENCES)
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO __GEOBAL_API_ROLE__;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO __GEOBAL_API_ROLE__;

-- 5. Background worker privileges (DML only — scope further to operational tables in prod)
-- Recommended table-scoped restriction after schema review:
--   account_deletion_requests, audit_logs, crop_images, farms, fields,
--   idempotency_records, observations, users
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO __GEOBAL_WORKER_ROLE__;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO __GEOBAL_WORKER_ROLE__;

-- 6. Read-only reporting/analytics & logical backup roles
GRANT SELECT ON ALL TABLES IN SCHEMA public TO __GEOBAL_READONLY_ROLE__;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO __GEOBAL_READONLY_ROLE__;

GRANT SELECT ON ALL TABLES IN SCHEMA public TO __GEOBAL_BACKUP_ROLE__;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO __GEOBAL_BACKUP_ROLE__;

-- 7. Default privileges for future tables/sequences created by __GEOBAL_OWNER_ROLE__
ALTER DEFAULT PRIVILEGES FOR ROLE __GEOBAL_OWNER_ROLE__ IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO __GEOBAL_API_ROLE__, __GEOBAL_WORKER_ROLE__;
ALTER DEFAULT PRIVILEGES FOR ROLE __GEOBAL_OWNER_ROLE__ IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO __GEOBAL_API_ROLE__, __GEOBAL_WORKER_ROLE__;
ALTER DEFAULT PRIVILEGES FOR ROLE __GEOBAL_OWNER_ROLE__ IN SCHEMA public
    GRANT SELECT ON TABLES TO __GEOBAL_READONLY_ROLE__, __GEOBAL_BACKUP_ROLE__;
ALTER DEFAULT PRIVILEGES FOR ROLE __GEOBAL_OWNER_ROLE__ IN SCHEMA public
    GRANT SELECT ON SEQUENCES TO __GEOBAL_READONLY_ROLE__, __GEOBAL_BACKUP_ROLE__;

-- 8. Post-restore ownership reassignment snippet (run ONLY after pg_restore --no-owner --no-acl)
-- Example: reassign non-extension application objects in public to __GEOBAL_OWNER_ROLE__,
-- then re-apply sections 2–7 above. Do NOT attempt to change PostGIS extension ownership.
-- DO $$
-- DECLARE r RECORD;
-- BEGIN
--   FOR r IN
--     SELECT c.relname
--     FROM pg_class c
--     JOIN pg_namespace n ON n.oid = c.relnamespace
--     LEFT JOIN pg_depend d ON d.objid = c.oid AND d.deptype = 'e'
--     WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm', 'S') AND d.objid IS NULL
--   LOOP
--     EXECUTE format('ALTER TABLE public.%I OWNER TO __GEOBAL_OWNER_ROLE__', r.relname);
--   END LOOP;
-- END $$;

-- 9. Validation queries (read-only audit after applying grants)
SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolinherit, rolcanlogin, rolconnlimit
FROM pg_roles
WHERE rolname IN (
    '__GEOBAL_OWNER_ROLE__',
    '__GEOBAL_MIGRATOR_ROLE__',
    '__GEOBAL_API_ROLE__',
    '__GEOBAL_WORKER_ROLE__',
    '__GEOBAL_READONLY_ROLE__',
    '__GEOBAL_BACKUP_ROLE__'
)
ORDER BY rolname;

SELECT
    has_schema_privilege('__GEOBAL_API_ROLE__', 'public', 'CREATE') AS api_can_create_public,
    has_table_privilege('__GEOBAL_READONLY_ROLE__', 'public.users', 'INSERT') AS ro_can_insert_users,
    has_table_privilege('__GEOBAL_BACKUP_ROLE__', 'public.users', 'DELETE') AS backup_can_delete_users,
    has_table_privilege('__GEOBAL_API_ROLE__', 'public.spatial_ref_sys', 'SELECT') AS api_can_read_srid;
