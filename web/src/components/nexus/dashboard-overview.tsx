"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { getSupabaseBrowser, isSupabaseConfigured } from "@/lib/supabase/client";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
import { useNexusRealtime } from "@/hooks/use-nexus-realtime";
import { ActivityFeed } from "@/components/nexus/activity-feed";
import { IntegrationsOnboardingDialog } from "@/components/nexus/integrations-onboarding-dialog";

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

type TenantDailyMetrics = {
  days: number;
  series: {
    date: string;
    campaigns_created: number;
    publications_created: number;
  }[];
};

type ChartRow = {
  label: string;
  campanhas: number;
  publicacoes: number;
};

type ProductCognitiveSelection = {
  pecado_primario?: string;
  justificativa?: string;
  temperatura_copy?: number;
  selector_llm?: boolean;
} | null;

type MinedProductRow = {
  /** AM-5: fila dedicada; classificar exige product_id > 0 */
  opportunity_id?: number;
  product_id: number;
  name: string;
  cost_usd?: number | null;
  listing_price_brl?: number | null;
  source?: string | null;
  external_url?: string | null;
  mined_at?: string | null;
  aliexpress_url?: string | null;
  cognitive_selection?: ProductCognitiveSelection;
  opportunity_status?: string | null;
};

type MarginGuardLast = {
  updated_at: string;
  threshold_pct: number | null;
  thin_margin_count: number;
  preview_rows: Record<string, unknown>[];
  margin_policy_violations: number | null;
};

type PublicationRecentRow = {
  publication_id: number;
  campaign_id: number;
  product_id: number;
  marketplace: string;
  marketplace_listing_id?: string | null;
  url?: string | null;
  success: boolean;
  created_at?: string | null;
  cost_usd: number;
  listing_prices?: Record<string, number> | null;
  implied_margin_pct_usd?: number | null;
  below_margin_threshold?: boolean | null;
};

type TenantPublicationsRecent = {
  threshold_pct: number;
  rows: PublicationRecentRow[];
};

/** Subconjunto do `Session` do Supabase (evita import só para tipos em ambientes sem resolver `node_modules/web`). */
type SupabaseSessionShort = { user: { id: string } } | null;

type TenantDailySeriesPoint = TenantDailyMetrics["series"][number];

function formatDayLabel(isoDate: string): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  if (!y || !m || !d) return isoDate;
  return `${String(d).padStart(2, "0")}/${String(m).padStart(2, "0")}`;
}

function isOpenOpportunitySelectable(p: MinedProductRow): boolean {
  return (
    p.opportunity_id != null &&
    p.opportunity_id > 0 &&
    (p.opportunity_status === "open" || p.opportunity_status == null)
  );
}

