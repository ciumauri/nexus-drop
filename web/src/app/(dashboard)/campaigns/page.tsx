"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Progress } from "@/components/ui/progress";
import { getSupabaseBrowser } from "@/lib/supabase/client";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
import { CampaignsDataTable } from "@/components/nexus/campaigns-data-table";
import {
  newBulkIdempotencyKey,
  postPublishBulkWithQueue,
} from "@/lib/nexus-bulk-async";
import { toast } from "sonner";

type CampaignListItem = {
  campaign_id: number;
  persisted_at?: string | null;
  status?: string | null;
  product: {
    name?: string;
    cost_usd?: number;
    prices?: Record<string, number>;
    aliexpress_url?: string | null;
  };
  strategy?: {
    cognitive_arbitrage?: { pecado_primario?: string };
  };
};

type BulkPublishItem = {
  campaign_id: number;
  success: boolean;
  error?: string | null;
  marketplaces_attempted?: number;
  marketplaces_ok?: number;
};

type BulkPublishResponse = {
  results: BulkPublishItem[];
  total: number;
  ok: number;
};

export default function CampaignsPage() {
  const [data, setData] = useState<CampaignListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  // undefined = carregando sessão; null = sem sessão
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [selected, setSelected] = useState<Set<number>>(() => new Set());
  const [bulkLoading, setBulkLoading] = useState(false);
  const [bulkMessage, setBulkMessage] = useState<string | null>(null);
  const [bulkTaskProgress, setBulkTaskProgress] = useState<{
    percent: number;
    detail: string;
  } | null>(null);

  useEffect(() => {
    const supabase = getSupabaseBrowser();
    if (!supabase) {
      queueMicrotask(() => setUserId(null));
      return;
    }
    supabase.auth.getSession().then(({ data: { session } }) => {
      setUserId(session?.user?.id ?? null);
    });
    const { data: sub } = supabase.auth.onAuthStateChange((_e, session) => {
      setUserId(session?.user?.id ?? null);
    });
    return () => sub.subscription.unsubscribe();
  }, []);

  useEffect(() => {
    let cancelled = false;
    // limpar erro só quando iniciamos um fetch de verdade (evita lint "setState no effect" síncrono)
    if (userId === undefined) {
      queueMicrotask(() => setData(null));
      return () => {
        cancelled = true;
      };
    }
    if (!userId) {
      queueMicrotask(() => {
        setData([]);
        setSelected(new Set());
        setBulkMessage(null);
      });
      return () => {
        cancelled = true;
      };
    }
    queueMicrotask(() => setError(null));
    void (async () => {
      try {
        const auth = await getNexusAuthHeaders();
        const r = await fetch(
          `/api/nexus/campaign/list?limit=50&user_id=${encodeURIComponent(userId)}`,
          { headers: { ...auth } },
        );
        if (!r.ok) throw new Error(await r.text());
        const rows = (await r.json()) as CampaignListItem[];
        if (cancelled) return;
        setData(Array.isArray(rows) ? rows : []);
      } catch (e) {
        if (cancelled) return;
        setData([]);
        setError(e instanceof Error ? e.message : "Erro ao carregar campanhas.");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [userId]);

  const rows = useMemo(() => data ?? [], [data]);

  const toggleSelected = useCallback((id: number) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }, []);

  const selectAllCampaigns = useCallback(() => {
    setSelected(new Set(rows.map((r) => r.campaign_id)));
  }, [rows]);

  const clearSelection = useCallback(() => setSelected(new Set()), []);

  const runBulkPublish = useCallback(async () => {
    if (!userId || selected.size === 0) return;
    setBulkLoading(true);
    setBulkMessage(null);
    setBulkTaskProgress(null);
    const idempotencyKey = newBulkIdempotencyKey();
    try {
      const auth = await getNexusAuthHeaders();
      const json = await postPublishBulkWithQueue({
        headers: auth,
        body: {
          campaign_ids: Array.from(selected),
          target_markets: ["MELI"],
        },
        userId,
        idempotencyKey,
        onProgress: (snap) => {
          if (snap.progress != null) {
            const detail =
              snap.current != null && snap.total != null
                ? `${snap.current}/${snap.total} campanhas • ${snap.state}`
                : snap.state;
            setBulkTaskProgress({ percent: snap.progress, detail });
          }
        },
      });
      const failed = (json.results ?? []).filter((r) => !r.success);
      const lines: string[] = [
        `Publicação em lote: ${json.ok}/${json.total} campanhas com sucesso em todos os marketplaces tentados.`,
      ];
      const maxErr = 10;
      for (const r of failed.slice(0, maxErr)) {
        lines.push(
          `#${r.campaign_id}: ${r.error ?? "erro"} (${r.marketplaces_ok ?? 0}/${r.marketplaces_attempted ?? 0} OK)`,
        );
      }
      if (failed.length > maxErr) {
        lines.push(`… e mais ${failed.length - maxErr} falha(s).`);
      }
      setBulkMessage(lines.join("\n"));
      if (json.ok > 0 && failed.length === 0) {
        toast.success(`${json.ok} campanha(s) publicada(s).`);
      } else if (json.ok > 0) {
        toast.warning(`${json.ok}/${json.total} publicadas; há falhas.`, {
          description: failed
            .slice(0, 2)
            .map((r) => `#${r.campaign_id}: ${r.error ?? "erro"}`)
            .join(" · "),
        });
      } else if (json.total > 0) {
        toast.error("Nenhuma publicação concluída com sucesso.");
      }
      if (json.ok > 0) clearSelection();
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Erro na publicação em lote.";
      setBulkMessage(msg);
      toast.error(msg);
    } finally {
      setBulkLoading(false);
      setBulkTaskProgress(null);
    }
  }, [userId, selected, clearSelection]);

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Campanhas</h1>
          <p className="text-sm text-muted-foreground">
            Tabela com filtro e ordenação. Publicação em lote com Celery mostra progresso por campanha. Requer token MELI na API.
          </p>
        </div>
        <Link href="/campaigns/new">
          <Button>Nova campanha</Button>
        </Link>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            Lista
            {data ? (
              <Badge variant="secondary" className="font-normal">
                {rows.length}
              </Badge>
            ) : null}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {!data ? (
            <div className="space-y-2">
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
            </div>
          ) : error ? (
            <p className="text-sm text-destructive whitespace-pre-wrap">
              {error}
            </p>
          ) : rows.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Nenhuma campanha encontrada ainda.
            </p>
          ) : (
            <div className="grid gap-2">
              <div className="flex flex-wrap items-center gap-2 border-b border-border/60 pb-3">
                <Button type="button" variant="secondary" size="sm" onClick={selectAllCampaigns}>
                  Selecionar todas
                </Button>
                <Button type="button" variant="ghost" size="sm" onClick={clearSelection}>
                  Limpar
                </Button>
                <Button
                  type="button"
                  size="sm"
                  disabled={bulkLoading || selected.size === 0}
                  onClick={() => void runBulkPublish()}
                >
                  {bulkLoading ? "A publicar…" : `Publicar no Meli (${selected.size})`}
                </Button>
              </div>
              {bulkLoading ? (
                <div className="space-y-1">
                  {bulkTaskProgress != null ? (
                    <Progress
                      value={bulkTaskProgress.percent}
                      aria-label="Progresso da publicação em lote"
                    />
                  ) : (
                    <Progress indeterminate aria-label="Publicação em lote em curso" />
                  )}
                  <p className="text-xs text-muted-foreground">
                    {bulkTaskProgress != null
                      ? bulkTaskProgress.detail
                      : `A publicar ${selected.size} ${selected.size === 1 ? "campanha" : "campanhas"}…`}
                  </p>
                </div>
              ) : null}
              {bulkMessage ? (
                <p className="text-sm text-muted-foreground whitespace-pre-wrap">
                  {bulkMessage}
                </p>
              ) : null}
              <CampaignsDataTable data={rows} selected={selected} onToggle={toggleSelected} />
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
