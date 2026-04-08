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
import { toast } from "sonner";

type ProductListItem = {
  product_id: number;
  created_at?: string | null;
  name: string;
  cost_usd?: number | null;
  listing_price_brl?: number | null;
  prices?: Record<string, number>;
  aliexpress_url?: string | null;
  status?: string | null;
  source?: string | null;
  external_url?: string | null;
  mined_at?: string | null;
  cognitive_selection?: { pecado_primario?: string } | null;
  seller_shortlist_at?: string | null;
  is_trending?: boolean | null;
};

type BulkCampaignResponse = {
  ok: number;
  total: number;
  results: {
    product_id: number;
    campaign_id?: number | null;
    success: boolean;
    error?: string | null;
    published?: number | null;
  }[];
};

export function MyProductsPage() {
  const [data, setData] = useState<ProductListItem[] | null>(null);
  const [manualDraft, setManualDraft] = useState<ProductListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [listsLoading, setListsLoading] = useState(false);
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [selected, setSelected] = useState<Set<number>>(() => new Set());
  const [bulkLoading, setBulkLoading] = useState(false);
  const [bulkMessage, setBulkMessage] = useState<string | null>(null);
  const [bulkPublish, setBulkPublish] = useState(false);
  const [bulkTaskProgress, setBulkTaskProgress] = useState<{
    percent: number;
    detail: string;
  } | null>(null);
  const [shortlistBusyId, setShortlistBusyId] = useState<number | null>(null);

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

  const loadLists = useCallback(async () => {
    if (!userId) return;
    setListsLoading(true);
    setError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const [r1, r2] = await Promise.all([
        fetch(
          `/api/nexus/product/list?limit=100&shortlist_only=true&user_id=${encodeURIComponent(userId)}`,
          { headers: { ...auth } },
        ),
        fetch(
          `/api/nexus/product/list?limit=100&manual_only=true&user_id=${encodeURIComponent(userId)}`,
          { headers: { ...auth } },
        ),
      ]);
      if (!r1.ok) throw new Error(await r1.text());
      if (!r2.ok) throw new Error(await r2.text());
      const srows = (await r1.json()) as ProductListItem[];
      const mrows = (await r2.json()) as ProductListItem[];
      setData(Array.isArray(srows) ? srows : []);
      const allManual = Array.isArray(mrows) ? mrows : [];
      setManualDraft(allManual.filter((x) => !x.seller_shortlist_at));
    } catch (e) {
      setData(null);
      setManualDraft(null);
      setError(e instanceof Error ? e.message : "Erro ao carregar produtos.");
    } finally {
      setListsLoading(false);
    }
  }, [userId]);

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
        setManualDraft(null);
        setError(null);
        setSelected(new Set());
        setBulkMessage(null);
      });
      return () => {
        cancelled = true;
      };
    }
    void (async () => {
      await loadLists();
      if (cancelled) return;
    })();
    return () => {
      cancelled = true;
    };
  }, [userId, loadLists]);

  const rows = useMemo(() => data ?? [], [data]);
  const manualRows = useMemo(() => manualDraft ?? [], [manualDraft]);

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

  const onToggleShortlist = useCallback(
    async (productId: number, inShortlist: boolean) => {
      if (!userId) return;
      setShortlistBusyId(productId);
      try {
        const auth = await getNexusAuthHeaders();
        const r = await fetch(`/api/nexus/product/${productId}/shortlist?user_id=${encodeURIComponent(userId)}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json", ...auth },
          body: JSON.stringify({ in_shortlist: inShortlist }),
        });
        if (!r.ok) throw new Error(await r.text());
        await loadLists();
        if (!inShortlist) {
          setSelected((prev) => {
            const n = new Set(prev);
            n.delete(productId);
            return n;
          });
        }
        if (inShortlist) {
          toast.success("Adicionado a favoritos.");
        }
      } catch (e) {
        const msg = e instanceof Error ? e.message : "Erro ao atualizar.";
        setError(msg);
        toast.error(msg);
      } finally {
        setShortlistBusyId(null);
      }
    },
    [userId, loadLists],
  );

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
        lines.push(`Publicações OK em ≥1 marketplace: ${pubOk}/${json.total}.`);
      }
      for (const r of failed.slice(0, 12)) {
        lines.push(`Produto #${r.product_id}: ${r.error ?? "erro"}`);
      }
      setBulkMessage(lines.join("\n"));

      if (json.ok > 0 && failed.length === 0) {
        toast.success(`${json.ok} campanha(s) gerada(s).`);
      } else if (json.ok > 0) {
        toast.warning(`${json.ok}/${json.total} geradas; alguns itens falharam.`, {
          description: failed
            .slice(0, 3)
            .map((r) => `#${r.product_id}: ${r.error ?? "erro"}`)
            .join(" · "),
        });
      } else if (json.total > 0) {
        toast.error("Nenhuma campanha gerada.", {
          description: failed[0]?.error ?? "Ver mensagem abaixo.",
        });
      }
      if (json.ok > 0) clearSelection();
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Erro no lote.";
      setBulkMessage(msg);
      toast.error(msg);
    } finally {
      setBulkLoading(false);
      setBulkTaskProgress(null);
    }
  }, [userId, selected, clearSelection, bulkPublish]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Meus produtos</h1>
        <p className="text-sm text-muted-foreground">
          Atalhos vindos da mineração em{" "}
          <Link href="/produtos" className="font-medium text-primary underline-offset-4 hover:underline">
            Produtos
          </Link>
          . Abaixo: favoritos para <strong>geração em lote</strong>; manuais ainda por favoritar aparecem na segunda
          lista.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base flex flex-wrap items-center gap-2">
            Favoritos (atalho)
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
            </div>
          ) : !userId ? (
            <p className="text-sm text-muted-foreground">Inicia sessão para ver os atalhos.</p>
          ) : error && data === null && !listsLoading ? (
            <p className="text-sm text-destructive whitespace-pre-wrap">{error}</p>
          ) : data === null || listsLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : rows.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Ainda sem favoritos. Abre <Link href="/produtos">Produtos</Link> e usa &quot;Adicionar&quot; na coluna
              Favorito.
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
                    {bulkLoading ? "A processar…" : `Gerar campanhas (${selected.size})`}
                  </Button>
                  <Link href="/campaigns/new" className={buttonVariants({ variant: "default", size: "sm" })}>
                    Nova campanha
                  </Link>
                  <Link href="/campaigns" className={buttonVariants({ variant: "outline", size: "sm" })}>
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
                    <Progress value={bulkTaskProgress.percent} aria-label="Progresso do lote" />
                  ) : (
                    <Progress indeterminate aria-label="A processar lote" />
                  )}
                  <p className="text-xs text-muted-foreground">
                    {bulkTaskProgress?.detail ?? `A processar ${selected.size}…`}
                  </p>
                </div>
              ) : null}
              {bulkMessage ? (
                <p className="text-sm text-muted-foreground whitespace-pre-wrap">{bulkMessage}</p>
              ) : null}
              <InventoryDataTable
                data={rows}
                selected={selected}
                onToggle={toggleSelected}
                onToggleShortlist={onToggleShortlist}
                shortlistBusyId={shortlistBusyId}
                shortlistLabels={{ add: "Adicionar", remove: "Retirar" }}
                showLaboratoryLink
              />
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base flex flex-wrap items-center gap-2">
            Manuais (ainda não favoritos)
            {manualDraft && userId ? (
              <Badge variant="secondary" className="font-normal">
                {manualRows.length}
              </Badge>
            ) : null}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {userId === undefined || !userId ? (
            <p className="text-sm text-muted-foreground">Inicia sessão para ver produtos manuais.</p>
          ) : data === null && listsLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : data === null ? (
            <p className="text-sm text-muted-foreground">Indisponível até as listas carregarem com sucesso.</p>
          ) : manualRows.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Nenhum produto só manual por adicionar aos favoritos. Cria SKU novo em{" "}
              <Link href="/campaigns/new" className="font-medium text-primary underline-offset-4 hover:underline">
                Nova campanha
              </Link>
              .
            </p>
          ) : (
            <InventoryDataTable
              data={manualRows}
              selected={new Set()}
              onToggle={() => {}}
              selectionMode="none"
              onToggleShortlist={onToggleShortlist}
              shortlistBusyId={shortlistBusyId}
              shortlistLabels={{ add: "Adicionar", remove: "Retirar" }}
              showLaboratoryLink
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
