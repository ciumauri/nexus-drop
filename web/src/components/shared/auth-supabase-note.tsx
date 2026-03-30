"use client";

import { isSupabaseConfigured } from "@/lib/supabase/client";

export function AuthSupabaseNote() {
  if (isSupabaseConfigured()) {
    return null;
  }
  return (
    <p className="rounded-md border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
      Defina NEXT_PUBLIC_SUPABASE_URL e NEXT_PUBLIC_SUPABASE_ANON_KEY. Ver
      docs/SAAS.md.
    </p>
  );
}
