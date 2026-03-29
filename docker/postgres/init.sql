-- Nexus Drop Database Initialization
-- This script runs when the PostgreSQL container starts for the first time

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Create indexes for performance (these will be created by Alembic too)
-- CREATE INDEX IF NOT EXISTS idx_products_name ON products USING gin(name gin_trgm_ops);
-- CREATE INDEX IF NOT EXISTS idx_campaigns_status ON campaigns(status);
-- CREATE INDEX IF NOT EXISTS idx_publications_marketplace ON publications(marketplace);

-- Set default permissions
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO nexus_admin;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO nexus_admin;
