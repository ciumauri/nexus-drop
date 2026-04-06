"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { getSupabaseBrowser } from "@/lib/supabase/client";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
import { InventoryDataTable } from "@/components/nexus/inventory-data-table";
import { toast } from "sonner";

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

export function ProductsPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const tabParam = searchParams.get("tab");
  const isLibraryRedirect = tabParam === "library";

  const [data, setData] = useState<ProductListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [shortlistBusyId, setShortlistBusyId] = useState<number | null>(null);

  useEffect(() => {
    if (tabParam === "library") {
      router.replace("/meus-produtos", { scroll: false });
      return;
    }
    if (tabParam === "mining" || tabParam === "mined") {
      router.replace("/produtos", { scroll: false });
    }
  }, [router, tabParam]);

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
      `/api/nexus/product/list?limit=100&mined_only=true&user_id=${encodeURIComponent(userId)}`,
      { headers: { ...auth } },
    );
    if (!r.ok) throw new Error(await r.text());
    const rows = (await r.json()) as ProductListItem[];
    setData(Array.isArray(rows) ? rows : []);
  }, [userId]);

  useEffect(() => {
    let cancelled = false;
    if (isLibraryRedirect) {
      return () => {
        cancelled = true;
      };
    }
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
  }, [userId, refetch, isLibraryRedirect]);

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
        if (inShortlist) {
          toast.success("Adicionado a Meus produtos.");
        }
      } catch (e) {
        const msg = e instanceof Error ? e.message : "Erro ao atualizar favoritos.";
        setError(msg);
        toast.error(msg);
      } finally {
        setShortlistBusyId(null);
      }
    },
    [userId],
  );

  if (isLibraryRedirect) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Produtos</h1>
        <p className="text-sm text-muted-foreground">
          Catálogo <strong>só da mineração</strong> (pipeline AM-*). Usa &quot;Adicionar&quot; para enviar ao atalho{" "}
          <Link href="/meus-produtos" className="font-medium text-primary underline-offset-4 hover:underline">
            Meus produtos
          </Link>
          . Produtos criados manualmente e campanhas em lote tratam-se em Meus produtos.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base flex flex-wrap items-center gap-2">
            Mineração (global)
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
            <div className="space-y-3 text-sm text-muted-foreground">
              <p>Ainda não há produtos <strong className="font-medium text-foreground">minerados</strong> para o teu utilizador (só entram linhas com <code className="text-xs bg-muted px-1 rounded">source</code> na base).</p>
              <ol className="list-decimal space-y-1.5 pl-5 text-xs">
                <li>
                  <strong className="font-medium text-foreground">Atalho (admin):</strong>{" "}
                  <Link href="/settings" className="text-primary underline-offset-4 hover:underline">
                    Definições
                  </Link>
                  {" → "}
                  separador Admin → <strong className="font-medium text-foreground">Inserir 3 produtos demo nesta conta</strong>.
                </li>
                <li>
                  <strong className="font-medium text-foreground">Mineração real (4 marketplaces):</strong> Celery + Redis; em
                  Admin define{" "}
                  <code className="rounded bg-muted px-1">NEXUS_MINING_ASSIGN_USER_ID</code> igual ao UUID abaixo (ou stub
                  persist + UUID). O radar corre <strong className="font-medium text-foreground">de hora em hora</strong> (Beat).
                </li>
              </ol>
              {userId ? (
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:gap-3 rounded-md border border-border bg-muted/40 p-3 text-xs">
                  <span className="font-mono break-all text-foreground">{userId}</span>
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    className="shrink-0"
                    onClick={() => void navigator.clipboard.writeText(userId)}
                  >
                    Copiar UUID
                  </Button>
                </div>
              ) : null}
            </div>
          ) : (
            <div className="grid gap-3">
              <div className="flex flex-wrap gap-2">
                <Link href="/meus-produtos" className={buttonVariants({ variant: "default", size: "sm" })}>
                  Ir para Meus produtos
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
