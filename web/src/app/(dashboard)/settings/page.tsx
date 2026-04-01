"use client";

import { useCallback, useEffect, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { getSupabaseBrowser } from "@/lib/supabase/client";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";

type Configured = {
  has_client_id?: boolean;
  has_client_secret?: boolean;
  has_access_token?: boolean;
};

type IntegrationRow = {
  platform: string;
  is_active: boolean;
  updated_at?: string | null;
  configured: Configured;
};

type TenantIntegrationsPayload = {
  remote_available: boolean;
  integrations: IntegrationRow[];
};

function ChannelPanel({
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

export default function SettingsPage() {
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [remoteAvailable, setRemoteAvailable] = useState(true);
  const [integrations, setIntegrations] = useState<IntegrationRow[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const loadIntegrations = useCallback(async () => {
    if (userId === undefined || userId === null) return;
    setLoadError(null);
    const auth = await getNexusAuthHeaders();
    const q = `user_id=${encodeURIComponent(userId)}`;
    const res = await fetch(`/api/nexus/tenant/integrations?${q}`, { headers: { ...auth } });
    if (!res.ok) {
      setLoadError(await res.text());
      setIntegrations([]);
      return;
    }
    const data = (await res.json()) as TenantIntegrationsPayload;
    setRemoteAvailable(data.remote_available);
    setIntegrations(data.integrations ?? []);
  }, [userId]);

  useEffect(() => {
    const sb = getSupabaseBrowser();
    if (!sb) {
      setUserId(null);
      return;
    }
    void sb.auth.getSession().then(({ data }) => {
      setUserId(data.session?.user.id ?? null);
    });
  }, []);

  useEffect(() => {
    if (userId === undefined) return;
    if (userId === null) {
      setIntegrations([]);
      return;
    }
    void loadIntegrations();
  }, [userId, loadIntegrations]);

  function rowFor(platform: string): IntegrationRow | null {
    return integrations?.find((r) => r.platform === platform) ?? null;
  }

  const showSkeleton = userId && integrations === null && !loadError;

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Integrações</h1>
        <p className="text-sm text-muted-foreground">
          Mercado Livre, Amazon e Shopee — persistência na tabela Supabase{" "}
          <code className="text-xs bg-muted px-1 rounded">integrations</code> (service role só na API).
        </p>
      </div>

      {userId === null ? (
        <p className="text-sm text-muted-foreground">Inicie sessão para gerir credenciais.</p>
      ) : null}

      {!remoteAvailable ? (
        <p className="text-sm text-amber-800 dark:text-amber-200">
          SUPABASE_SERVICE_ROLE_KEY ou SUPABASE_URL em falta na API: só pode ver o estado local; gravação
          falha.
        </p>
      ) : null}

      {loadError ? <p className="text-sm text-destructive">{loadError}</p> : null}

      {showSkeleton ? (
        <div className="space-y-2">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-40 w-full" />
        </div>
      ) : null}

      {userId && integrations ? (
        <Tabs defaultValue="meli">
          <TabsList>
            <TabsTrigger value="meli">Mercado Livre</TabsTrigger>
            <TabsTrigger value="amazon">Amazon</TabsTrigger>
            <TabsTrigger value="shopee">Shopee</TabsTrigger>
          </TabsList>
          <TabsContent value="meli" className="mt-4">
            <ChannelPanel
              name="Mercado Livre"
              description="Credenciais por utilizador; valores vazios mantêm o que já está guardado."
              platform="meli"
              remoteAvailable={remoteAvailable}
              row={rowFor("meli")}
              userId={userId}
              onAfterSave={loadIntegrations}
            />
          </TabsContent>
          <TabsContent value="amazon" className="mt-4">
            <ChannelPanel
              name="Amazon SP-API"
              description="Mapeamento genérico (client_id / secret / token). O worker pode continuar a usar env até ligação total."
              platform="amazon"
              remoteAvailable={remoteAvailable}
              row={rowFor("amazon")}
              userId={userId}
              onAfterSave={loadIntegrations}
            />
          </TabsContent>
          <TabsContent value="shopee" className="mt-4">
            <ChannelPanel
              name="Shopee"
              description="Idem Amazon — campos genéricos para JSON em integrations.settings."
              platform="shopee"
              remoteAvailable={remoteAvailable}
              row={rowFor("shopee")}
              userId={userId}
              onAfterSave={loadIntegrations}
            />
          </TabsContent>
        </Tabs>
      ) : null}
    </div>
  );
}
