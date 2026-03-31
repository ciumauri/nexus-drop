"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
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

export default function CampaignsPage() {
  const [data, setData] = useState<CampaignListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  // undefined = carregando sessão; null = sem sessão
  const [userId, setUserId] = useState<string | null | undefined>(undefined);

  useEffect(() => {
    const supabase = getSupabaseBrowser();
    if (!supabase) {
      setUserId(null);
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
      // sessão ainda a carregar → manter loading (não mostrar 0)
      setData(null);
      return () => {
        cancelled = true;
      };
    }
    if (!userId) {
      setData([]);
      return () => {
        cancelled = true;
      };
    }
    setError(null);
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

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Campanhas</h1>
          <p className="text-sm text-muted-foreground">
            Gerencie anúncios gerados com os 7 pecados.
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
              {rows.map((c) => {
                const primary =
                  c.strategy?.cognitive_arbitrage?.pecado_primario ?? null;
                return (
                  <Link
                    key={c.campaign_id}
                    href={`/campaigns/${c.campaign_id}`}
                    className="block rounded-lg border border-border/80 bg-muted/20 p-3 hover:bg-muted/30"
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
                                { dateStyle: "short", timeStyle: "short" }
                              )}`
                            : ""}
                        </div>
                      </div>
                      <span className="text-xs text-muted-foreground">
                        Abrir
                      </span>
                    </div>
                  </Link>
                );
              })}
            </div>
          )}

          {error ? (
            <p className="text-xs text-destructive">{error}</p>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}
