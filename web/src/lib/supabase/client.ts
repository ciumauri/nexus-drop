import { createClient, type SupabaseClient } from "@supabase/supabase-js";

const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

/** True quando as variáveis públicas do Supabase estão definidas (build/runtime). */
export function isSupabaseConfigured(): boolean {
  return Boolean(url && anonKey);
}

/**
 * Cliente no browser. Retorna `null` se env não estiver configurada (dev local sem SaaS).
 */
export function getSupabaseBrowser(): SupabaseClient | null {
  if (!url || !anonKey) return null;
  return createClient(url, anonKey);
}
