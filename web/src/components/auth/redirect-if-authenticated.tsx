"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  getSupabaseBrowser,
  isSupabaseConfigured,
} from "@/lib/supabase/client";

export function RedirectIfAuthenticated({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const configured = isSupabaseConfigured();

  useEffect(() => {
    if (!configured) {
      setReady(true);
      return;
    }
    const supabase = getSupabaseBrowser();
    if (!supabase) {
      setReady(true);
      return;
    }

    let cancelled = false;

    function finishNoSession() {
      if (!cancelled) setReady(true);
    }

    supabase.auth.getSession().then(({ data: { session } }) => {
      if (cancelled) return;
      if (session) {
        router.replace("/dashboard");
        return;
      }
      finishNoSession();
    });

    const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
      if (session) router.replace("/dashboard");
    });

    return () => {
      cancelled = true;
      sub.subscription.unsubscribe();
    };
  }, [router, configured]);

  if (!configured) return <>{children}</>;
  if (!ready) {
    return (
      <div
        className="flex min-h-[240px] items-center justify-center text-sm text-muted-foreground"
        aria-busy="true"
      >
        A carregar…
      </div>
    );
  }
  return <>{children}</>;
}
