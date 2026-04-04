"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Progress } from "@/components/ui/progress";
import { Switch } from "@/components/ui/switch";
import { getSupabaseBrowser } from "@/lib/supabase/client";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
import { InventoryDataTable } from "@/components/nexus/inventory-data-table";
import {
  newBulkIdempotencyKey,
  postCampaignBulkWithQueue,
} from "@/lib/nexus-bulk-async";

type ProductListItem = {
  product_id: number;
  created_at?: string | null;
  name: string;
  cost_usd: number;
  prices?: Record<string, number>;
  aliexpress_url?: string | null;
  status?: string | null;
  source?: string | null;
  external_url?: string | null;
  mined_at?: string | null;
  cognitive_selection?: { pecado_primario?: string } | null;
};

type BulkCampaignItemResult = {
  product_id: number;
  campaign_id?: number | null;
  success: boolean;
  error?: string | null;
  published?: number | null;
};

type BulkCampaignResponse = {
  ok: number;
  total: number;
  results: BulkCampaignItemResult[];
};

export default function Page() {
  const [data, setData] = useState<ProductListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  // undefined = carregando sessão; null = sem sessão
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [selected, setSelected] = useState<Set<number>>(() => new Set());
  const [bulkLoading, setBulkLoading] = useState(false);
  const [bulkMessage, setBulkMessage] = useState<string | null>(null);
  const [bulkPublish, setBulkPublish] = useState(false);
  /** AM-5: mesmo endpoint que o dashboard — só produtos com `source` (mining). */
  const [minedOnly, setMinedOnly] = useState(false);
  /** Durante fila async: percentagem e texto (Celery PROGRESS). */
  const [bulkTaskProgress, setBulkTaskProgress] = useState<{
    percent: number;
    detail: string;
  } | null>(null);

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
    if (userId === undefined) {
      return () => {
        cancelled = true;
      };
    }
    if (!userId) {
      queueMicrotask(() => {
        setData(null);
        setError(null);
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
        const mined = minedOnly ? "&mined_only=true" : "";
        const r = await fetch(
          `/api/nexus/product/list?limit=100&user_id=${encodeURIComponent(userId)}${mined}`,
          { headers: { ...auth } },
        );
        if (!r.ok) throw new Error(await r.text());
        const rows = (await r.json()) as ProductListItem[];
        if (cancelled) return;
        setData(Array.isArray(rows) ? rows : []);
      } catch (e) {
        if (cancelled) return;
        setData([]);
        setError(e instanceof Error ? e.message : "Erro ao carregar produtos.");
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [userId, minedOnly]);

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
    setBulkTaskProgress(null);
    const idempotencyKey = newBulkIdempotencyKey();
    try {
      const auth = await getNexusAuthHeaders();
      const json = (await postCampaignBulkWithQueue({
        headers: auth,
        body: {
          product_ids: Array.from(selected),
          target_markets: ["MELI"],
          publish: bulkPublish,
        },
        userId,
        idempotencyKey,
        onProgress: (snap) => {
          if (snap.progress != null) {
            const detail =
              snap.current != null && snap.total != null
                ? `${snap.current}/${snap.total} produtos • ${snap.state}`
                : snap.state;
            setBulkTaskProgress({ percent: snap.progress, detail });
          }
        },
      })) as BulkCampaignResponse;
      const failed = (json.results ?? []).filter((r) => !r.success);
      const lines: string[] = [
        `${json.ok}/${json.total} campanhas geradas${bulkPublish ? " (com tentativa de publicação)" : ""}.`,
      ];
      if (bulkPublish && json.results?.length) {
        const pubOk = json.results.filter((r) => r.success && (r.published ?? 0) > 0).length;
        lines.push(`Publicações com sucesso em pelo menos um marketplace: ${pubOk}/${json.total}.`);
      }
      const maxErr = 12;
      for (const r of failed.slice(0, maxErr)) {
        lines.push(`Produto #${r.product_id}: ${r.error ?? "erro"}`);
      }
      if (failed.length > maxErr) {
        lines.push(`… e mais ${failed.length - maxErr} falha(s).`);
      }
      setBulkMessage(lines.join("\n"));
      if (json.ok > 0) clearSelection();
    } catch (e) {
      setBulkMessage(e instanceof Error ? e.message : "Erro no lote.");
    } finally {
      setBulkLoading(false);
      setBulkTaskProgress(null);
    }
  }, [userId, selected, clearSelection, bulkPublish]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Meus produtos
        </h1>
        <p className="text-sm text-muted-foreground">
          Tabela com ordenação e filtro por nome (inclui fonte minerada e pecado cognitivo). O lote usa fila
          Celery quando Redis + worker estão ativos. Opcional: publicar no Meli (token MELI na API).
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
              {minedOnly
                ? "Nenhum produto com origem de mining (campo source). Usa AM-2/AM-3 stub com persistência ou cria produtos com source."
                : "Nenhum produto encontrado ainda."}
            </p>
          ) : (
            <div className="grid gap-2">
              <div className="flex flex-col gap-3 border-b border-border/60 pb-3 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
                <div className="flex flex-wrap items-center gap-2">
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
                    {bulkLoading ? "A processar…" : `Gerar em lote (${selected.size})`}
                  </Button>
                  <Link
                    href="/campaigns"
                    className={buttonVariants({ variant: "outline", size: "sm" })}
                  >
                    Ver campanhas
                  </Link>
                </div>
                <label className="flex cursor-pointer items-center gap-2 text-sm text-muted-foreground">
                  <Switch
                    checked={minedOnly}
                    onCheckedChange={(v) => {
                      setMinedOnly(Boolean(v));
                      setSelected(new Set());
                    }}
                    aria-label="Mostrar só produtos minerados"
                  />
                  <span>Só oportunidades mineradas</span>
                </label>
                <label className="flex cursor-pointer items-center gap-2 text-sm text-muted-foreground">
                  <Switch
                    checked={bulkPublish}
                    onCheckedChange={(v) => setBulkPublish(Boolean(v))}
                    aria-label="Publicar no Meli após gerar"
                  />
                  <span>Publicar no Meli após gerar</span>
                </label>
              </div>
              {bulkLoading ? (
                <div className="space-y-1">
                  {bulkTaskProgress != null ? (
                    <Progress
                      value={bulkTaskProgress.percent}
                      aria-label="Progresso do lote na fila"
                    />
                  ) : (
                    <Progress indeterminate aria-label="A processar lote no servidor" />
                  )}
                  <p className="text-xs text-muted-foreground">
                    {bulkTaskProgress != null
                      ? bulkTaskProgress.detail
                      : `A processar ${selected.size} ${selected.size === 1 ? "produto" : "produtos"}… (IA e opcionalmente Meli)`}
                  </p>
                </div>
              ) : null}
              {bulkMessage ? (
                <div className="space-y-2">
                  <p className="text-sm text-muted-foreground whitespace-pre-wrap">{bulkMessage}</p>
                  <p className="text-xs text-muted-foreground">
                    O feed do dashboard regista o resumo do lote (Supabase activity_logs).
                  </p>
                </div>
              ) : null}
              <InventoryDataTable
                data={rows}
                selected={selected}
                onToggle={toggleSelected}
              />
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
