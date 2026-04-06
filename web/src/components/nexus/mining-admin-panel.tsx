"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";

type Props = {
  userId: string;
};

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

  async function enqueueMining(jobs: ("aliexpress" | "marketplace_spy")[]) {
    setMiningBusy(true);
    setMiningFeedback(null);
    setError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const res = await fetch(`/api/nexus/tenant/admin/mining/run?${uidQ}`, {
        method: "POST",
        headers: { ...auth, "Content-Type": "application/json" },
        body: JSON.stringify({ jobs }),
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

  async function executeSyncMining(jobs: ("aliexpress" | "marketplace_spy")[]) {
    setSyncBusy(true);
    setSyncFeedback(null);
    setError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const res = await fetch(`/api/nexus/tenant/admin/mining/execute-sync?${uidQ}`, {
        method: "POST",
        headers: { ...auth, "Content-Type": "application/json" },
        body: JSON.stringify({ jobs }),
      });
      const text = await res.text();
      if (!res.ok) {
        setError(text || res.statusText);
        return;
      }
      try {
        const data = JSON.parse(text) as Record<string, unknown>;
        setSyncFeedback(JSON.stringify(data, null, 2));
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
        <strong className="font-medium text-foreground">Configuração</strong> (categoria Mineração).
      </p>
      {error ? <p className="text-sm text-destructive whitespace-pre-wrap">{error}</p> : null}

      <div className="space-y-3 rounded-lg border border-border p-4">
        <h2 className="text-sm font-semibold">Correr agora</h2>
        <div className="space-y-2 rounded-md bg-muted/30 p-3">
          <p className="text-xs font-medium text-foreground">Síncrono (sem cron, sem Celery)</p>
          <p className="text-xs text-muted-foreground">
            Corre no processo da API; pode demorar (HTTP aos marketplaces).
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="default"
              disabled={syncBusy || miningBusy || seedDemoBusy}
              onClick={() => void executeSyncMining(["marketplace_spy", "aliexpress"])}
            >
              Executar 1 → 2 agora (AM-3 + AM-2)
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={syncBusy || miningBusy || seedDemoBusy}
              onClick={() => void executeSyncMining(["marketplace_spy"])}
            >
              Só radar AM-3 agora
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={syncBusy || miningBusy || seedDemoBusy}
              onClick={() => void executeSyncMining(["aliexpress"])}
            >
              Só AM-2 agora
            </Button>
          </div>
          {syncBusy ? <p className="text-xs text-muted-foreground">A executar mineração…</p> : null}
          {syncFeedback ? (
            <pre className="max-h-64 overflow-auto text-xs whitespace-pre-wrap rounded-md bg-muted p-3 font-mono">
              {syncFeedback}
            </pre>
          ) : null}
        </div>

        <p className="text-xs text-muted-foreground">Fila Celery (worker + Redis):</p>
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={miningBusy || syncBusy}
            onClick={() => void enqueueMining(["marketplace_spy", "aliexpress"])}
          >
            Enfileirar 1 → 2 (AM-3 + AM-2)
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={miningBusy || syncBusy}
            onClick={() => void enqueueMining(["marketplace_spy"])}
          >
            Só AM-3
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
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
            variant="outline"
            size="sm"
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
