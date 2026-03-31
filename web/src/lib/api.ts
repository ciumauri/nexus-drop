/** Base da API FastAPI vista pelo browser (ex.: http://localhost:9000). */
export function getPublicApiBase(): string {
  const base = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:9000";
  return base.replace(/\/$/, "");
}

/**
 * Proxy `/api/nexus/*` → backend. No Docker, use NEXUS_API_INTERNAL_URL=http://api:8000.
 */
export function getInternalApiBase(): string {
  const internal = process.env.NEXUS_API_INTERNAL_URL;
  if (internal) return internal.replace(/\/$/, "");
  return getPublicApiBase();
}
