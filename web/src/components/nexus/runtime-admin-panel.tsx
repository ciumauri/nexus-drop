"use client";

/* eslint-disable react-hooks/set-state-in-effect -- load assíncrono; setState dentro de callbacks ao API */
import { useCallback, useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";

export type RuntimeSettingRow = {
  key: string;
  kind: string;
  label: string;
  description: string;
  category: string;
  default: unknown;
  effective_value: unknown;
  source: string;
};

type Props = {
  userId: string | null;
  /** Dados de `GET /tenant/admin/session`: evita um segundo round-trip ao abrir Definições. */
  prefetchedSettings?: RuntimeSettingRow[];
};

function buildDraftFromRows(settings: RuntimeSettingRow[]): Record<string, string> {
  const d: Record<string, string> = {};
  for (const r of settings) {
    d[r.key] = formatDraftValue(r.kind, r.effective_value);
  }
  return d;
}

export function RuntimeAdminPanel({ userId, prefetchedSettings }: Props) {
  const [rows, setRows] = useState<RuntimeSettingRow[] | null>(() =>
    prefetchedSettings !== undefined ? prefetchedSettings : null
  );
  const [draft, setDraft] = useState<Record<string, string>>(() =>
    prefetchedSettings !== undefined ? buildDraftFromRows(prefetchedSettings) : {}
  );
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [loaded, setLoaded] = useState(() => prefetchedSettings !== undefined);
  const [miningBusy, setMiningBusy] = useState(false);
  const [miningFeedback, setMiningFeedback] = useState<string | null>(null);
  const [syncBusy, setSyncBusy] = useState(false);
  const [syncFeedback, setSyncFeedback] = useState<string | null>(null);
  const [seedDemoBusy, setSeedDemoBusy] = useState(false);
  const [seedDemoFeedback, setSeedDemoFeedback] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!userId) return;
    setError(null);
    const auth = await getNexusAuthHeaders();
    const res = await fetch("/api/nexus/tenant/admin/runtime-settings", { headers: { ...auth } });
    if (!res.ok) {
      setError(await res.text());
      setRows([]);
      setLoaded(true);
      return;
    }
    const data = (await res.json()) as { settings: RuntimeSettingRow[] };
    const list = data.settings ?? [];
    setRows(list);
    setDraft(buildDraftFromRows(list));
    setLoaded(true);
  }, [userId]);

  useEffect(() => {
    if (!userId) return;
    if (prefetchedSettings !== undefined) {
      setRows(prefetchedSettings);
      setDraft(buildDraftFromRows(prefetchedSettings));
      setLoaded(true);
      setError(null);
      return;
    }
    void load();
  }, [userId, prefetchedSettings, load]);

  const byCategory = useMemo(() => {
    const m = new Map<string, RuntimeSettingRow[]>();
    for (const r of rows ?? []) {
      const c = r.category || "Outros";
      if (!m.has(c)) m.set(c, []);
      m.get(c)!.push(r);
    }
    return Array.from(m.entries()).sort(([a], [b]) => a.localeCompare(b));
  }, [rows]);

  async function saveAll() {
    if (!userId || !rows?.length) return;
    setSaving(true);
    setError(null);
    const auth = await getNexusAuthHeaders();
    const updates: Record<string, string | number | boolean> = {};
    for (const r of rows) {
      const raw = draft[r.key];
      if (raw === undefined) continue;
      if (r.kind === "bool") {
        updates[r.key] = raw === "1" || raw === "true";
      } else if (r.kind === "int") {
        updates[r.key] = parseInt(raw, 10);
      } else if (r.kind === "float") {
        updates[r.key] = parseFloat(raw);
      } else {
        updates[r.key] = raw;
      }
    }
    const res = await fetch("/api/nexus/tenant/admin/runtime-settings", {
      method: "PUT",
      headers: { ...auth, "Content-Type": "application/json" },
      body: JSON.stringify({ updates, remove_keys: [] }),
    });
    setSaving(false);
    if (!res.ok) {
      setError(await res.text());
      return;
    }
    await load();
  }

  async function enqueueMining(jobs: ("aliexpress" | "marketplace_spy")[]) {
    if (!userId) return;
    setMiningBusy(true);
    setMiningFeedback(null);
    setError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const res = await fetch("/api/nexus/tenant/admin/mining/run", {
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
    if (!userId) return;
    setSyncBusy(true);
    setSyncFeedback(null);
    setError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const res = await fetch("/api/nexus/tenant/admin/mining/execute-sync", {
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
    if (!userId) return;
    setSeedDemoBusy(true);
    setSeedDemoFeedback(null);
    setError(null);
    try {
      const auth = await getNexusAuthHeaders();
      const res = await fetch("/api/nexus/tenant/admin/mining/seed-demo", {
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

  async function resetKey(key: string) {
    if (!userId) return;
    setSaving(true);
    setError(null);
    const auth = await getNexusAuthHeaders();
    const res = await fetch("/api/nexus/tenant/admin/runtime-settings", {
      method: "PUT",
      headers: { ...auth, "Content-Type": "application/json" },
      body: JSON.stringify({ updates: {}, remove_keys: [key] }),
    });
    setSaving(false);
    if (!res.ok) {
      setError(await res.text());
      return;
    }
    await load();
  }

  if (!userId) {
    return <p className="text-sm text-muted-foreground">Inicie sessão.</p>;
  }

  if (!loaded && rows === null) {
    return <p className="text-sm text-muted-foreground">A carregar…</p>;
  }

  if (error && !rows?.length) {
    return <p className="text-sm text-destructive">{error}</p>;
  }

  return (
    <div className="space-y-6">
      <p className="text-sm text-muted-foreground">
        Valores gravados na base de dados substituem o <code className="text-xs bg-muted px-1 rounded">.env</code>{" "}
        para estas chaves. Segredos (API keys, URLs de infra) continuam só no ambiente.
      </p>
      {error ? <p className="text-sm text-destructive">{error}</p> : null}

      <div className="flex gap-2">
        <Button type="button" onClick={() => void saveAll()} disabled={saving || !rows?.length}>
          Guardar tudo
        </Button>
        <Button type="button" variant="outline" onClick={() => void load()} disabled={saving}>
          Recarregar
        </Button>
      </div>

      <div className="space-y-3 rounded-lg border border-border p-4">
        <h2 className="text-sm font-semibold">Mineração reversa (workers)</h2>
        <p className="text-xs text-muted-foreground">
          Fluxo canónico: <strong className="font-medium text-foreground">1.</strong> radar HTTP em ML, Shopee BR, Amazon BR e
          Magalu (AM-3) — <strong className="font-medium text-foreground">a cada hora</strong> (minuto 10 UTC) —{" "}
          <strong className="font-medium text-foreground">2.</strong> AliExpress (AM-2) 1×/dia. Gravação na vitrine:{" "}
          <code className="text-xs bg-muted px-1 rounded">NEXUS_MINING_ASSIGN_USER_ID</code> = UUID Supabase (ou stub persist +
          utilizador stub). Modo <code className="text-xs bg-muted px-1 rounded">NEXUS_MARKETPLACE_SPY_MODE=stub</code> só para
          testes.
        </p>

        <div className="space-y-2 rounded-md bg-muted/30 p-3">
          <p className="text-xs font-medium text-foreground">Correr agora (manual, sem cron, sem Celery)</p>
          <p className="text-xs text-muted-foreground">
            Executa no próprio servidor API — não precisa de worker nem Redis. O pedido pode demorar (chamadas HTTP aos
            marketplaces).
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="default"
              disabled={syncBusy || miningBusy || saving || seedDemoBusy}
              onClick={() => void executeSyncMining(["marketplace_spy", "aliexpress"])}
            >
              Executar 1 → 2 agora (AM-3 + AM-2)
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={syncBusy || miningBusy || saving || seedDemoBusy}
              onClick={() => void executeSyncMining(["marketplace_spy"])}
            >
              Só radar AM-3 agora
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={syncBusy || miningBusy || saving || seedDemoBusy}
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

        <p className="text-xs text-muted-foreground">Alternativa — enfileirar na fila Celery (requer worker + Redis):</p>
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={miningBusy || syncBusy || saving}
            onClick={() => void enqueueMining(["marketplace_spy", "aliexpress"])}
          >
            Enfileirar 1 → 2 (AM-3 + AM-2)
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={miningBusy || syncBusy || saving}
            onClick={() => void enqueueMining(["marketplace_spy"])}
          >
            Só 1 — radar (AM-3)
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={miningBusy || syncBusy || saving}
            onClick={() => void enqueueMining(["aliexpress"])}
          >
            Só 2 — AliExpress (AM-2)
          </Button>
        </div>
        {miningBusy ? <p className="text-xs text-muted-foreground">A enfileirar…</p> : null}
        {miningFeedback ? (
          <pre className="text-xs whitespace-pre-wrap rounded-md bg-muted p-3 font-mono">{miningFeedback}</pre>
        ) : null}
        <div className="border-t border-border pt-3 space-y-2">
          <p className="text-xs text-muted-foreground">
            <strong className="font-medium text-foreground">Vitrine vazia?</strong> Grava na tua conta (sem Celery)
            produtos com <code className="text-xs bg-muted px-1 rounded">source</code> para aparecerem em{" "}
            <strong className="font-medium text-foreground">Produtos</strong> (<code className="text-xs bg-muted px-1 rounded">/produtos</code>
            ).
          </p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={seedDemoBusy || miningBusy || syncBusy || saving}
            onClick={() => void seedDemoProducts()}
          >
            Inserir 3 produtos demo nesta conta
          </Button>
          {seedDemoBusy ? <p className="text-xs text-muted-foreground">A gravar…</p> : null}
          {seedDemoFeedback ? (
            <pre className="text-xs whitespace-pre-wrap rounded-md bg-muted p-3 font-mono">{seedDemoFeedback}</pre>
          ) : null}
        </div>
      </div>

      {byCategory.map(([cat, list]) => (
        <div key={cat} className="space-y-4 rounded-lg border border-border p-4">
          <h2 className="text-sm font-semibold">{cat}</h2>
          <div className="space-y-6">
            {list.map((r) => (
              <div key={r.key} className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Label htmlFor={r.key} className="text-sm font-medium">
                    {r.label}
                  </Label>
                  <span className="text-xs text-muted-foreground flex items-center gap-2">
                    origem: {r.source}
                    {r.source === "database" ? (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="h-7 px-2"
                        onClick={() => void resetKey(r.key)}
                        disabled={saving}
                      >
                        Repor defeito
                      </Button>
                    ) : null}
                  </span>
                </div>
                <p className="text-xs text-muted-foreground">{r.description}</p>
                <p className="text-xs text-muted-foreground font-mono">{r.key}</p>
                {r.kind === "bool" ? (
                  <Switch
                    id={r.key}
                    checked={draft[r.key] === "1" || draft[r.key] === "true"}
                    onCheckedChange={(c) =>
                      setDraft((prev) => ({ ...prev, [r.key]: c ? "1" : "0" }))
                    }
                  />
                ) : (
                  <Input
                    id={r.key}
                    value={draft[r.key] ?? ""}
                    onChange={(e) => setDraft((prev) => ({ ...prev, [r.key]: e.target.value }))}
                    type={r.kind === "int" || r.kind === "float" ? "number" : "text"}
                    step={r.kind === "float" ? "0.01" : undefined}
                    className="max-w-md"
                  />
                )}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function formatDraftValue(kind: string, effective: unknown): string {
  if (kind === "bool") {
    return effective === true || effective === "true" || effective === 1 || effective === "1" ? "1" : "0";
  }
  if (effective === null || effective === undefined) return "";
  return String(effective);
}
