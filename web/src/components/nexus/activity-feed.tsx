"use client";

import { ScrollArea } from "@/components/ui/scroll-area";
import { Badge } from "@/components/ui/badge";
import { AlertCircle, CheckCircle2, ShieldAlert, Zap } from "lucide-react";
import type { ActivityLog } from "@/hooks/use-nexus-realtime";

function LevelIcon({ level }: { level: ActivityLog["level"] }) {
  switch (level) {
    case "success":
      return <CheckCircle2 className="mt-1 size-4 shrink-0 text-green-500" />;
    case "warning":
      return <ShieldAlert className="mt-1 size-4 shrink-0 text-amber-500" />;
    case "error":
      return <AlertCircle className="mt-1 size-4 shrink-0 text-red-500" />;
    default:
      return <Zap className="mt-1 size-4 shrink-0 text-blue-500" />;
  }
}

export function ActivityFeed({
  logs,
  error,
  emptyHint,
}: {
  logs: ActivityLog[];
  error: string | null;
  emptyHint?: string;
}) {
  if (error) {
    return (
      <p className="text-sm text-muted-foreground">
        Feed indisponível: {error}. Execute{" "}
        <code className="rounded bg-muted px-1 text-xs">docs/supabase/activity_logs.sql</code> e
        ative Realtime na tabela.
      </p>
    );
  }
  if (logs.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        {emptyHint ?? "Sem atividade recente. Gere uma campanha (com user_id) para ver eventos aqui."}
      </p>
    );
  }
  return (
    <ScrollArea className="h-[320px] w-full rounded-md border border-border/60 bg-card/50 p-3">
      <div className="space-y-4 pr-3">
        {logs.map((log) => {
          const sin =
            log.metadata && typeof log.metadata === "object" && "sin" in log.metadata
              ? String(log.metadata.sin)
              : "";
          return (
            <div
              key={log.id}
              className="flex items-start gap-3 border-b border-border/50 pb-3 text-sm last:border-0"
            >
              <LevelIcon level={log.level} />
              <div className="min-w-0 flex-1">
                <p className="font-medium leading-snug text-foreground">{log.message}</p>
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <span className="text-xs text-muted-foreground">
                    {new Date(log.created_at).toLocaleString()}
                  </span>
                  {sin ? (
                    <Badge variant="outline" className="text-[10px] uppercase">
                      {sin}
                    </Badge>
                  ) : null}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </ScrollArea>
  );
}
