"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Progress } from "@/components/ui/progress";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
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

type ProductsTab = "catalog" | "mined";

function tabFromSearchParams(tabParam: string | null): ProductsTab {
  return tabParam === "mined" ? "mined" : "catalog";
}

export function ProductsPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [activeTab, setActiveTab] = useState<ProductsTab>(() =>
    tabFromSearchParams(searchParams.get("tab")),
  );

  const [data, setData] = useState<ProductListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [selected, setSelected] = useState<Set<number>>(() => new Set());
  const [bulkLoading, setBulkLoading] = useState(false);
  const [bulkMessage, setBulkMessage] = useState<string | null>(null);
  const [bulkPublish, setBulkPublish] = useState(false);
  const [bulkTaskProgress, setBulkTaskProgress] = useState<{
    percent: number;
    detail: string;
  } | null>(null);

  useEffect(() => {
    setActiveTab(tabFromSearchParams(searchParams.get("tab")));
  }, [searchParams]);

  const minedOnly = activeTab === "mined";

  const setTab = useCallback(
    (next: ProductsTab) => {
      setActiveTab(next);
      setSelected(new Set());
      if (next === "mined") {
        router.replace("/produtos?tab=mined", { scroll: false });
      } else {
        router.replace("/produtos", { scroll: false });
      }
    },
    [router],
  );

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
        <h1 className="text-2xl font-semibold tracking-tight">Produtos</h1>
        <p className="text-sm text-muted-foreground">
          Catálogo próprio: todo o inventário vs. apenas linhas com <code className="text-xs">source</code>{" "}
          (mining AM-*). O dashboard mostra a <strong>fila de oportunidades</strong> (aceitar/dispensar); aqui
          geres o <strong>stock lógico</strong> e geraste campanhas em lote.
        </p>
      </div>

      <Tabs
        value={activeTab}
        onValueChange={(v) => setTab(v === "mined" ? "mined" : "catalog")}
        className="space-y-4"
      >
        <TabsList className="h-auto flex-wrap justify-start gap-1 bg-muted/40 p-1">
          <TabsTrigger value="catalog" className="text-sm">
            Catálogo completo
          </TabsTrigger>
          <TabsTrigger value="mined" className="text-sm">
            Minerados
          </TabsTrigger>
        </TabsList>
      </Tabs>

      <Card>
            <CardHeader>
              <CardTitle className="text-base flex flex-wrap items-center gap-2">
                {minedOnly ? "Produtos com origem mining" : "Inventário"}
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
                    ? "Nenhum produto com origem de mining (campo source). Ativa os workers AM ou grava stubs com NEXUS_MINING_STUB_PERSIST."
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
