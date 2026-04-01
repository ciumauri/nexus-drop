"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";

export type IntegrationConfigured = {
  has_client_id?: boolean;
  has_client_secret?: boolean;
  has_access_token?: boolean;
};

export type IntegrationRow = {
  platform: string;
  is_active: boolean;
  updated_at?: string | null;
  configured: IntegrationConfigured;
};

export type TenantIntegrationsPayload = {
  remote_available: boolean;
  integrations: IntegrationRow[];
};

export function IntegrationChannelPanel({
  name,
  description,
  platform,
  remoteAvailable,
  row,
  userId,
  onAfterSave,
}: {
  name: string;
  description: string;
  platform: string;
  remoteAvailable: boolean;
  row: IntegrationRow | null;
  userId: string | null;
  onAfterSave: () => Promise<void>;
}) {
  const [active, setActive] = useState(true);
  const [clientId, setClientId] = useState("");
  const [secret, setSecret] = useState("");
  const [token, setToken] = useState("");
  const [saving, setSaving] = useState(false);
  const [localMsg, setLocalMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!row) return;
    setActive(row.is_active);
  }, [row]);

  const cfg = row?.configured;

  async function handleSave() {
    setLocalMsg(null);
    if (!remoteAvailable) {
      setLocalMsg("A API não tem Supabase service role configurado; não é possível gravar.");
      return;
    }
    setSaving(true);
    try {
      const auth = await getNexusAuthHeaders();
      const body: Record<string, unknown> = { is_active: active };
      if (clientId.trim()) body.client_id = clientId.trim();
      if (secret.trim()) body.client_secret = secret.trim();
      if (token.trim()) body.access_token = token.trim();
      const q = userId ? `?user_id=${encodeURIComponent(userId)}` : "";
      const res = await fetch(`/api/nexus/tenant/integrations/${platform}${q}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...auth },
        body: JSON.stringify(body),
      });
      if (!res.ok) {
        const t = await res.text();
        setLocalMsg(t || `Erro ${res.status}`);
        return;
      }
      setClientId("");
      setSecret("");
      setToken("");
      setLocalMsg("Guardado.");
      await onAfterSave();
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <div>
          <CardTitle className="text-base">{name}</CardTitle>
          <CardDescription>{description}</CardDescription>
        </div>
        <Switch checked={active} onCheckedChange={setActive} aria-label={`Ativar ${name}`} />
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="space-y-2">
          <label className="text-xs text-muted-foreground">Client ID / partner</label>
          <Input
            value={clientId}
            onChange={(e) => setClientId(e.target.value)}
            placeholder={cfg?.has_client_id ? "vazio = manter o atual" : "…"}
            autoComplete="off"
          />
        </div>
        <div className="space-y-2">
          <label className="text-xs text-muted-foreground">Secret</label>
          <Input
            type="password"
            value={secret}
            onChange={(e) => setSecret(e.target.value)}
            placeholder={cfg?.has_client_secret ? "vazio = manter o atual" : "••••••••"}
            autoComplete="off"
          />
        </div>
        <div className="space-y-2">
          <label className="text-xs text-muted-foreground">Access / refresh token</label>
          <Input
            type="password"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder={cfg?.has_access_token ? "vazio = manter o atual" : "••••••••"}
            autoComplete="off"
          />
        </div>
        {localMsg ? <p className="text-xs text-muted-foreground">{localMsg}</p> : null}
        <Button variant="secondary" size="sm" onClick={() => void handleSave()} disabled={saving}>
          {saving ? "A guardar…" : "Guardar"}
        </Button>
      </CardContent>
    </Card>
  );
}
