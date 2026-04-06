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

export type RuntimeSettingsScope = "all" | "no_mining" | "mining_only";

const MINING_CATEGORY = "Mineração";

function filterRowsByScope(rows: RuntimeSettingRow[], scope: RuntimeSettingsScope): RuntimeSettingRow[] {
  if (scope === "all") return rows;
  if (scope === "no_mining") return rows.filter((r) => (r.category || "") !== MINING_CATEGORY);
  return rows.filter((r) => (r.category || "") === MINING_CATEGORY);
}

type Props = {
  userId: string | null;
  /** Dados de `GET /tenant/admin/session`: evita um segundo round-trip ao abrir Definições. */
  prefetchedSettings?: RuntimeSettingRow[];
  /** Parte as chaves operacionais: mineração fica noutro separador da página Definições. */
  settingsScope?: RuntimeSettingsScope;
};

function buildDraftFromRows(settings: RuntimeSettingRow[]): Record<string, string> {
  const d: Record<string, string> = {};
  for (const r of settings) {
    d[r.key] = formatDraftValue(r.kind, r.effective_value);
  }
  return d;
}

export function RuntimeAdminPanel({
  userId,
  prefetchedSettings,
  settingsScope = "all",
}: Props) {
  const scope = settingsScope;
  const [rows, setRows] = useState<RuntimeSettingRow[] | null>(() =>
    prefetchedSettings !== undefined ? filterRowsByScope(prefetchedSettings, scope) : null
  );
  const [draft, setDraft] = useState<Record<string, string>>(() =>
    prefetchedSettings !== undefined
      ? buildDraftFromRows(filterRowsByScope(prefetchedSettings, scope))
      : {}
  );
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [loaded, setLoaded] = useState(() => prefetchedSettings !== undefined);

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
    const filtered = filterRowsByScope(list, scope);
    setRows(filtered);
    setDraft(buildDraftFromRows(filtered));
    setLoaded(true);
  }, [userId, scope]);

  useEffect(() => {
    if (!userId) return;
    if (prefetchedSettings !== undefined) {
      const filtered = filterRowsByScope(prefetchedSettings, scope);
      setRows(filtered);
      setDraft(buildDraftFromRows(filtered));
      setLoaded(true);
      setError(null);
      return;
    }
    void load();
  }, [userId, prefetchedSettings, scope, load]);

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

  const intro =
    scope === "mining_only" ? (
      <p className="text-sm text-muted-foreground">
        Parâmetros da mineração reversa (radar, persistência, queries HTTP). O resto da plataforma está no separador{" "}
        <strong className="font-medium text-foreground">Configuração</strong>.
      </p>
    ) : (
      <p className="text-sm text-muted-foreground">
        Valores gravados na base de dados substituem o <code className="text-xs bg-muted px-1 rounded">.env</code> para
        estas chaves (exceto mineração — ver separador <strong className="font-medium text-foreground">Mineração</strong>
        ). Segredos (API keys, URLs de infra) continuam só no ambiente.
      </p>
    );

  return (
    <div className="space-y-6">
      {intro}
      {error ? <p className="text-sm text-destructive">{error}</p> : null}

      {rows?.length === 0 ? (
        <p className="text-sm text-muted-foreground">Nenhuma chave neste âmbito.</p>
      ) : (
        <>
          <div className="flex gap-2">
            <Button type="button" onClick={() => void saveAll()} disabled={saving || !rows?.length}>
              Guardar tudo
            </Button>
            <Button type="button" variant="outline" onClick={() => void load()} disabled={saving}>
              Recarregar
            </Button>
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
        </>
      )}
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
