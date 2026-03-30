"use client";

import { useState } from "react";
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

export function CampaignNewPage() {
  const [url, setUrl] = useState("");
  const [name, setName] = useState("");
  const [cost, setCost] = useState("25");
  const [selectedSin, setSelectedSin] = useState<NexusSin | null>(null);
  const [activeTab, setActiveTab] = useState<string>(NEXUS_SINS[0]);
  const mut = useCampaignGenerate();

  const result = mut.data as Record<string, unknown> | undefined;
  const copySnippet =
    typeof result === "object" && result !== null
      ? JSON.stringify(result, null, 2).slice(0, 1200)
      : "Execute a geracao para ver a resposta da API aqui (mapear campos reais depois).";

  return (
    <div className="space-y-8 max-w-6xl">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Nova campanha</h1>
        <p className="text-sm text-muted-foreground">
          URL do AliExpress, processamento na API FastAPI, abas por pecado capital.
        </p>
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
              onChange={(e) => setUrl(e.target.value)}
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
                onChange={(e) => setName(e.target.value)}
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
                onChange={(e) => setCost(e.target.value)}
              />
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              onClick={() =>
                mut.mutate({
                  name: name || "Produto",
                  cost_usd: parseFloat(cost) || 0,
                  aliexpress_url: url || "https://example.com",
                })
              }
              disabled={mut.isPending}
            >
              {mut.isPending ? "Processando…" : "Gerar com IA"}
            </Button>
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
            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm flex items-center gap-2">
                    Copy — {s}
                    <Badge variant="outline" className="font-normal">
                      Prob. conversao (mock)
                    </Badge>
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <pre className="max-h-[360px] overflow-auto rounded-md bg-muted/50 p-3 text-xs leading-relaxed">
                    {mut.isSuccess ? copySnippet : "Aguardando geracao…"}
                  </pre>
                </CardContent>
              </Card>
              <MobilePreview
                title={name || "Titulo do anuncio"}
                body={
                  mut.isSuccess
                    ? copySnippet.slice(0, 400)
                    : "Preview do anuncio no estilo marketplace."
                }
                sin={s}
                conversionHint={mut.isSuccess ? "Alta (mock)" : "—"}
              />
            </div>
          </TabsContent>
        ))}
      </Tabs>
    </div>
  );
}
