"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { getSupabaseBrowser } from "@/lib/supabase/client";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
import { InventoryDataTable } from "@/components/nexus/inventory-data-table";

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
  seller_shortlist_at?: string | null;
};

/** Mineração global vs. biblioteca manual (sem `source`). */
type ProductsTab = "mining" | "library";

function tabFromSearchParams(tabParam: string | null): ProductsTab {
  if (tabParam === "library") return "library";
  // ?tab=mined (legado) e omitido → mineração global
  return "mining";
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
  const [shortlistBusyId, setShortlistBusyId] = useState<number | null>(null);

  useEffect(() => {
    setActiveTab(tabFromSearchParams(searchParams.get("tab")));
  }, [searchParams]);

  const listQuery =
    activeTab === "mining" ? "&mined_only=true" : "&manual_only=true";

  const setTab = useCallback(
    (next: ProductsTab) => {
      setActiveTab(next);
      if (next === "library") {
        router.replace("/produtos?tab=library", { scroll: false });
      } else {
        router.replace("/produtos?tab=mining", { scroll: false });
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

  const refetch = useCallback(async () => {
    if (!userId) return;
    const auth = await getNexusAuthHeaders();
    const r = await fetch(
      `/api/nexus/product/list?limit=100&user_id=${encodeURIComponent(userId)}${listQuery}`,
      { headers: { ...auth } },
    );
    if (!r.ok) throw new Error(await r.text());
    const rows = (await r.json()) as ProductListItem[];
    setData(Array.isArray(rows) ? rows : []);
  }, [userId, listQuery]);

  useEffect(() => {
    let cancelled = false;
    if (userId === undefined) {
      return () => {
        cancelled = true;
      };
    }
    if (!userId) {
      queueMicrotask(() => setData(null));
      return () => {
        cancelled = true;
      };
    }
    queueMicrotask(() => setError(null));
    void (async () => {
      try {
        await refetch();
        if (cancelled) return;
      } catch (e) {
        if (cancelled) return;
        setData([]);
        setError(e instanceof Error ? e.message : "Erro ao carregar produtos.");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [userId, refetch]);

  const rows = useMemo(() => data ?? [], [data]);

  const onToggleShortlist = useCallback(
    async (productId: number, inShortlist: boolean) => {
      if (!userId) return;
      setShortlistBusyId(productId);
      setError(null);
      try {
        const auth = await getNexusAuthHeaders();
        const r = await fetch(`/api/nexus/product/${productId}/shortlist?user_id=${encodeURIComponent(userId)}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json", ...auth },
          body: JSON.stringify({ in_shortlist: inShortlist }),
        });
        if (!r.ok) throw new Error(await r.text());
        const j = (await r.json()) as { seller_shortlist_at?: string | null };
        setData((prev) => {
          if (!prev) return prev;
          return prev.map((row) =>
            row.product_id === productId
              ? { ...row, seller_shortlist_at: j.seller_shortlist_at ?? null }
              : row,
          );
        });
      } catch (e) {
        setError(e instanceof Error ? e.message : "Erro ao atualizar favoritos.");
      } finally {
        setShortlistBusyId(null);
      }
    },
    [userId],
  );

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Produtos</h1>
        <p className="text-sm text-muted-foreground">
          Catálogo da <strong>mineração</strong> (pipeline AM-*) e produtos <strong>criados manualmente</strong>. Adiciona
          ao atalho <Link href="/meus-produtos" className="font-medium text-primary underline-offset-4 hover:underline">Meus produtos</Link> para gerar campanhas em lote a partir da tua selecção.
        </p>
      </div>

      <Tabs
        value={activeTab}
        onValueChange={(v) => setTab(v === "library" ? "library" : "mining")}
        className="space-y-4"
      >
        <TabsList className="h-auto flex-wrap justify-start gap-1 bg-muted/40 p-1">
          <TabsTrigger value="mining" className="text-sm">
            Mineração (global)
          </TabsTrigger>
          <TabsTrigger value="library" className="text-sm">
            Biblioteca manual
          </TabsTrigger>
        </TabsList>
      </Tabs>

      <Card>
        <CardHeader>
          <CardTitle className="text-base flex flex-wrap items-center gap-2">
            {activeTab === "mining" ? "Ingestão automática (source)" : "Sem proveniência mining (manual)"}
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
            </div>
          ) : !userId ? (
            <p className="text-sm text-muted-foreground">Inicia sessão para ver o catálogo.</p>
          ) : error ? (
            <p className="text-sm text-destructive whitespace-pre-wrap">{error}</p>
          ) : !data ? (
            <div className="space-y-2">
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
            </div>
          ) : rows.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              {activeTab === "mining"
                ? "Nenhum produto da mineração. Ativa workers AM ou NEXUS_MINING_STUB_PERSIST."
                : "Nenhum produto só manual (sem campo source). Cria produtos na Nova campanha ou importa mais tarde."}
            </p>
          ) : (
            <div className="grid gap-3">
              <div className="flex flex-wrap gap-2">
                <Link href="/meus-produtos" className={buttonVariants({ variant: "default", size: "sm" })}>
                  Ir para Meus produtos
                </Link>
                <Link href="/campaigns/new" className={buttonVariants({ variant: "outline", size: "sm" })}>
                  Nova campanha
                </Link>
              </div>
              <InventoryDataTable
                data={rows}
                selected={new Set()}
                onToggle={() => {}}
                selectionMode="none"
                onToggleShortlist={onToggleShortlist}
                shortlistBusyId={shortlistBusyId}
              />
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
