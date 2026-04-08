"use client";

import type { ChangeEvent, KeyboardEvent } from "react";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { SinSelector } from "@/components/nexus/sin-selector";
import { MobilePreview } from "@/components/nexus/mobile-preview";
import { NEXUS_SINS, type NexusSin } from "@/components/nexus/sins";
import { useCampaignGenerate } from "@/hooks/use-campaign-generate";
import { getSupabaseBrowser } from "@/lib/supabase/client";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
import {
  getCopyVariantsForSin,
  narrowCampaignResponse,
  type CampaignGenerateResponse,
  type CopyVariant,
} from "@/lib/campaign-generate-types";

/** Subconjunto mínimo da sessão Supabase (evita depender da resolução de tipos só em `web/`). */
type SupabaseSessionShort = { user: { id: string } } | null;

async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    // fallback best-effort
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
  }
}

function TabSinPanel({
  sin,
  productName,
  hasCampaignResult,
  variants,
  primarySin,
  selectedKey,
  onSelectKey,
}: {
  sin: NexusSin;
  productName: string;
  hasCampaignResult: boolean;
  variants: CopyVariant[];
  primarySin: string | null;
  selectedKey: string | null;
  onSelectKey: (key: string) => void;
}) {
  const preview =
    (selectedKey ? variants.find((v) => v.key === selectedKey) : undefined) ??
    variants[0];
  const isPrimaryTab = primarySin === sin;

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle className="text-sm flex flex-wrap items-center gap-2">
            Copy — {sin}
            {isPrimaryTab ? (
              <Badge className="font-normal">Pecado primário (API)</Badge>
            ) : (
              <Badge variant="outline" className="font-normal">
                Variante por gatilho
              </Badge>
            )}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {!hasCampaignResult ? (
            <p className="text-sm text-muted-foreground">
              Aguardando geração… Use &quot;Gerar com IA&quot; para carregar as
              copies.
            </p>
          ) : variants.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Nenhuma variante <code className="text-xs">{sin}_*</code> na resposta
              da API.
            </p>
          ) : (
            variants.map((v) => (
              <div
                key={v.key}
                role="button"
                tabIndex={0}
                aria-pressed={v.key === preview?.key}
                onClick={() => onSelectKey(v.key)}
                onKeyDown={(e: KeyboardEvent<HTMLDivElement>) => {
                  if (e.key === "Enter" || e.key === " ") onSelectKey(v.key);
                }}
                className={[
                  "space-y-2 rounded-lg border p-3 outline-none transition-colors",
                  v.key === preview?.key
                    ? "border-primary/50 bg-primary/5 ring-1 ring-primary/30"
                    : "border-border/80 bg-muted/30 hover:bg-muted/40",
                ].join(" ")}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-mono text-muted-foreground">
                    {v.key}
                  </span>
                  {v.key === preview?.key ? (
                    <Badge variant="secondary" className="font-normal">
                      Selecionado
                    </Badge>
                  ) : null}
                </div>
                <p className="text-sm font-semibold leading-snug">
                  {v.headline_mobile}
                </p>
                <p className="text-xs text-muted-foreground whitespace-pre-wrap leading-relaxed">
                  {v.body_text}
                </p>
                <p className="text-xs font-medium text-primary">{v.cta_text}</p>
              </div>
            ))
          )}
        </CardContent>
      </Card>
      <MobilePreview
        title={preview?.headline_mobile ?? productName}
        body={
          preview?.body_text ??
          (hasCampaignResult
            ? "Nenhuma headline/corpo para este gatilho."
            : "Preview do anúncio no estilo marketplace.")
        }
        cta={preview?.cta_text}
        sin={sin}
        conversionHint={
          hasCampaignResult ? (preview ? "Alta (mock)" : "Sem copy") : "—"
        }
      />
    </div>
  );
}

