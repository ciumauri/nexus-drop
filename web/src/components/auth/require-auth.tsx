"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Skeleton } from "@/components/ui/skeleton";
import {
  getSupabaseBrowser,
  isSupabaseConfigured,
} from "@/lib/supabase/client";

export function RequireAuth({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [state, setState] = useState<"loading" | "ok" | "unauth">("loading");
  const configured = isSupabaseConfigured();

  useEffect(() => {
    if (!configured) {
      setState("ok");
      return;
    }
    const supabase = getSupabaseBrowser();
    if (!supabase) {
      setState("ok");
      return;
    }

    supabase.auth.getSession().then(({ data: { session } }) => {
      if (!session) {
        router.replace("/login");
        setState("unauth");
      } else {
        setState("ok");
      }
    });

    const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
      if (!session) {
        router.replace("/login");
        setState("unauth");
      } else {
        setState("ok");
      }
    });

    return () => sub.subscription.unsubscribe();
  }, [router, configured]);

  if (!configured || state === "ok") return <>{children}</>;
  if (state === "loading") {
    return (
      <div className="flex min-h-svh flex-col items-center justify-center gap-3 bg-background p-6">
        <Skeleton className="h-10 w-56" />
        <Skeleton className="h-4 w-40" />
      </div>
    );
  }
  return null;
}
