"use client";

/* eslint-disable react-hooks/set-state-in-effect -- sessão Supabase e pedidos derivados no cliente */
import { useCallback, useEffect, useState } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { getSupabaseBrowser } from "@/lib/supabase/client";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
import {
  IntegrationChannelPanel,
  type IntegrationRow,
  type TenantIntegrationsPayload,
} from "@/components/nexus/integration-channel-panel";
import { MiningAdminPanel } from "@/components/nexus/mining-admin-panel";
import {
  RuntimeAdminPanel,
  type RuntimeSettingRow,
} from "@/components/nexus/runtime-admin-panel";

type TenantAdminSession = {
  is_platform_admin: boolean;
  settings?: RuntimeSettingRow[];
};

export default function SettingsPage() {
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [remoteAvailable, setRemoteAvailable] = useState(true);
  const [integrations, setIntegrations] = useState<IntegrationRow[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [adminSession, setAdminSession] = useState<TenantAdminSession | null>(null);
  /** Integrações + /tenant/admin/session em paralelo concluídos */
  const [settingsDataReady, setSettingsDataReady] = useState(false);

  const loadIntegrationsOnly = useCallback(async () => {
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
      setIntegrations(null);
      setAdminSession(null);
      setSettingsDataReady(true);
      return;
    }
    let cancelled = false;
    setSettingsDataReady(false);
    setIntegrations(null);
    setAdminSession(null);
    void (async () => {
      const auth = await getNexusAuthHeaders();
      const q = `user_id=${encodeURIComponent(userId)}`;
      const integrationsUrl = `/api/nexus/tenant/integrations?${q}`;
      const sessionUrl = `/api/nexus/tenant/admin/session`;
      const [igRes, sessRes] = await Promise.all([
        fetch(integrationsUrl, { headers: { ...auth } }),
        fetch(sessionUrl, { headers: { ...auth } }),
      ]);
      if (cancelled) return;

      if (igRes.ok) {
        const data = (await igRes.json()) as TenantIntegrationsPayload;
        setRemoteAvailable(data.remote_available);
        setIntegrations(data.integrations ?? []);
        setLoadError(null);
      } else {
        setLoadError(await igRes.text());
        setIntegrations([]);
      }

      if (sessRes.ok) {
        const s = (await sessRes.json()) as TenantAdminSession;
        setAdminSession(s);
      } else {
        setAdminSession({ is_platform_admin: false });
      }
      setSettingsDataReady(true);
    })();
    return () => {
      cancelled = true;
    };
  }, [userId]);

  function rowFor(platform: string): IntegrationRow | null {
    return integrations?.find((r) => r.platform === platform) ?? null;
  }

  const showTabsSkeleton = Boolean(userId) && !settingsDataReady;
  const isPlatformAdmin = Boolean(adminSession?.is_platform_admin);
  const adminSettings = adminSession?.settings;

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Definições</h1>
        <p className="text-sm text-muted-foreground">
          Integrações por canal; para administradores, <strong className="font-medium text-foreground">Mineração</strong>{" "}
          (radar e execução manual) à parte de <strong className="font-medium text-foreground">Configuração</strong>{" "}
          (resto das chaves operacionais, sem substituir segredos no{" "}
          <code className="text-xs bg-muted px-1 rounded">.env</code>).
        </p>
      </div>

      {userId === null ? (
        <p className="text-sm text-muted-foreground">Inicie sessão para gerir credenciais.</p>
      ) : null}

      {!remoteAvailable ? (
        <p className="text-sm text-amber-800 dark:text-amber-200">
          SUPABASE_SERVICE_ROLE_KEY ou SUPABASE_URL em falta na API: só pode ver o estado local; gravação falha.
        </p>
      ) : null}

      {loadError ? <p className="text-sm text-destructive">{loadError}</p> : null}

      {showTabsSkeleton ? (
        <div className="space-y-2">
          <Skeleton className="h-10 w-full max-w-md" />
          <Skeleton className="h-40 w-full" />
        </div>
      ) : null}

      {userId && settingsDataReady ? (
        <Tabs defaultValue="integrations">
          <TabsList className="flex flex-wrap h-auto gap-1">
            <TabsTrigger value="integrations">Integrações</TabsTrigger>
            {isPlatformAdmin ? <TabsTrigger value="mining">Mineração</TabsTrigger> : null}
            {isPlatformAdmin ? <TabsTrigger value="admin">Configuração</TabsTrigger> : null}
          </TabsList>
          <TabsContent value="integrations" className="mt-4 space-y-4">
            <p className="text-sm text-muted-foreground">
              Mercado Livre, Amazon e Shopee — tabela Supabase{" "}
              <code className="text-xs bg-muted px-1 rounded">integrations</code>.
            </p>
            <Tabs defaultValue="meli">
              <TabsList>
                <TabsTrigger value="meli">Mercado Livre</TabsTrigger>
                <TabsTrigger value="amazon">Amazon</TabsTrigger>
                <TabsTrigger value="shopee">Shopee</TabsTrigger>
              </TabsList>
              <TabsContent value="meli" className="mt-4">
                <IntegrationChannelPanel
                  name="Mercado Livre"
                  description="Credenciais por utilizador; valores vazios mantêm o que já está guardado."
                  platform="meli"
                  remoteAvailable={remoteAvailable}
                  row={rowFor("meli")}
                  userId={userId}
                  onAfterSave={loadIntegrationsOnly}
                />
              </TabsContent>
              <TabsContent value="amazon" className="mt-4">
                <IntegrationChannelPanel
                  name="Amazon SP-API"
                  description="Mapeamento genérico (client_id / secret / token). O worker pode continuar a usar env até ligação total."
                  platform="amazon"
                  remoteAvailable={remoteAvailable}
                  row={rowFor("amazon")}
                  userId={userId}
                  onAfterSave={loadIntegrationsOnly}
                />
              </TabsContent>
              <TabsContent value="shopee" className="mt-4">
                <IntegrationChannelPanel
                  name="Shopee"
                  description="Idem Amazon — campos genéricos para JSON em integrations.settings."
                  platform="shopee"
                  remoteAvailable={remoteAvailable}
                  row={rowFor("shopee")}
                  userId={userId}
                  onAfterSave={loadIntegrationsOnly}
                />
              </TabsContent>
            </Tabs>
          </TabsContent>
          {isPlatformAdmin && adminSettings ? (
            <TabsContent value="mining" className="mt-4 space-y-8">
              <MiningAdminPanel userId={userId} />
              <div className="space-y-2">
                <h2 className="text-base font-semibold">Parâmetros de mineração</h2>
                <RuntimeAdminPanel
                  userId={userId}
                  prefetchedSettings={adminSettings}
                  settingsScope="mining_only"
                />
              </div>
            </TabsContent>
          ) : null}
          {isPlatformAdmin && adminSettings ? (
            <TabsContent value="admin" className="mt-4">
              <RuntimeAdminPanel
                userId={userId}
                prefetchedSettings={adminSettings}
                settingsScope="no_mining"
              />
            </TabsContent>
          ) : null}
        </Tabs>
      ) : null}
    </div>
  );
}
