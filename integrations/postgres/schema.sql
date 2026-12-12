-- Optional schema prototype, not wired to local SQLite API. Run as migration owner.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS utility_documents (
  tenant_id text NOT NULL, document_id text NOT NULL, content text NOT NULL,
  embedding vector(384), PRIMARY KEY (tenant_id, document_id)
);
ALTER TABLE utility_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE utility_documents FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_documents ON utility_documents USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
-- Use a non-owner role without BYPASSRLS; set tenant from verified identity via
-- transaction-local set_config('app.tenant_id', :verified_tenant, true).
-- Bind query parameters, use one transaction, and never accept tenant from model output.
CREATE INDEX IF NOT EXISTS utility_documents_fts ON utility_documents USING gin(to_tsvector('english',content));
