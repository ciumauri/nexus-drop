"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { MobilePreview } from "@/components/nexus/mobile-preview";
import { NEXUS_SINS, type NexusSin } from "@/components/nexus/sins";
import { getSupabaseBrowser } from "@/lib/supabase/client";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
import {
  getCopyVariantsForSin,
  narrowCampaignResponse,
  type CampaignGenerateResponse,
  type CopyVariant,
} from "@/lib/campaign-generate-types";
import {
  newBulkIdempotencyKey,
  postCampaignImagesGenerateWithQueue,
  type BulkTaskPollSnapshot,
} from "@/lib/nexus-bulk-async";
import { Progress } from "@/components/ui/progress";

function TabSinPanelReadonly({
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
            <p className="text-sm text-muted-foreground">A carregar campanha…</p>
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
                onKeyDown={(e) => {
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
        conversionHint={hasCampaignResult ? (preview ? "Alta (mock)" : "Sem copy") : "—"}
      />
    </div>
  );
}

export default function CampaignDetailPage() {
  const params = useParams<{ id: string }>();
  const campaignId = Number(params?.id);

  const [userId, setUserId] = useState<string | null>(null);
  const [data, setData] = useState<CampaignGenerateResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [activeTab, setActiveTab] = useState<string>(NEXUS_SINS[0]);
  const [activePromptTab, setActivePromptTab] = useState<string>(NEXUS_SINS[0]);
  const [selectedCopyKeyBySin, setSelectedCopyKeyBySin] = useState<
    Partial<Record<NexusSin, string>>
  >({});
  const [imgGenBusy, setImgGenBusy] = useState(false);
  const [imgGenError, setImgGenError] = useState<string | null>(null);
  const [imgGenProgress, setImgGenProgress] = useState<number | null>(null);
  const [imgGenStateLabel, setImgGenStateLabel] = useState<string | null>(null);
  const [coverSaveBusy, setCoverSaveBusy] = useState(false);
  const [coverSaveError, setCoverSaveError] = useState<string | null>(null);

  useEffect(() => {
    const supabase = getSupabaseBrowser();
    if (!supabase) return;
    supabase.auth.getSession().then(({ data: { session } }) => {
      setUserId(session?.user?.id ?? null);
    });
    const { data: sub } = supabase.auth.onAuthStateChange((_e, session) => {
      setUserId(session?.user?.id ?? null);
    });
    return () => sub.subscription.unsubscribe();
  }, []);

  useEffect(() => {
    if (!Number.isFinite(campaignId) || campaignId <= 0) {
      setError("ID de campanha inválido.");
      setLoading(false);
      return;
    }
    if (!userId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);

    void (async () => {
      try {
        const auth = await getNexusAuthHeaders();
        const r = await fetch(
          `/api/nexus/campaign/by-id/${campaignId}?user_id=${encodeURIComponent(userId)}`,
          { headers: { ...auth } },
        );
        if (!r.ok) throw new Error(await r.text());
        const raw = (await r.json()) as unknown;
        if (cancelled) return;
        setData(narrowCampaignResponse(raw));
      } catch (e) {
        if (cancelled) return;
        setError(e instanceof Error ? e.message : "Erro ao carregar campanha.");
        setData(null);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [campaignId, userId]);

  const payload = data;
  const hasCampaignResult =
    payload !== null &&
    Boolean(
      payload?.product ||
        (payload?.copies && Object.keys(payload.copies).length > 0) ||
        (payload?.image_prompts && Object.keys(payload.image_prompts).length > 0)
    );

  const productName = payload?.product?.name?.trim() || "Produto";
  const primarySin = payload?.strategy?.cognitive_arbitrage?.pecado_primario ?? null;

  useEffect(() => {
    if (!payload?.copies) return;
    setSelectedCopyKeyBySin((prev) => {
      let changed = false;
      const next = { ...prev };
      for (const sin of NEXUS_SINS) {
        const vars = getCopyVariantsForSin(payload.copies, sin);
        if (vars.length === 0) continue;
        const current = next[sin];
        const stillExists = current ? vars.some((v) => v.key === current) : false;
        if (!current || !stillExists) {
          next[sin] = vars[0].key;
          changed = true;
        }
      }
      return changed ? next : prev;
    });
  }, [payload?.copies]);

  const campaignMeta = useMemo(() => {
    if (!payload?.campaign_id) return null;
    return {
      id: payload.campaign_id,
      persistedAt: payload.persisted_at ?? null,
    };
  }, [payload?.campaign_id, payload?.persisted_at]);

  function applyImgGenProgress(snap: BulkTaskPollSnapshot) {
    setImgGenStateLabel(snap.state);
    setImgGenProgress(
      typeof snap.progress === "number" ? snap.progress : null,
    );
  }

  async function generateDalleImages() {
    if (!userId || !Number.isFinite(campaignId) || campaignId <= 0) return;
    setImgGenBusy(true);
    setImgGenError(null);
    setImgGenProgress(null);
    setImgGenStateLabel("PENDING");
    try {
      const auth = await getNexusAuthHeaders();
      const raw = await postCampaignImagesGenerateWithQueue({
        campaignId,
        headers: auth,
        userId,
        idempotencyKey: newBulkIdempotencyKey(),
        onProgress: applyImgGenProgress,
      });
      setData((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          generated_images: {
            ...(prev.generated_images ?? {}),
            ...(raw.generated as CampaignGenerateResponse["generated_images"]),
          },
        };
      });
    } catch (e) {
      setImgGenError(
        e instanceof Error ? e.message : "Falha ao gerar imagens.",
      );
    } finally {
      setImgGenBusy(false);
      setImgGenProgress(null);
      setImgGenStateLabel(null);
    }
  }

  async function saveCoverSin(sin: NexusSin | null) {
    if (!userId || !payload?.campaign_id) return;
    setCoverSaveBusy(true);
    setCoverSaveError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const r = await fetch(
        `/api/nexus/campaign/by-id/${payload.campaign_id}?user_id=${encodeURIComponent(userId)}`,
        {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
            ...auth,
          },
          body: JSON.stringify({ cover_image_sin: sin }),
        },
      );
      if (!r.ok) throw new Error(await r.text());
      const raw = (await r.json()) as unknown;
      setData(narrowCampaignResponse(raw));
    } catch (e) {
      setCoverSaveError(
        e instanceof Error ? e.message : "Erro ao gravar capa.",
      );
    } finally {
      setCoverSaveBusy(false);
    }
  }

  return (
    <div className="space-y-8 max-w-6xl">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Campanha #{campaignMeta?.id ?? campaignId}
          </h1>
          <p className="text-sm text-muted-foreground">
            Visualização de campanha existente.
          </p>
          {campaignMeta?.persistedAt ? (
            <p className="text-xs text-muted-foreground mt-2">
              Persistida em{" "}
              {new Date(campaignMeta.persistedAt).toLocaleString("pt-BR", {
                dateStyle: "short",
                timeStyle: "short",
              })}
            </p>
          ) : null}
        </div>
        <div className="flex flex-wrap gap-2">
          <Link href="/campaigns">
            <Button variant="outline">Voltar</Button>
          </Link>
          <Link href="/campaigns/new">
            <Button>Nova campanha</Button>
          </Link>
        </div>
      </div>

      {loading ? (
        <div className="space-y-3">
          <Skeleton className="h-10 w-full max-w-md" />
          <Skeleton className="h-48 w-full" />
        </div>
      ) : error ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Erro</CardTitle>
          </CardHeader>
          <CardContent className="text-sm text-destructive whitespace-pre-wrap">
            {error}
          </CardContent>
        </Card>
      ) : null}

      {hasCampaignResult ? (
        <>
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Produto (campanha)</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <p className="font-medium">{productName}</p>
              {payload?.product?.prices ? (
                <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
                  {Object.entries(payload.product.prices).map(([cur, val]) => (
                    <Badge key={cur} variant="outline">
                      {cur} {typeof val === "number" ? val.toFixed(2) : val}
                    </Badge>
                  ))}
                </div>
              ) : null}
              {payload?.strategy?.cognitive_arbitrage?.justificativa ? (
                <p className="text-xs text-muted-foreground leading-relaxed border-t pt-2 mt-2">
                  {payload.strategy.cognitive_arbitrage.justificativa}
                </p>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2">
                Prompts de imagem (API)
                {payload?.image_prompts ? (
                  <Badge variant="secondary" className="font-normal">
                    {Object.keys(payload.image_prompts).length}
                  </Badge>
                ) : null}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {payload?.image_prompts &&
              Object.keys(payload.image_prompts).length > 0 ? (
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={
                      imgGenBusy || !userId || !payload?.campaign_id
                    }
                    onClick={() => void generateDalleImages()}
                  >
                    {imgGenBusy
                      ? "A gerar (DALL·E)…"
                      : "Gerar imagens (DALL·E)"}
                  </Button>
                  <span className="text-xs text-muted-foreground">
                    Consome créditos OpenAI; URLs expiram (ver IMG-2 no roadmap).
                    Fila: progresso via SSE (sem polling).
                  </span>
                </div>
              ) : null}
              {imgGenBusy ? (
                <div className="space-y-1 max-w-md">
                  <Progress
                    aria-label="Progresso da geração DALL·E"
                    indeterminate={imgGenProgress === null}
                    value={imgGenProgress ?? 0}
                  />
                  {imgGenStateLabel ? (
                    <p className="text-[11px] text-muted-foreground font-mono">
                      {imgGenStateLabel}
                      {typeof imgGenProgress === "number"
                        ? ` · ${imgGenProgress}%`
                        : null}
                    </p>
                  ) : null}
                </div>
              ) : null}
              {imgGenError ? (
                <p className="text-sm text-destructive whitespace-pre-wrap">
                  {imgGenError}
                </p>
              ) : null}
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
                            <pre className="max-h-[360px] overflow-auto rounded-lg border border-border/80 bg-muted/30 p-3 text-xs leading-relaxed whitespace-pre-wrap">
                              {prompt}
                            </pre>
                            {payload?.generated_images?.[s]?.url ? (
                              <div className="mt-3 space-y-1">
                                <p className="text-xs text-muted-foreground">
                                  Pré-visualização (URL temporária da API)
                                </p>
                                {/* eslint-disable-next-line @next/next/no-img-element */}
                                <img
                                  src={payload.generated_images[s].url}
                                  alt={`Imagem gerada — ${s}`}
                                  className="max-h-72 max-w-full rounded-lg border object-contain bg-muted/20"
                                />
                              </div>
                            ) : null}
                          </>
                        )}
                      </TabsContent>
                    );
                  })}
                </Tabs>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Capa para publicação</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <p className="text-xs text-muted-foreground leading-relaxed">
                Em publicar em lote (ou síncrono a partir do registo na base), a
                primeira foto do anúncio segue o gatilho escolhido entre as imagens
                já geradas.
              </p>
              {NEXUS_SINS.every(
                (s) => !payload?.generated_images?.[s]?.url,
              ) ? (
                <p className="text-sm text-muted-foreground">
                  Gera imagens com DALL·E acima para poder definir a capa.
                </p>
              ) : (
                <fieldset
                  disabled={coverSaveBusy}
                  className="space-y-2 border border-border/60 rounded-lg p-3 bg-muted/20"
                >
                  <legend className="sr-only">Gatilho da capa</legend>
                  <label className="flex items-center gap-2 cursor-pointer text-sm">
                    <input
                      type="radio"
                      className="accent-primary"
                      name="cover_image_sin"
                      checked={!payload?.strategy?.cover_image_sin}
                      onChange={() => void saveCoverSin(null)}
                    />
                    <span>Primeira imagem gerada (automático)</span>
                  </label>
                  {NEXUS_SINS.map((s) => {
                    const u = payload?.generated_images?.[s]?.url;
                    if (!u) return null;
                    return (
                      <label
                        key={s}
                        className="flex items-center gap-2 cursor-pointer text-sm"
                      >
                        <input
                          type="radio"
                          className="accent-primary"
                          name="cover_image_sin"
                          checked={payload?.strategy?.cover_image_sin === s}
                          onChange={() => void saveCoverSin(s)}
                        />
                        <span>
                          {s}{" "}
                          <span className="text-xs text-muted-foreground font-normal">
                            (capa)
                          </span>
                        </span>
                      </label>
                    );
                  })}
                </fieldset>
              )}
              {coverSaveBusy ? (
                <p className="text-xs text-muted-foreground">A gravar…</p>
              ) : null}
              {coverSaveError ? (
                <p className="text-xs text-destructive whitespace-pre-wrap">
                  {coverSaveError}
                </p>
              ) : null}
            </CardContent>
          </Card>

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
                <TabSinPanelReadonly
                  sin={s}
                  productName={productName}
                  hasCampaignResult={hasCampaignResult}
                  variants={getCopyVariantsForSin(payload?.copies, s)}
                  primarySin={primarySin}
                  selectedKey={selectedCopyKeyBySin[s] ?? null}
                  onSelectKey={(key) =>
                    setSelectedCopyKeyBySin((prev) => ({ ...prev, [s]: key }))
                  }
                />
              </TabsContent>
            ))}
          </Tabs>
        </>
      ) : null}
    </div>
  );
}

