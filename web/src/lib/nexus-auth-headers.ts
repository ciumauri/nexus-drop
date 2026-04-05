import { getSupabaseBrowser } from "@/lib/supabase/client";

/**
 * Authorization Bearer para o proxy `/api/nexus/*` quando a API exige JWT (SUPABASE_JWT_SECRET).
 *
 * Chamadas concorrentes no mesmo arranque partilham uma única `getSession()` (menos latência nas telas).
 */
let _sessionHeadersInFlight: Promise<Record<string, string>> | null = null;

export async function getNexusAuthHeaders(): Promise<Record<string, string>> {
  if (!_sessionHeadersInFlight) {
    _sessionHeadersInFlight = (async (): Promise<Record<string, string>> => {
      const sb = getSupabaseBrowser();
      if (!sb) return {};
      const { data } = await sb.auth.getSession();
      const t = data.session?.access_token;
      if (!t) return {};
      return { Authorization: `Bearer ${t}` };
    })();
  }
  const p = _sessionHeadersInFlight;
  try {
    return await p;
  } finally {
    if (_sessionHeadersInFlight === p) {
      _sessionHeadersInFlight = null;
    }
  }
}