export function CampaignNewPage() {
  const searchParams = useSearchParams();
  const existingProductId = useMemo(() => {
    const raw =
      searchParams.get("existing_product_id") ?? searchParams.get("product_id");
    if (!raw) return null;
    const n = parseInt(raw, 10);
    return Number.isFinite(n) && n > 0 ? n : null;
  }, [searchParams]);

  const [url, setUrl] = useState("");
  const [name, setName] = useState("");
  const [cost, setCost] = useState("25");
  const [prefillLoading, setPrefillLoading] = useState(false);
  const [prefillError, setPrefillError] = useState<string | null>(null);
  const [selectedSin, setSelectedSin] = useState<NexusSin | null>(null);
  const [activeTab, setActiveTab] = useState<string>(NEXUS_SINS[0]);
  const [activePromptTab, setActivePromptTab] = useState<string>(NEXUS_SINS[0]);
  const [selectedCopyKeyBySin, setSelectedCopyKeyBySin] = useState<
    Partial<Record<NexusSin, string>>
  >({});
  const mut = useCampaignGenerate();
  const [userId, setUserId] = useState<string | null>(null);

  useEffect(() => {
    const supabase = getSupabaseBrowser();
    if (!supabase) return;
    void supabase.auth.getSession().then((res: { data: { session: SupabaseSessionShort } }) => {
      setUserId(res.data.session?.user.id ?? null);
    });
    const { data: sub } = supabase.auth.onAuthStateChange(
      (_event: string, session: SupabaseSessionShort) => {
        setUserId(session?.user.id ?? null);
      },
    );
    return () => sub.subscription.unsubscribe();
  }, []);

  useEffect(() => {
    if (!existingProductId || !userId) return;
    let cancelled = false;
    setPrefillLoading(true);
    setPrefillError(null);
    void (async () => {
      try {
        const auth = await getNexusAuthHeaders();
        const q = new URLSearchParams({ user_id: userId });
        const res = await fetch(`/api/nexus/product/${existingProductId}?${q}`, {
          headers: { ...auth },
        });
        if (!res.ok) {
          throw new Error((await res.text()) || res.statusText);
        }
        const j = (await res.json()) as Record<string, unknown>;
        if (cancelled) return;
        setName(String(j.name ?? ""));
        const c = j.cost_usd;
        setCost(typeof c === "number" ? String(c) : String(c ?? "0"));
        setUrl(String(j.aliexpress_url || j.external_url || ""));
      } catch (e) {
        if (!cancelled) {
          setPrefillError(e instanceof Error ? e.message : "Erro ao carregar produto.");
        }
      } finally {
        if (!cancelled) setPrefillLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [existingProductId, userId]);

  const effectiveRaw = (mut.data as CampaignGenerateResponse | undefined) ?? null;
  const payload = narrowCampaignResponse(effectiveRaw);
  const hasCampaignResult =
    payload !== null &&
    Boolean(
      payload.product ||
        (payload.copies && Object.keys(payload.copies).length > 0) ||
        (payload.image_prompts && Object.keys(payload.image_prompts).length > 0)
    );

  const stored = effectiveRaw as CampaignGenerateResponse | null;
  const campaignId = stored?.campaign_id;
  const persistedAt = stored?.persisted_at;

  const productName =
    payload?.product?.name?.trim() || name.trim() || "Produto";

  // Quando muda a resposta, garante uma seleção por pecado (default: primeira variante).
  useEffect(() => {
    if (!payload?.copies) return;
    setSelectedCopyKeyBySin((prev: Partial<Record<NexusSin, string>>) => {
      let changed = false;
      const next = { ...prev };
      for (const sin of NEXUS_SINS) {
        const vars = getCopyVariantsForSin(payload.copies, sin);
        if (vars.length === 0) continue;
        const current = next[sin];
        const stillExists = current
          ? vars.some((v) => v.key === current)
          : false;
        if (!current || !stillExists) {
          next[sin] = vars[0].key;
          changed = true;
        }
      }
      return changed ? next : prev;
    });
  }, [payload?.copies]);

  return (
    <div className="space-y-8 max-w-6xl">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Nova campanha</h1>
        <p className="text-sm text-muted-foreground">
          {existingProductId
            ? `Produto #${existingProductId}: dados carregados da base; podes gerar só com o ID existente.`
            : "URL do AliExpress, processamento na API FastAPI, abas por pecado capital."}
        </p>
        {prefillError ? (
          <p className="text-sm text-destructive mt-2 whitespace-pre-wrap">{prefillError}</p>
        ) : null}
        {prefillLoading ? (
          <p className="text-xs text-muted-foreground mt-2">A carregar produto…</p>
        ) : null}
        {mut.isSuccess && campaignId !== undefined ? (
          <p className="text-xs text-muted-foreground mt-2">
            Campanha #{campaignId} gravada no PostgreSQL após a geração.
          </p>
        ) : null}
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Fábrica de impulso</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <label className="text-xs font-medium text-muted-foreground">
              URL AliExpress
            </label>
            <Input
              placeholder="https://www.aliexpress.com/item/..."
              value={url}
              onChange={(e: ChangeEvent<HTMLInputElement>) => setUrl(e.target.value)}
              className="h-11 text-base"
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <label className="text-xs font-medium text-muted-foreground">
                Nome do produto
              </label>
              <Input
                value={name}
                onChange={(e: ChangeEvent<HTMLInputElement>) => setName(e.target.value)}
                placeholder="Ex.: Smartwatch"
              />
            </div>
            <div className="space-y-2">
              <label className="text-xs font-medium text-muted-foreground">
                Custo (USD)
              </label>
              <Input
                type="number"
                step="0.01"
                value={cost}
                onChange={(e: ChangeEvent<HTMLInputElement>) => setCost(e.target.value)}
              />
            </div>
          </div>
          <div className="flex flex-wrap gap-2 items-center">
            <Button
              onClick={() => {
                if (existingProductId) {
                  mut.mutate({
                    existing_product_id: existingProductId,
                    user_id: userId ?? undefined,
                  });
                  return;
                }
                mut.mutate({
                  name: name || "Produto",
                  cost_usd: parseFloat(cost) || 0,
                  aliexpress_url: url || "https://example.com",
                  user_id: userId ?? undefined,
                });
              }}
              disabled={
                mut.isPending ||
                (Boolean(getSupabaseBrowser()) && !userId) ||
                (Boolean(existingProductId) && prefillLoading)
              }
            >
              {mut.isPending ? "Processando…" : "Gerar com IA"}
            </Button>
            {Boolean(getSupabaseBrowser()) && !userId ? (
              <Badge variant="outline">Sessão a carregar…</Badge>
            ) : null}
            {mut.isError ? (
              <Badge variant="destructive">Erro na API</Badge>
            ) : null}
          </div>
        </CardContent>
      </Card>

      {mut.isPending ? (
        <div className="space-y-3">
          <Skeleton className="h-10 w-full max-w-md" />
          <Skeleton className="h-48 w-full" />
        </div>
      ) : null}

      <div className="space-y-3">
        <h2 className="text-sm font-medium text-muted-foreground">
          Destaque visual do pecado (selecao manual; IA pode sobrescrever no backend)
        </h2>
        <SinSelector
          value={selectedSin}
          onChange={setSelectedSin}
          disabled={mut.isPending}
        />
      </div>

      {hasCampaignResult && payload?.product ? (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Produto (resposta da API)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <p className="font-medium">{payload.product.name ?? productName}</p>
            <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
              {typeof (payload.product as { listing_price_brl?: number }).listing_price_brl ===
              "number" ? (
                <Badge variant="secondary">
                  Lista (R$){" "}
                  {(payload.product as { listing_price_brl: number }).listing_price_brl.toFixed(2)}
                </Badge>
              ) : null}
              {typeof payload.product.cost_usd === "number" ? (
                <Badge variant="outline">Custo fornecedor USD {payload.product.cost_usd}</Badge>
              ) : null}
              {payload.product.prices
                ? Object.entries(payload.product.prices).map(([cur, val]) => (
                    <Badge key={cur} variant="outline">
                      {cur} {typeof val === "number" ? val.toFixed(2) : val}
                    </Badge>
                  ))
                : null}
            </div>
            {payload.strategy?.cognitive_arbitrage?.justificativa ? (
              <p className="text-xs text-muted-foreground leading-relaxed border-t pt-2 mt-2">
                {payload.strategy.cognitive_arbitrage.justificativa}
              </p>
            ) : null}
          </CardContent>
        </Card>
      ) : null}

      {hasCampaignResult ? (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm flex items-center gap-2">
              Prompts de imagem (API)
              {payload?.image_prompts ? (
                <Badge variant="secondary" className="font-normal">
                  {Object.keys(payload.image_prompts).length}
                </Badge>
              ) : (
                <Badge variant="outline" className="font-normal">
                  0
                </Badge>
              )}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {!payload?.image_prompts ||
            Object.keys(payload.image_prompts).length === 0 ? (
              <p className="text-sm text-muted-foreground">
                Nenhum prompt de imagem retornado pela API para esta campanha.
              </p>
            ) : (
              <Tabs value={activePromptTab} onValueChange={setActivePromptTab}>
                <TabsList className="flex h-auto min-h-10 w-full flex-wrap justify-start gap-1 bg-muted/40 p-1">
                  {NEXUS_SINS.map((s) => (
                    <TabsTrigger
                      key={s}
                      value={s}
                      className="text-xs sm:text-sm px-2 py-1.5 data-[state=active]:ring-1 data-[state=active]:ring-primary/40"
                    >
                      {s}
                    </TabsTrigger>
                  ))}
                </TabsList>
                {NEXUS_SINS.map((s) => {
                  const prompt = payload?.image_prompts?.[s];
                  return (
                    <TabsContent key={s} value={s} className="mt-4 space-y-2">
                      {!prompt ? (
                        <p className="text-sm text-muted-foreground">
                          Sem prompt <code className="text-xs">{s}</code> na
                          resposta da API.
                        </p>
                      ) : (
                        <>
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="text-xs text-muted-foreground font-mono">
                              image_prompts.{s}
                            </span>
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => copyText(prompt)}
                            >
                              Copiar
                            </Button>
                          </div>
                          <pre className="max-h-[360px] overflow-auto rounded-lg border border-border/80 bg-muted/30 p-3 text-xs leading-relaxed whitespace-pre-wrap">
                            {prompt}
                          </pre>
                        </>
                      )}
                    </TabsContent>
                  );
                })}
              </Tabs>
            )}
          </CardContent>
        </Card>
      ) : null}

      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="flex h-auto min-h-10 w-full flex-wrap justify-start gap-1 bg-muted/40 p-1">
          {NEXUS_SINS.map((s) => (
            <TabsTrigger
              key={s}
              value={s}
              className="text-xs sm:text-sm px-2 py-1.5 data-[state=active]:ring-1 data-[state=active]:ring-primary/40"
            >
              {s}
            </TabsTrigger>
          ))}
        </TabsList>
        {NEXUS_SINS.map((s) => (
          <TabsContent key={s} value={s} className="mt-6">
            <TabSinPanel
              sin={s}
              productName={productName}
              hasCampaignResult={hasCampaignResult}
              variants={getCopyVariantsForSin(payload?.copies, s)}
              primarySin={
                payload?.strategy?.cognitive_arbitrage?.pecado_primario ?? null
              }
              selectedKey={selectedCopyKeyBySin[s] ?? null}
              onSelectKey={(key) =>
                setSelectedCopyKeyBySin((prev: Partial<Record<NexusSin, string>>) => ({
                  ...prev,
                  [s]: key,
                }))
              }
            />
          </TabsContent>
        ))}
      </Tabs>
    </div>
  );
}
