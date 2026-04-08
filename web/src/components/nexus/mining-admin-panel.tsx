"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
import { cn } from "@/lib/utils";

/**
 * Botões “de verdade”: fundo sólido + texto branco + hover que muda cor de forma óbvia.
 * Usamos variant default e className por cima (tw-merge ganha sobre bg-primary do tema).
 */
const miningBtn = cn(
  "h-10 min-h-10 border-0 px-4 text-sm font-bold shadow-md",
  "transition-[transform,box-shadow,filter,background-color] duration-150 ease-out",
  "hover:shadow-xl hover:brightness-110 hover:-translate-y-0.5",
  "active:translate-y-0 active:brightness-95 active:shadow-md",
  "focus-visible:ring-4 focus-visible:ring-offset-2 focus-visible:ring-offset-background",
);

const miningMain = cn(miningBtn, "bg-primary text-primary-foreground focus-visible:ring-primary/60");
const miningRadarOnly = cn(
  miningBtn,
  "bg-sky-600 text-white hover:bg-sky-500 focus-visible:ring-sky-400",
  "dark:bg-sky-500 dark:hover:bg-sky-400",
);
const miningAliOnly = cn(
  miningBtn,
  "bg-violet-600 text-white hover:bg-violet-500 focus-visible:ring-violet-400",
  "dark:bg-violet-500 dark:hover:bg-violet-400",
);
const miningQueueMain = cn(
  miningBtn,
  "min-w-[12rem] bg-emerald-700 text-white hover:bg-emerald-600 focus-visible:ring-emerald-500",
  "dark:bg-emerald-600 dark:hover:bg-emerald-500",
);
const miningQueueSm = cn(
  miningBtn,
  "bg-teal-700 text-white hover:bg-teal-600 focus-visible:ring-teal-500",
  "dark:bg-teal-600 dark:hover:bg-teal-500",
);
const miningDemo = cn(
  miningBtn,
  "bg-amber-600 text-white hover:bg-amber-500 focus-visible:ring-amber-400",
  "dark:bg-amber-500 dark:hover:bg-amber-400",
);

/** Um botão por marketplace AM-3 (cor + fila distinta para não misturar com o radar completo). */
const am3PerChannelSync = {
  meli_br: cn(miningBtn, "bg-orange-700 text-white hover:bg-orange-600 focus-visible:ring-orange-500"),
  shopee_br: cn(miningBtn, "bg-rose-700 text-white hover:bg-rose-600 focus-visible:ring-rose-500"),
  amazon_com_br: cn(miningBtn, "bg-amber-800 text-white hover:bg-amber-700 focus-visible:ring-amber-600"),
  magalu_br: cn(miningBtn, "bg-blue-800 text-white hover:bg-blue-700 focus-visible:ring-blue-600"),
} as const;

const am3PerChannelQueue = {
  meli_br: cn(miningBtn, "bg-orange-900/90 text-white hover:bg-orange-800 focus-visible:ring-orange-600"),
  shopee_br: cn(miningBtn, "bg-rose-900/90 text-white hover:bg-rose-800 focus-visible:ring-rose-600"),
  amazon_com_br: cn(miningBtn, "bg-amber-950 text-white hover:bg-amber-900 focus-visible:ring-amber-700"),
  magalu_br: cn(miningBtn, "bg-blue-950 text-white hover:bg-blue-900 focus-visible:ring-blue-700"),
} as const;

const AM3_CHANNEL_ROWS: { id: keyof typeof am3PerChannelSync; label: string }[] = [
  { id: "meli_br", label: "Mercado Livre" },
  { id: "shopee_br", label: "Shopee BR" },
  { id: "amazon_com_br", label: "Amazon BR" },
  { id: "magalu_br", label: "Magazine Luiza" },
];

type Props = {
  userId: string;
};

function miningRequestBody(
  jobs: ("aliexpress" | "marketplace_spy")[],
  spyChannelIds?: string[],
): Record<string, unknown> {
  const body: Record<string, unknown> = { jobs };
  if (spyChannelIds && spyChannelIds.length > 0) {
    body.spy_channel_ids = spyChannelIds;
  }
  return body;
}

/**
 * Ações de mineração (síncrono, Celery, seed demo). Parâmetros NEXUS_* ficam no separador Configuração.
 */
