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
    try {
      const auth = await getNexusAuthHeaders();
      const headers: Record<string, string> = {
        "Content-Type": "application/json",
        ...auth,
      };
      const body: Record<string, unknown> = {
        campaign_ids: Array.from(selected),
        target_markets: ["MELI"],
      };
      if (!auth.Authorization) body.user_id = userId;
      const res = await fetch("/api/nexus/campaign/publish/bulk", {
        method: "POST",
        headers,
        body: JSON.stringify(body),
      });
      const text = await res.text();
      if (!res.ok) throw new Error(text || res.statusText);
      const json = JSON.parse(text) as BulkPublishResponse;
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
      if (json.ok > 0) clearSelection();
    } catch (e) {
      setBulkMessage(e instanceof Error ? e.message : "Erro na publicação em lote.");
    } finally {
      setBulkLoading(false);
    }
  }, [userId, selected, clearSelection]);

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Campanhas</h1>
          <p className="text-sm text-muted-foreground">
            Gerencie anúncios gerados com os 7 pecados. Selecione várias linhas para publicar no Meli em lote (API com token MELI).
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
                  <Progress indeterminate aria-label="Publicação em lote em curso" />
                  <p className="text-xs text-muted-foreground">
                    A publicar {selected.size}{" "}
                    {selected.size === 1 ? "campanha" : "campanhas"} nos marketplaces configurados…
                  </p>
                </div>
              ) : null}
              {bulkMessage ? (
                <p className="text-sm text-muted-foreground whitespace-pre-wrap">
                  {bulkMessage}
                </p>
              ) : null}
              {rows.map((c) => {
                const primary =
                  c.strategy?.cognitive_arbitrage?.pecado_primario ?? null;
                return (
                  <div
                    key={c.campaign_id}
                    className="flex gap-2 rounded-lg border border-border/80 bg-muted/20"
                  >
                    <label className="flex shrink-0 cursor-pointer items-start py-3 pl-3">
                      <input
                        type="checkbox"
                        className="mt-0.5 size-4 shrink-0 rounded border-input"
                        checked={selected.has(c.campaign_id)}
                        onChange={() => toggleSelected(c.campaign_id)}
                      />
                    </label>
                    <Link
                      href={`/campaigns/${c.campaign_id}`}
                      className="min-w-0 flex-1 py-3 pr-3 hover:bg-muted/30"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-sm font-medium truncate">
                              {c.product?.name ?? `Campanha #${c.campaign_id}`}
                            </span>
                            {primary ? (
                              <Badge variant="outline" className="font-normal">
                                {primary}
                              </Badge>
                            ) : null}
                            {c.status ? (
                              <Badge variant="secondary" className="font-normal">
                                {c.status}
                              </Badge>
                            ) : null}
                          </div>
                          <div className="mt-1 text-xs text-muted-foreground">
                            #{c.campaign_id}
                            {c.persisted_at
                              ? ` • ${new Date(c.persisted_at).toLocaleString(
                                  "pt-BR",
                                  { dateStyle: "short", timeStyle: "short" },
                                )}`
                              : ""}
                          </div>
                        </div>
                        <span className="text-xs text-muted-foreground">
                          Abrir
                        </span>
                      </div>
                    </Link>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
