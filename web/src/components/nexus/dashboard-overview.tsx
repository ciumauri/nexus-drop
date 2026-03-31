"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { getSupabaseBrowser, isSupabaseConfigured } from "@/lib/supabase/client";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
import { useNexusRealtime } from "@/hooks/use-nexus-realtime";
import { ActivityFeed } from "@/components/nexus/activity-feed";

type TenantSummary = {
  campaign_count: number;
  product_count: number;
  publication_count: number;
};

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

export function DashboardOverview() {
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [summary, setSummary] = useState<TenantSummary | null>(null);
  const [recent, setRecent] = useState<CampaignListItem[] | null>(null);
  const [statsError, setStatsError] = useState<string | null>(null);
  const { logs, error } = useNexusRealtime(userId);
  const showStatsSkeleton = Boolean(userId && summary === null && !statsError);

  useEffect(() => {
    const sb = getSupabaseBrowser();
    if (!isSupabaseConfigured() || !sb) {
      queueMicrotask(() => setUserId(null));
      return;
    }
    void sb.auth.getSession().then(({ data }) => {
      queueMicrotask(() => setUserId(data.session?.user.id ?? null));
    });
    const { data: sub } = sb.auth.onAuthStateChange((_e, session) => {
      queueMicrotask(() => setUserId(session?.user.id ?? null));
    });
    return () => sub.subscription.unsubscribe();
  }, []);

  useEffect(() => {
    let cancelled = false;
    if (userId === undefined) {
      queueMicrotask(() => {
        setSummary(null);
        setRecent(null);
      });
      return () => {
        cancelled = true;
      };
    }
    if (!userId) {
      queueMicrotask(() => {
        setSummary(null);
        setRecent([]);
        setStatsError(null);
      });
      return () => {
        cancelled = true;
      };
    }
    queueMicrotask(() => {
      setStatsError(null);
      setSummary(null);
      setRecent(null);
    });
    void (async () => {
      try {
        const auth = await getNexusAuthHeaders();
        const q = `user_id=${encodeURIComponent(userId)}`;
        const [sRes, cRes] = await Promise.all([
          fetch(`/api/nexus/tenant/summary?${q}`, { headers: { ...auth } }),
          fetch(`/api/nexus/campaign/list?limit=5&${q}`, { headers: { ...auth } }),
        ]);
        if (!sRes.ok) throw new Error(await sRes.text());
        if (!cRes.ok) throw new Error(await cRes.text());
        const sJson = (await sRes.json()) as TenantSummary;
        const cJson = (await cRes.json()) as CampaignListItem[];
        if (cancelled) return;
        setSummary(sJson);
        setRecent(Array.isArray(cJson) ? cJson : []);
      } catch (e) {
        if (cancelled) return;
        setSummary(null);
        setRecent([]);
        setStatsError(e instanceof Error ? e.message : "Erro ao carregar resumo.");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [userId]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Dashboard</h1>
        <p className="text-sm text-muted-foreground">
          Resumo da tua conta (PostgreSQL via API). Gráficos de série quando houver métricas agregadas.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Campanhas</CardDescription>
            <CardTitle className="text-2xl tabular-nums">
              {showStatsSkeleton ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                (summary?.campaign_count ?? 0).toLocaleString("pt-BR")
              )}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Produtos</CardDescription>
            <CardTitle className="text-2xl tabular-nums">
              {showStatsSkeleton ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                (summary?.product_count ?? 0).toLocaleString("pt-BR")
              )}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Publicações</CardDescription>
            <CardTitle className="text-2xl tabular-nums">
              {showStatsSkeleton ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                (summary?.publication_count ?? 0).toLocaleString("pt-BR")
              )}
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      {statsError ? (
        <p className="text-sm text-destructive whitespace-pre-wrap">{statsError}</p>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Volume de arbitragem</CardTitle>
          <CardDescription>
            Ainda sem série temporal agregada — os números em cima vêm das contagens por tenant.
          </CardDescription>
        </CardHeader>
        <CardContent className="min-h-[120px] flex items-center justify-center rounded-md border border-dashed border-border/70 bg-muted/20">
          <p className="text-sm text-muted-foreground text-center px-4">
            Quando existirem métricas por dia (vendas, anúncios), o gráfico será alimentado aqui.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Atividade recente</CardTitle>
          <CardDescription>
            Geração e publicação (Supabase). Realtime opcional na tabela activity_logs.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {userId === undefined ? (
            <p className="text-sm text-muted-foreground">A carregar…</p>
          ) : !userId ? (
            <p className="text-sm text-muted-foreground">Inicie sessão para ver o feed.</p>
          ) : (
            <ActivityFeed logs={logs} error={error} />
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Campanhas recentes</CardTitle>
          <CardDescription>Últimas cinco campanhas persistidas</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {userId === undefined ? (
            <p className="text-sm text-muted-foreground">A carregar…</p>
          ) : !userId ? (
            <p className="text-sm text-muted-foreground">Inicie sessão para ver campanhas.</p>
          ) : recent === null ? (
            <div className="space-y-2">
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
            </div>
          ) : recent.length === 0 && !statsError ? (
            <p className="text-sm text-muted-foreground">Nenhuma campanha ainda.</p>
          ) : statsError ? null : (
            recent.map((c) => {
              const primary = c.strategy?.cognitive_arbitrage?.pecado_primario ?? null;
              return (
                <Link
                  key={c.campaign_id}
                  href={`/campaigns/${c.campaign_id}`}
                  className="flex items-center justify-between rounded-lg border border-border/60 px-3 py-2 hover:bg-muted/30"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-medium truncate">
                      {c.product?.name ?? `Campanha #${c.campaign_id}`}
                    </p>
                    <p className="text-xs text-muted-foreground truncate">
                      {primary ?? "—"}
                      {c.persisted_at
                        ? ` • ${new Date(c.persisted_at).toLocaleString("pt-BR", {
                            dateStyle: "short",
                            timeStyle: "short",
                          })}`
                        : ""}
                    </p>
                  </div>
                  {c.status ? (
                    <Badge variant="secondary" className="shrink-0">
                      {c.status}
                    </Badge>
                  ) : null}
                </Link>
              );
            })
          )}
        </CardContent>
      </Card>
    </div>
  );
}
