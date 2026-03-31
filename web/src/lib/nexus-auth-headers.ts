import { getSupabaseBrowser } from "@/lib/supabase/client";

/**
 * Authorization Bearer para o proxy `/api/nexus/*` quando a API exige JWT (SUPABASE_JWT_SECRET).
 */
export async function getNexusAuthHeaders(): Promise<Record<string, string>> {
  const sb = getSupabaseBrowser();
  if (!sb) return {};
  const { data } = await sb.auth.getSession();
  const t = data.session?.access_token;
  if (!t) return {};
  return { Authorization: `Bearer ${t}` };
}