export function DashboardOverview() {
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [summary, setSummary] = useState<TenantSummary | null>(null);
  const [recent, setRecent] = useState<CampaignListItem[] | null>(null);
  const [dailyMetrics, setDailyMetrics] = useState<TenantDailyMetrics | null>(null);
  const [statsError, setStatsError] = useState<string | null>(null);
  const [minedProducts, setMinedProducts] = useState<MinedProductRow[] | null>(null);
  const [minedError, setMinedError] = useState<string | null>(null);
  const [cognitiveBusyId, setCognitiveBusyId] = useState<number | null>(null);
  const [opportunityBusyId, setOpportunityBusyId] = useState<number | null>(null);
  const [oppBulkBusy, setOppBulkBusy] = useState(false);
  const [selectedOppIds, setSelectedOppIds] = useState<Set<number>>(() => new Set());
  const [marginGuard, setMarginGuard] = useState<MarginGuardLast | null>(null);
  const [marginGuardReady, setMarginGuardReady] = useState(false);
  const [pubsRecent, setPubsRecent] = useState<TenantPublicationsRecent | null>(null);
  const [pubsRecentErr, setPubsRecentErr] = useState<string | null>(null);
  const { logs, error } = useNexusRealtime(userId);
  const showStatsSkeleton = Boolean(userId && summary === null && !statsError);
  const showChartSkeleton = Boolean(userId && dailyMetrics === null && !statsError);

  const chartData = useMemo((): ChartRow[] => {
    const s = dailyMetrics?.series;
    if (!s?.length) return [];
    return s.map((p: TenantDailySeriesPoint) => ({
      label: formatDayLabel(p.date),
      campanhas: p.campaigns_created,
      publicacoes: p.publications_created,
    }));
  }, [dailyMetrics]);

  useEffect(() => {
    const sb = getSupabaseBrowser();
    if (!isSupabaseConfigured() || !sb) {
      queueMicrotask(() => setUserId(null));
      return;
    }
    void sb.auth.getSession().then((res: { data: { session: SupabaseSessionShort } }) => {
      queueMicrotask(() => setUserId(res.data.session?.user.id ?? null));
    });
    const { data: sub } = sb.auth.onAuthStateChange(
      (_event: string, session: SupabaseSessionShort) => {
        queueMicrotask(() => setUserId(session?.user.id ?? null));
      },
    );
    return () => sub.subscription.unsubscribe();
  }, []);

  useEffect(() => {
    let cancelled = false;
    if (userId === undefined) {
      queueMicrotask(() => {
        setSummary(null);
        setRecent(null);
        setDailyMetrics(null);
        setMinedProducts(null);
        setMinedError(null);
        setMarginGuard(null);
        setMarginGuardReady(false);
        setPubsRecent(null);
        setPubsRecentErr(null);
      });
      return () => {
        cancelled = true;
      };
    }
    if (!userId) {
      queueMicrotask(() => {
        setSummary(null);
        setRecent([]);
        setDailyMetrics(null);
        setStatsError(null);
        setMinedProducts(null);
        setMinedError(null);
        setMarginGuard(null);
        setMarginGuardReady(false);
        setPubsRecent(null);
        setPubsRecentErr(null);
      });
      return () => {
        cancelled = true;
      };
    }
    queueMicrotask(() => {
      setStatsError(null);
      setSummary(null);
      setRecent(null);
      setDailyMetrics(null);
      setMinedProducts(null);
      setMinedError(null);
      setMarginGuardReady(false);
      setPubsRecent(null);
      setPubsRecentErr(null);
    });
    void (async () => {
      const auth = await getNexusAuthHeaders();
      const q = `user_id=${encodeURIComponent(userId)}`;
      const qOpp = `${q}&limit=25`;
      const qPub = `${q}&limit=8`;
      const [sRes, cRes, mRes, mgRes, pubRes, resOpp] = await Promise.all([
        fetch(`/api/nexus/tenant/summary?${q}`, { headers: { ...auth } }),
        fetch(`/api/nexus/campaign/list?limit=5&${q}`, { headers: { ...auth } }),
        fetch(`/api/nexus/tenant/metrics/daily?days=14&${q}`, { headers: { ...auth } }),
        fetch(`/api/nexus/tenant/margin-guard/last?${q}`, { headers: { ...auth } }),
        fetch(`/api/nexus/tenant/publications/recent?${qPub}`, { headers: { ...auth } }),
        fetch(`/api/nexus/tenant/opportunities?${qOpp}`, { headers: { ...auth } }),
      ]);
      if (cancelled) return;

      try {
        if (!sRes.ok) throw new Error(await sRes.text());
        if (!cRes.ok) throw new Error(await cRes.text());
        if (!mRes.ok) throw new Error(await mRes.text());
        const sJson = (await sRes.json()) as TenantSummary;
        const cJson = (await cRes.json()) as CampaignListItem[];
        const mJson = (await mRes.json()) as TenantDailyMetrics;
        setStatsError(null);
        setSummary(sJson);
        setRecent(Array.isArray(cJson) ? cJson : []);
        setDailyMetrics(mJson?.series ? mJson : null);
      } catch (e) {
        setSummary(null);
        setRecent([]);
        setDailyMetrics(null);
        setStatsError(e instanceof Error ? e.message : "Erro ao carregar resumo.");
      }

      try {
        if (mgRes.status === 404) {
          setMarginGuard(null);
        } else if (!mgRes.ok) {
          throw new Error(await mgRes.text());
        } else {
          setMarginGuard((await mgRes.json()) as MarginGuardLast);
        }
      } catch {
        setMarginGuard(null);
      } finally {
        setMarginGuardReady(true);
      }

      try {
        if (!pubRes.ok) throw new Error(await pubRes.text());
        const j = (await pubRes.json()) as TenantPublicationsRecent;
        setPubsRecentErr(null);
        setPubsRecent(
          j && typeof j.threshold_pct === "number" && Array.isArray(j.rows)
            ? j
            : { threshold_pct: 15, rows: [] },
        );
      } catch (e) {
        setPubsRecent(null);
        setPubsRecentErr(e instanceof Error ? e.message : "Erro ao carregar publicações.");
      }

      try {
        let mapped: MinedProductRow[] | null = null;
        if (resOpp.ok) {
          const j = (await resOpp.json()) as { rows?: unknown[] };
          const oppRows = Array.isArray(j.rows) ? j.rows : [];
          if (oppRows.length > 0) {
            mapped = oppRows.map((raw) => {
              const r = raw as Record<string, unknown>;
              return {
                opportunity_id: typeof r.opportunity_id === "number" ? r.opportunity_id : undefined,
                product_id: typeof r.product_id === "number" ? r.product_id : 0,
                name: String(r.name ?? ""),
                cost_usd: typeof r.cost_usd === "number" ? r.cost_usd : null,
                listing_price_brl:
                  typeof r.listing_price_brl === "number" ? r.listing_price_brl : null,
                source: (r.source as string) ?? null,
                external_url: (r.external_url as string) ?? null,
                mined_at: (r.mined_at as string) ?? null,
                aliexpress_url: (r.aliexpress_url as string) ?? null,
                cognitive_selection: (r.cognitive_selection as ProductCognitiveSelection) ?? null,
                opportunity_status: (r.status as string) ?? null,
              };
            });
          }
        }
        if (mapped) {
          setMinedError(null);
          setMinedProducts(mapped);
        } else {
          const q2 = `user_id=${encodeURIComponent(userId)}&mined_only=true&limit=25`;
          const res = await fetch(`/api/nexus/product/list?${q2}`, { headers: { ...auth } });
          if (!res.ok) throw new Error(await res.text());
          const raw = (await res.json()) as Record<string, unknown>[];
          setMinedError(null);
          setMinedProducts(
            Array.isArray(raw)
              ? raw.map((r) => ({
                  product_id: typeof r.product_id === "number" ? r.product_id : 0,
                  name: String(r.name ?? ""),
                  cost_usd: typeof r.cost_usd === "number" ? r.cost_usd : null,
                  listing_price_brl:
                    typeof r.listing_price_brl === "number" ? r.listing_price_brl : null,
                  source: (r.source as string) ?? null,
                  external_url: (r.external_url as string) ?? null,
                  mined_at: (r.mined_at as string) ?? null,
                  aliexpress_url: (r.aliexpress_url as string) ?? null,
                  cognitive_selection: (r.cognitive_selection as ProductCognitiveSelection) ?? null,
                }))
              : [],
          );
        }
      } catch (e) {
        setMinedProducts([]);
        setMinedError(e instanceof Error ? e.message : "Erro ao carregar oportunidades.");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [userId]);

  useEffect(() => {
    if (!minedProducts) {
      setSelectedOppIds(new Set());
      return;
    }
    const valid = new Set(
      minedProducts
        .filter(isOpenOpportunitySelectable)
        .map((p: MinedProductRow) => p.opportunity_id as number),
    );
    setSelectedOppIds((prev: Set<number>) => {
      const next = new Set<number>();
      prev.forEach((id: number) => {
        if (valid.has(id)) next.add(id);
      });
      if (next.size === prev.size && [...next].every((id: number) => prev.has(id))) return prev;
      return next;
    });
  }, [minedProducts]);

  function toggleOppSelection(opportunityId: number) {
    setSelectedOppIds((prev: Set<number>) => {
      const next = new Set(prev);
      if (next.has(opportunityId)) next.delete(opportunityId);
      else next.add(opportunityId);
      return next;
    });
  }

  function selectAllOpenOpportunities() {
    if (!minedProducts) return;
    const ids = minedProducts
      .filter(isOpenOpportunitySelectable)
      .map((p: MinedProductRow) => p.opportunity_id as number);
    setSelectedOppIds(new Set(ids));
  }

  async function patchOpportunitiesBulkStatus(ids: number[], status: "accepted" | "dismissed") {
    if (!userId || ids.length === 0) return;
    setOppBulkBusy(true);
    setMinedError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const q = new URLSearchParams({ user_id: userId });
      const res = await fetch(`/api/nexus/tenant/opportunities/bulk-status?${q}`, {
        method: "PATCH",
        headers: { ...auth, "Content-Type": "application/json" },
        body: JSON.stringify({ opportunity_ids: ids, status }),
      });
      if (!res.ok) throw new Error(await res.text());
      const j = (await res.json()) as { opportunity_ids?: number[] };
      const updated = Array.isArray(j.opportunity_ids) ? j.opportunity_ids : [];
      const idSet = new Set(updated);
      setSelectedOppIds(new Set());
      setMinedProducts((prev: MinedProductRow[] | null) => {
        if (!prev) return prev;
        if (status === "dismissed") {
          return prev.filter(
            (row: MinedProductRow) => row.opportunity_id == null || !idSet.has(row.opportunity_id),
          );
        }
        return prev.map((row: MinedProductRow) =>
          row.opportunity_id != null && idSet.has(row.opportunity_id)
            ? { ...row, opportunity_status: status }
            : row,
        );
      });
    } catch (e) {
      setMinedError(e instanceof Error ? e.message : "Erro ao atualizar oportunidades em lote.");
    } finally {
      setOppBulkBusy(false);
    }
  }

  async function patchOpportunityStatus(opportunityId: number, status: "accepted" | "dismissed") {
    if (!userId) return;
    setOpportunityBusyId(opportunityId);
    setMinedError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const q = new URLSearchParams({ user_id: userId });
      const res = await fetch(`/api/nexus/tenant/opportunities/${opportunityId}/status?${q}`, {
        method: "PATCH",
        headers: { ...auth, "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      if (!res.ok) throw new Error(await res.text());
      setMinedProducts((prev: MinedProductRow[] | null) => {
        if (!prev) return prev;
        if (status === "dismissed") {
          return prev.filter((row: MinedProductRow) => row.opportunity_id !== opportunityId);
        }
        return prev.map((row: MinedProductRow) =>
          row.opportunity_id === opportunityId ? { ...row, opportunity_status: status } : row,
        );
      });
    } catch (e) {
      setMinedError(e instanceof Error ? e.message : "Erro ao atualizar oportunidade.");
    } finally {
      setOpportunityBusyId(null);
    }
  }

  async function classifyMinedProduct(productId: number) {
    if (!userId) return;
    setCognitiveBusyId(productId);
    setMinedError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const q = new URLSearchParams({ user_id: userId });
      const res = await fetch(`/api/nexus/product/${productId}/cognitive-score?${q}`, {
        method: "POST",
        headers: { ...auth },
      });
      if (!res.ok) throw new Error(await res.text());
      const body = (await res.json()) as { cognitive_selection?: ProductCognitiveSelection };
      setMinedProducts((prev: MinedProductRow[] | null) => {
        if (!prev) return prev;
        return prev.map((row: MinedProductRow) =>
          row.product_id === productId
            ? { ...row, cognitive_selection: body.cognitive_selection ?? row.cognitive_selection }
            : row,
        );
      });
    } catch (e) {
      setMinedError(e instanceof Error ? e.message : "Falha ao classificar.");
    } finally {
      setCognitiveBusyId(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Dashboard</h1>
          <p className="text-sm text-muted-foreground">
            Resumo da tua conta (PostgreSQL via API). Gráfico: campanhas e publicações criadas por dia (últimos 14 dias).
          </p>
        </div>
        {userId ? <IntegrationsOnboardingDialog userId={userId} /> : null}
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

      {marginGuardReady && marginGuard ? (
        <Card>
          <CardHeader>
            <CardTitle>MarginGuard (último pulso)</CardTitle>
            <CardDescription>
              Amostra de margem implícita (custo vs <code className="text-xs">prices.USD</code>) · SH-1/SH-3 ·
              atualizado{" "}
              {marginGuard.updated_at
                ? new Date(marginGuard.updated_at).toLocaleString("pt-BR", {
                    dateStyle: "short",
                    timeStyle: "short",
                  })
                : "—"}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <p>
              Abaixo do limiar {marginGuard.threshold_pct ?? "—"}%:{" "}
              <Badge variant={marginGuard.thin_margin_count > 0 ? "destructive" : "secondary"}>
                {marginGuard.thin_margin_count}
              </Badge>
              {marginGuard.margin_policy_violations != null ? (
                <span className="text-muted-foreground">
                  {" "}
                  (violations SH-3: {marginGuard.margin_policy_violations})
                </span>
              ) : null}
            </p>
            {marginGuard.preview_rows.length > 0 ? (
              <p className="text-xs text-muted-foreground">
                {marginGuard.preview_rows.length} campanha(s) na pré-visualização deste utilizador.
              </p>
            ) : null}
          </CardContent>
        </Card>
      ) : null}

      {userId ? (
        <Card>
          <CardHeader>
            <CardTitle>Últimas publicações (margem)</CardTitle>
            <CardDescription>
              Snapshot de preços listados no publish (<code className="text-xs">listing_prices</code>) vs custo ·
              limiar {pubsRecent != null ? `${pubsRecent.threshold_pct}%` : "—"} · SH-3
            </CardDescription>
          </CardHeader>
          <CardContent>
            {pubsRecentErr ? (
              <p className="text-sm text-destructive whitespace-pre-wrap">{pubsRecentErr}</p>
            ) : pubsRecent === null ? (
              <div className="space-y-2">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : pubsRecent.rows.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                Sem publicações na base. Após publicares com persistência, aparecem aqui com margem implícita USD.
              </p>
            ) : (
              <ul className="space-y-2">
                {pubsRecent.rows.map((r: PublicationRecentRow) => (
                  <li
                    key={r.publication_id}
                    className="flex flex-col gap-1 rounded-lg border border-border/60 px-3 py-2 text-sm sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0">
                      <p className="font-medium">
                        {r.marketplace}
                        <span className="text-muted-foreground font-normal">
                          {" "}
                          · campanha #{r.campaign_id} · produto #{r.product_id}
                        </span>
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {r.created_at
                          ? new Date(r.created_at).toLocaleString("pt-BR", {
                              dateStyle: "short",
                              timeStyle: "short",
                            })
                          : "—"}
                        {r.success ? "" : " · falhou"}
                      </p>
                    </div>
                    <div className="flex shrink-0 flex-wrap items-center gap-2">
                      {r.implied_margin_pct_usd != null ? (
                        <Badge
                          variant={r.below_margin_threshold ? "destructive" : "secondary"}
                          className="tabular-nums"
                        >
                          {r.implied_margin_pct_usd.toFixed(1)}% margem
                        </Badge>
                      ) : (
                        <Badge variant="outline" className="text-xs">
                          USD list — (sem snapshot)
                        </Badge>
                      )}
                      {r.url ? (
                        <Link
                          href={r.url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-xs text-primary underline-offset-2 hover:underline"
                        >
                          Anúncio
                        </Link>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Oportunidades mineradas</CardTitle>
          <CardDescription className="space-y-2">
            <p>
              Fila rápida (aceitar / dispensar / classificar). O <strong>catálogo completo</strong> de produtos —
              incluindo todas as linhas mineradas — está na área{" "}
              <Link href="/produtos" className="font-medium text-primary underline-offset-4 hover:underline">
                Produtos (mineração)
              </Link>
              .
            </p>
            <p>
              Tabela <code className="text-xs">opportunities</code> (AM-5) quando existir; senão produtos com{" "}
              <code className="text-xs">source</code>. Classificação em{" "}
              <code className="text-xs">cognitive_selection</code> — AM-4.
            </p>
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!userId ? (
            <p className="text-sm text-muted-foreground">Inicie sessão para ver a lista.</p>
          ) : minedError ? (
            <p className="text-sm text-destructive whitespace-pre-wrap">{minedError}</p>
          ) : minedProducts === null ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : minedProducts.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Ainda sem oportunidades. Quando o auto-mining estiver ativo, aparecem aqui.
            </p>
          ) : (
            <div className="space-y-2">
              {minedProducts.some(
                (p: MinedProductRow) => p.opportunity_id != null && p.opportunity_id > 0,
              ) ? (
                <div className="mb-3 flex flex-wrap items-center gap-2 border-b border-border/60 pb-3">
                  <button
                    type="button"
                    onClick={() => selectAllOpenOpportunities()}
                    disabled={oppBulkBusy || !minedProducts.some(isOpenOpportunitySelectable)}
                    className="text-xs rounded-md border border-border bg-background px-2 py-1 hover:bg-muted disabled:opacity-50"
                  >
                    Selecionar abertas
                  </button>
                  <button
                    type="button"
                    onClick={() => setSelectedOppIds(new Set())}
                    disabled={oppBulkBusy || selectedOppIds.size === 0}
                    className="text-xs rounded-md border border-border bg-background px-2 py-1 hover:bg-muted disabled:opacity-50"
                  >
                    Limpar
                  </button>
                  <button
                    type="button"
                    disabled={oppBulkBusy || selectedOppIds.size === 0}
                    onClick={() =>
                      void patchOpportunitiesBulkStatus([...selectedOppIds], "accepted")
                    }
                    className="text-xs rounded-md border border-primary/40 bg-primary/10 px-2 py-1 hover:bg-primary/15 disabled:opacity-50"
                  >
                    {oppBulkBusy ? "…" : "Aceitar selecionadas"}
                  </button>
                  <button
                    type="button"
                    disabled={oppBulkBusy || selectedOppIds.size === 0}
                    onClick={() =>
                      void patchOpportunitiesBulkStatus([...selectedOppIds], "dismissed")
                    }
                    className="text-xs rounded-md border border-border bg-background px-2 py-1 text-muted-foreground hover:bg-muted disabled:opacity-50"
                  >
                    {oppBulkBusy ? "…" : "Dispensar selecionadas"}
                  </button>
                  <span className="text-xs text-muted-foreground tabular-nums">
                    {selectedOppIds.size} selecionada(s)
                  </span>
                </div>
              ) : null}
              <ul className="space-y-2">
                {minedProducts.map((p: MinedProductRow) => (
                  <li
                    key={p.opportunity_id ?? p.product_id}
                    className="flex flex-col gap-0.5 rounded-lg border border-border/60 px-3 py-2 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="flex min-w-0 items-start gap-2 sm:items-center">
                      {isOpenOpportunitySelectable(p) ? (
                        <input
                          type="checkbox"
                          className="mt-0.5 size-4 shrink-0 rounded border-input sm:mt-0"
                          checked={selectedOppIds.has(p.opportunity_id as number)}
                          onChange={() => toggleOppSelection(p.opportunity_id as number)}
                          disabled={oppBulkBusy}
                          aria-label={`Selecionar oportunidade ${p.name}`}
                        />
                      ) : (
                        <span className="size-4 shrink-0 sm:mt-0" aria-hidden />
                      )}
                      <div className="min-w-0">
                        <p className="text-sm font-medium truncate">{p.name}</p>
                        <p className="text-xs text-muted-foreground">
                          {p.source ?? "—"}
                          {p.opportunity_status ? ` · ${p.opportunity_status}` : ""}
                          {p.mined_at
                            ? ` • ${new Date(p.mined_at).toLocaleString("pt-BR", {
                                dateStyle: "short",
                                timeStyle: "short",
                              })}`
                            : ""}
                        </p>
                      </div>
                    </div>
                    <div className="flex shrink-0 flex-wrap items-center gap-2">
                    {p.cognitive_selection?.pecado_primario ? (
                      <Badge variant="secondary" className="text-xs">
                        {p.cognitive_selection.pecado_primario}
                      </Badge>
                    ) : (
                      <button
                        type="button"
                        disabled={cognitiveBusyId === p.product_id || p.product_id <= 0}
                        onClick={() => void classifyMinedProduct(p.product_id)}
                        className="text-xs rounded-md border border-border bg-background px-2 py-1 hover:bg-muted disabled:opacity-50"
                        title={p.product_id <= 0 ? "Sem produto ligado" : undefined}
                      >
                        {cognitiveBusyId === p.product_id ? "…" : "Classificar"}
                      </button>
                    )}
                    {typeof p.listing_price_brl === "number" ? (
                      <Badge variant="outline" className="tabular-nums">
                        R$ {p.listing_price_brl.toFixed(2)}
                      </Badge>
                    ) : null}
                    {typeof p.cost_usd === "number" ? (
                      <Badge variant="secondary" className="tabular-nums text-xs">
                        Custo US$ {p.cost_usd.toFixed(2)}
                      </Badge>
                    ) : null}
                    {p.external_url || p.aliexpress_url ? (
                      <Link
                        href={(p.external_url || p.aliexpress_url) as string}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs text-primary underline-offset-2 hover:underline"
                      >
                        Abrir fonte
                      </Link>
                    ) : null}
                    {p.opportunity_id != null &&
                    (p.opportunity_status === "open" || p.opportunity_status == null) ? (
                      <>
                        <button
                          type="button"
                          disabled={opportunityBusyId === p.opportunity_id}
                          onClick={() => void patchOpportunityStatus(p.opportunity_id!, "accepted")}
                          className="text-xs rounded-md border border-primary/40 bg-primary/10 px-2 py-1 hover:bg-primary/15 disabled:opacity-50"
                        >
                          {opportunityBusyId === p.opportunity_id ? "…" : "Aceitar"}
                        </button>
                        <button
                          type="button"
                          disabled={opportunityBusyId === p.opportunity_id}
                          onClick={() => void patchOpportunityStatus(p.opportunity_id!, "dismissed")}
                          className="text-xs rounded-md border border-border bg-background px-2 py-1 text-muted-foreground hover:bg-muted disabled:opacity-50"
                        >
                          Dispensar
                        </button>
                      </>
                    ) : null}
                    {p.opportunity_id != null && p.opportunity_status === "accepted" ? (
                      <Badge variant="outline" className="text-xs font-normal">
                        aceite
                      </Badge>
                    ) : null}
                    {p.product_id > 0 ? (
                      <Link
                        href={`/campaigns/new?existing_product_id=${p.product_id}`}
                        className="text-xs text-primary underline-offset-2 hover:underline"
                      >
                        Gerar campanha
                      </Link>
                    ) : null}
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Actividade por dia</CardTitle>
          <CardDescription>
            Contagens por <code className="text-xs">created_at</code> em PostgreSQL (timezone UTC no servidor).
          </CardDescription>
        </CardHeader>
        <CardContent className="h-[260px] pl-0">
          {showChartSkeleton ? (
            <Skeleton className="mx-auto h-full max-w-full rounded-md" />
          ) : statsError ? (
            <div className="flex h-full items-center justify-center rounded-md border border-dashed border-border/70 bg-muted/20">
              <p className="text-sm text-muted-foreground px-4 text-center">
                Série indisponível (ver mensagem acima).
              </p>
            </div>
          ) : chartData.length === 0 ? (
            <div className="flex h-full items-center justify-center rounded-md border border-dashed border-border/70 bg-muted/20">
              <p className="text-sm text-muted-foreground px-4 text-center">Sem dados para o período.</p>
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
                <defs>
                  <linearGradient id="fillCamp" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="oklch(0.65 0.18 260)" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="oklch(0.65 0.18 260)" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="fillPub" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="oklch(0.72 0.14 145)" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="oklch(0.72 0.14 145)" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="oklch(0.35 0 0 / 0.35)" vertical={false} />
                <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={11} interval="preserveStartEnd" />
                <YAxis allowDecimals={false} width={32} tickLine={false} axisLine={false} fontSize={11} />
                <Tooltip
                  contentStyle={{
                    borderRadius: 8,
                    border: "1px solid oklch(0.3 0 0)",
                    background: "oklch(0.2 0 0)",
                  }}
                  labelFormatter={(label: string | number) =>
                    label != null && label !== "" ? `Dia ${label}` : ""
                  }
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area
                  type="monotone"
                  name="Campanhas criadas"
                  dataKey="campanhas"
                  stroke="oklch(0.62 0.2 260)"
                  fill="url(#fillCamp)"
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  name="Publicações criadas"
                  dataKey="publicacoes"
                  stroke="oklch(0.68 0.16 145)"
                  fill="url(#fillPub)"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          )}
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
            recent.map((c: CampaignListItem) => {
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
