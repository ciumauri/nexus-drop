"use client";

import { useEffect, useState } from "react";
import type { RealtimeChannel } from "@supabase/supabase-js";
import { getSupabaseBrowser } from "@/lib/supabase/client";

export type ActivityLogLevel = "info" | "success" | "warning" | "error";

export type ActivityLog = {
  id: string;
  user_id: string;
  level: ActivityLogLevel;
  message: string;
  metadata: Record<string, unknown> | null;
  created_at: string;
};

/**
 * Histórico + INSERT em tempo real na tabela public.activity_logs (Supabase).
 * Exige RLS e, para Realtime, publicação da tabela (ver docs/supabase/activity_logs.sql).
 */
export function useNexusRealtime(userId: string | null | undefined) {
  const [logs, setLogs] = useState<ActivityLog[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!userId) {
      queueMicrotask(() => {
        setLogs([]);
        setError(null);
      });
      return;
    }

    const supabase = getSupabaseBrowser();
    if (!supabase) {
      queueMicrotask(() => {
        setLogs([]);
        setError("Supabase não configurado");
      });
      return;
    }

    let channel: RealtimeChannel | undefined;
    let cancelled = false;

    const run = async () => {
      const { data, error: qErr } = await supabase
        .from("activity_logs")
        .select("*")
        .eq("user_id", userId)
        .order("created_at", { ascending: false })
        .limit(20);

      if (cancelled) return;
      if (qErr) {
        queueMicrotask(() => {
          setError(qErr.message);
          setLogs([]);
        });
        return;
      }
      queueMicrotask(() => {
        setError(null);
        setLogs((data as ActivityLog[]) ?? []);
      });

      channel = supabase
        .channel(`activity_logs:${userId}`)
        .on(
          "postgres_changes",
          {
            event: "INSERT",
            schema: "public",
            table: "activity_logs",
            filter: `user_id=eq.${userId}`,
          },
          (payload) => {
            const row = payload.new as ActivityLog;
            setLogs((prev) => [row, ...prev].slice(0, 20));
          },
        )
        .subscribe();
    };

    void run();

    return () => {
      cancelled = true;
      if (channel) supabase.removeChannel(channel);
    };
  }, [userId]);

  return { logs, error };
}