export function MiningAdminPanel({ userId }: Props) {
  const uidQ = `user_id=${encodeURIComponent(userId)}`;

  const [miningBusy, setMiningBusy] = useState(false);
  const [miningFeedback, setMiningFeedback] = useState<string | null>(null);
  const [syncBusy, setSyncBusy] = useState(false);
  const [syncFeedback, setSyncFeedback] = useState<string | null>(null);
  const [seedDemoBusy, setSeedDemoBusy] = useState(false);
  const [seedDemoFeedback, setSeedDemoFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function enqueueMining(jobs: ("aliexpress" | "marketplace_spy")[], spyChannelIds?: string[]) {
    setMiningBusy(true);
    setMiningFeedback(null);
    setError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const res = await fetch(`/api/nexus/tenant/admin/mining/run?${uidQ}`, {
        method: "POST",
        headers: { ...auth, "Content-Type": "application/json" },
        body: JSON.stringify(miningRequestBody(jobs, spyChannelIds)),
      });
      const text = await res.text();
      if (!res.ok) {
        setError(text || res.statusText);
        return;
      }
      try {
        const data = JSON.parse(text) as {
          message?: string;
          tasks?: { task_name: string; task_id: string }[];
        };
        const ids = (data.tasks ?? []).map((t) => `${t.task_name}: ${t.task_id}`).join("\n");
        setMiningFeedback([data.message, ids].filter(Boolean).join("\n\n"));
      } catch {
        setMiningFeedback(text);
      }
    } finally {
      setMiningBusy(false);
    }
  }

  async function executeSyncMining(jobs: ("aliexpress" | "marketplace_spy")[], spyChannelIds?: string[]) {
    setSyncBusy(true);
    setSyncFeedback(null);
    setError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const res = await fetch(`/api/nexus/tenant/admin/mining/execute-sync?${uidQ}`, {
        method: "POST",
        headers: { ...auth, "Content-Type": "application/json" },
        body: JSON.stringify(miningRequestBody(jobs, spyChannelIds)),
      });
      const text = await res.text();
      if (!res.ok) {
        setError(text || res.statusText);
        return;
      }
      try {
        const data = JSON.parse(text) as Record<string, unknown>;
        const spy = data.marketplace_spy as { spy_mode?: string } | undefined;
        let body = JSON.stringify(data, null, 2);
        if (spy?.spy_mode === "stub") {
          body =
            "⚠️ O servidor está em modo STUB (NEXUS_MARKETPLACE_SPY_MODE=stub): não vais encher a vitrine com links reais. " +
            "Em Configuração → Mineração (ou env) define playwright. " +
            "URLs stub.nexus-drop.invalid já não são gravadas na vitrine pública sem NEXUS_MINING_STUB_PERSIST.\n\n" +
            body;
        }
        setSyncFeedback(body);
      } catch {
        setSyncFeedback(text);
      }
    } finally {
      setSyncBusy(false);
    }
  }

  async function seedDemoProducts() {
    setSeedDemoBusy(true);
    setSeedDemoFeedback(null);
    setError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const res = await fetch(`/api/nexus/tenant/admin/mining/seed-demo?${uidQ}`, {
        method: "POST",
        headers: { ...auth, "Content-Type": "application/json" },
        body: JSON.stringify({ count: 3 }),
      });
      const text = await res.text();
      if (!res.ok) {
        setError(text || res.statusText);
        return;
      }
      try {
        const data = JSON.parse(text) as { message?: string; product_ids?: number[] };
        const ids =
          data.product_ids?.length !== undefined
            ? `product_ids: ${data.product_ids.join(", ")}`
            : "";
        setSeedDemoFeedback([data.message, ids].filter(Boolean).join("\n"));
      } catch {
        setSeedDemoFeedback(text);
      }
    } finally {
      setSeedDemoBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <p className="text-sm text-muted-foreground">
        Radar <strong className="font-medium text-foreground">AM-3</strong> (ML, Shopee BR, Amazon BR, Magalu) e stub{" "}
        <strong className="font-medium text-foreground">AM-2</strong> (AliExpress).{" "}
        <strong className="font-medium text-foreground">Executar agora</strong> alimenta a{" "}
        <span className="font-medium text-foreground">vitrine pública</span> de produtos minerados (todos os utilizadores veem a
        mesma lista e criam campanhas a partir dela). Modo legado num só tenant:{" "}
        <code className="text-xs bg-muted px-1 rounded">NEXUS_MINING_PRIVATE_ASSIGN_ONLY</code> +{" "}
        <code className="text-xs bg-muted px-1 rounded">NEXUS_MINING_ASSIGN_USER_ID</code>. Beat: AM-3 hora a hora (min. 10 UTC),
        AM-2 1×/dia — ajustes em{" "}
        <strong className="font-medium text-foreground">Configuração</strong> (categoria Mineração). Por defeito o radar grava
        até <strong className="font-medium text-foreground">200</strong> produtos por tick (
        <code className="text-xs bg-muted px-1 rounded">NEXUS_MARKETPLACE_SPY_MAX_STUB_PERSISTS_PER_TICK</code>
        , teto 500); se na base estiver <strong className="font-medium text-foreground">1</strong>, atualiza ou remove essa
        chave.
      </p>
      {error ? <p className="text-sm text-destructive whitespace-pre-wrap">{error}</p> : null}

      <div className="space-y-3 rounded-lg border border-border p-4">
        <h2 className="text-sm font-semibold">Correr agora</h2>
        <div className="space-y-3 rounded-lg border-2 border-border bg-card p-4 shadow-inner">
          <p className="text-xs font-semibold uppercase tracking-wide text-foreground">Síncrono (sem cron, sem Celery)</p>
          <p className="text-xs text-muted-foreground">
            Corre no processo da API; pode demorar (HTTP aos marketplaces).
          </p>
          <div className="flex flex-wrap gap-3">
            <Button
              type="button"
              variant="default"
              className={cn(miningMain, "px-5")}
              disabled={syncBusy || miningBusy || seedDemoBusy}
              onClick={() => void executeSyncMining(["marketplace_spy", "aliexpress"])}
            >
              Executar 1 → 2 agora (AM-3 + AM-2)
            </Button>
            <Button
              type="button"
              variant="default"
              className={miningRadarOnly}
              disabled={syncBusy || miningBusy || seedDemoBusy}
              onClick={() => void executeSyncMining(["marketplace_spy"])}
            >
              Só radar AM-3 agora
            </Button>
            <Button
              type="button"
              variant="default"
              className={miningAliOnly}
              disabled={syncBusy || miningBusy || seedDemoBusy}
              onClick={() => void executeSyncMining(["aliexpress"])}
            >
              Só AM-2 agora
            </Button>
          </div>

          <div className="space-y-2 rounded-md border border-dashed border-border bg-muted/30 p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-foreground">
              AM-3 por marketplace (só um canal)
            </p>
            <p className="text-xs text-muted-foreground">
              Corres só Playwright/stub desse site — útil para isolar Mercado Livre, Shopee, etc., sem misturar
              com os outros no mesmo tick.
            </p>
            <div className="flex flex-wrap gap-2">
              {AM3_CHANNEL_ROWS.map((ch) => (
                <Button
                  key={`sync-${ch.id}`}
                  type="button"
                  variant="default"
                  className={cn(am3PerChannelSync[ch.id], "min-h-9 h-9 px-3 text-xs")}
                  disabled={syncBusy || miningBusy || seedDemoBusy}
                  onClick={() => void executeSyncMining(["marketplace_spy"], [ch.id])}
                >
                  {ch.label} — agora
                </Button>
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              {AM3_CHANNEL_ROWS.map((ch) => (
                <Button
                  key={`q-${ch.id}`}
                  type="button"
                  variant="default"
                  className={cn(am3PerChannelQueue[ch.id], "min-h-9 h-9 px-3 text-xs")}
                  disabled={miningBusy || syncBusy}
                  onClick={() => void enqueueMining(["marketplace_spy"], [ch.id])}
                >
                  {ch.label} — fila
                </Button>
              ))}
            </div>
          </div>

          {syncBusy ? <p className="text-xs text-muted-foreground">A executar mineração…</p> : null}
          {syncFeedback ? (
            <pre className="max-h-64 overflow-auto text-xs whitespace-pre-wrap rounded-md bg-muted p-3 font-mono">
              {syncFeedback}
            </pre>
          ) : null}
        </div>

        <p className="text-xs font-semibold uppercase tracking-wide text-foreground">Fila Celery (worker + Redis)</p>
        <div className="flex flex-wrap gap-3 rounded-lg border-2 border-border bg-card p-4">
          <Button
            type="button"
            variant="default"
            className={miningQueueMain}
            disabled={miningBusy || syncBusy}
            onClick={() => void enqueueMining(["marketplace_spy", "aliexpress"])}
          >
            Enfileirar 1 → 2 (AM-3 + AM-2)
          </Button>
          <Button
            type="button"
            variant="default"
            className={miningQueueSm}
            disabled={miningBusy || syncBusy}
            onClick={() => void enqueueMining(["marketplace_spy"])}
          >
            Só AM-3
          </Button>
          <Button
            type="button"
            variant="default"
            className={miningQueueSm}
            disabled={miningBusy || syncBusy}
            onClick={() => void enqueueMining(["aliexpress"])}
          >
            Só AM-2
          </Button>
        </div>
        {miningBusy ? <p className="text-xs text-muted-foreground">A enfileirar…</p> : null}
        {miningFeedback ? (
          <pre className="text-xs whitespace-pre-wrap rounded-md bg-muted p-3 font-mono">{miningFeedback}</pre>
        ) : null}

        <div className="border-t border-border pt-3 space-y-2">
          <p className="text-xs text-muted-foreground">
            <strong className="font-medium text-foreground">Demo rápida:</strong> insere 3 produtos com{" "}
            <code className="text-xs bg-muted px-1 rounded">source</code> na vitrine pública (vê em{" "}
            <code className="text-xs bg-muted px-1 rounded">/produtos</code>).
          </p>
          <Button
            type="button"
            variant="default"
            className={miningDemo}
            disabled={seedDemoBusy || miningBusy || syncBusy}
            onClick={() => void seedDemoProducts()}
          >
            Inserir 3 produtos demo (vitrine pública)
          </Button>
          {seedDemoBusy ? <p className="text-xs text-muted-foreground">A gravar…</p> : null}
          {seedDemoFeedback ? (
            <pre className="text-xs whitespace-pre-wrap rounded-md bg-muted p-3 font-mono">{seedDemoFeedback}</pre>
          ) : null}
        </div>
      </div>
    </div>
  );
}
