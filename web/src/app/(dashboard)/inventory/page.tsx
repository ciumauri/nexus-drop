"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { getSupabaseBrowser } from "@/lib/supabase/client";

type ProductListItem = {
  product_id: number;
  created_at?: string | null;
  name: string;
  cost_usd: number;
  prices?: Record<string, number>;
  aliexpress_url?: string | null;
  status?: string | null;
};

export default function Page() {
  const [data, setData] = useState<ProductListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  // undefined = carregando sessão; null = sem sessão
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [selected, setSelected] = useState<Set<number>>(() => new Set());
  const [bulkLoading, setBulkLoading] = useState(false);
  const [bulkMessage, setBulkMessage] = useState<string | null>(null);

  useEffect(() => {
    const supabase = getSupabaseBrowser();
    if (!supabase) {
      // Evita setState síncrono no body do effect (lint).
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
    // Só faz fetch quando já sabemos o utilizador.
    if (!userId) return () => void (cancelled = true);

    // Evita setState síncrono no body do effect (lint).
    queueMicrotask(() => setError(null));
    fetch(`/api/nexus/product/list?limit=100&user_id=${encodeURIComponent(userId)}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(await r.text());
        return (await r.json()) as ProductListItem[];
      })
      .then((rows) => {
        if (cancelled) return;
        setData(Array.isArray(rows) ? rows : []);
      })
      .catch((e) => {
        if (cancelled) return;
        setData([]);
        setError(e instanceof Error ? e.message : "Erro ao carregar produtos.");
      });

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

  const selectAll = useCallback(() => {
    setSelected(new Set(rows.map((r) => r.product_id)));
  }, [rows]);

  const clearSelection = useCallback(() => setSelected(new Set()), []);

  const runBulkGenerate = useCallback(async () => {
    if (!userId || selected.size === 0) return;
    setBulkLoading(true);
    setBulkMessage(null);
    try {
      const supabase = getSupabaseBrowser();
      let accessToken: string | undefined;
      if (supabase) {
        const { data } = await supabase.auth.getSession();
        accessToken = data.session?.access_token;
      }
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
      const body: Record<string, unknown> = {
        product_ids: Array.from(selected),
        target_markets: ["MELI"],
        publish: false,
      };
      if (!accessToken) body.user_id = userId;
      const res = await fetch("/api/nexus/campaign/bulk", {
        method: "POST",
        headers,
        body: JSON.stringify(body),
      });
      const text = await res.text();
      if (!res.ok) throw new Error(text || res.statusText);
      const json = JSON.parse(text) as { ok: number; total: number; results: { success: boolean; product_id: number; campaign_id?: number; error?: string }[] };
      setBulkMessage(`${json.ok}/${json.total} campanhas geradas.`);
      if (json.ok > 0) clearSelection();
    } catch (e) {
      setBulkMessage(e instanceof Error ? e.message : "Erro no lote.");
    } finally {
      setBulkLoading(false);
    }
  }, [userId, selected, clearSelection]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Meus produtos
        </h1>
        <p className="text-sm text-muted-foreground">
          Produtos gerados a partir das campanhas. Selecione vários e gere campanhas em lote (IA).
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            Inventário
            {data && userId ? (
              <Badge variant="secondary" className="font-normal">
                {rows.length}
              </Badge>
            ) : null}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {userId === undefined ? (
            <div className="space-y-2">
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
            </div>
          ) : !userId ? (
            <p className="text-sm text-muted-foreground">
              Inicia sessão para ver os teus produtos.
            </p>
          ) : error ? (
            <p className="text-sm text-destructive whitespace-pre-wrap">{error}</p>
          ) : !data ? (
            <div className="space-y-2">
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
            </div>
          ) : rows.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Nenhum produto encontrado ainda.
            </p>
          ) : (
            <div className="grid gap-2">
              <div className="flex flex-wrap items-center gap-2 border-b border-border/60 pb-3">
                <Button type="button" variant="secondary" size="sm" onClick={selectAll}>
                  Selecionar todos
                </Button>
                <Button type="button" variant="ghost" size="sm" onClick={clearSelection}>
                  Limpar
                </Button>
                <Button
                  type="button"
                  size="sm"
                  disabled={bulkLoading || selected.size === 0}
                  onClick={() => void runBulkGenerate()}
                >
                  {bulkLoading ? "A gerar…" : `Gerar campanhas (${selected.size})`}
                </Button>
              </div>
              {bulkMessage ? (
                <p className="text-sm text-muted-foreground whitespace-pre-wrap">{bulkMessage}</p>
              ) : null}
              {rows.map((p) => (
                <div
                  key={p.product_id}
                  className="rounded-lg border border-border/80 bg-muted/20 p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label className="flex min-w-0 flex-1 cursor-pointer items-start gap-3">
                      <input
                        type="checkbox"
                        className="mt-1 size-4 shrink-0 rounded border-input"
                        checked={selected.has(p.product_id)}
                        onChange={() => toggleSelected(p.product_id)}
                      />
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-medium truncate">{p.name}</span>
                          {p.status ? (
                            <Badge variant="secondary" className="font-normal">
                              {p.status}
                            </Badge>
                          ) : null}
                        </div>
                        <div className="mt-1 text-xs text-muted-foreground">
                          #{p.product_id}
                          {p.created_at
                            ? ` • ${new Date(p.created_at).toLocaleString("pt-BR", {
                                dateStyle: "short",
                                timeStyle: "short",
                              })}`
                            : ""}
                          {typeof p.cost_usd === "number" ? ` • USD ${p.cost_usd}` : ""}
                        </div>
                        {p.prices ? (
                          <div className="mt-2 flex flex-wrap gap-2 text-xs">
                            {Object.entries(p.prices).map(([cur, val]) => (
                              <Badge key={cur} variant="outline">
                                {cur}{" "}
                                {typeof val === "number" ? val.toFixed(2) : String(val)}
                              </Badge>
                            ))}
                          </div>
                        ) : null}
                      </div>
                    </label>
                    {p.aliexpress_url ? (
                      <Link
                        className="text-xs text-primary underline underline-offset-4"
                        href={p.aliexpress_url}
                        target="_blank"
                      >
                        AliExpress
                      </Link>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
