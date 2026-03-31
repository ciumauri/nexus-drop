"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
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

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Meus produtos
        </h1>
        <p className="text-sm text-muted-foreground">
          Produtos gerados a partir das campanhas.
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
              {rows.map((p) => (
                <div
                  key={p.product_id}
                  className="rounded-lg border border-border/80 bg-muted/20 p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-medium truncate">
                          {p.name}
                        </span>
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
                              {cur} {typeof val === "number" ? val.toFixed(2) : String(val)}
                            </Badge>
                          ))}
                        </div>
                      ) : null}
                    </div>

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
