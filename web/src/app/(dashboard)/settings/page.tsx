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
import { RuntimeAdminPanel } from "@/components/nexus/runtime-admin-panel";

export default function SettingsPage() {
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [isPlatformAdmin, setIsPlatformAdmin] = useState(false);
  const [adminChecked, setAdminChecked] = useState(false);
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
    if (!userId) {
      setIsPlatformAdmin(false);
      setAdminChecked(true);
      return;
    }
    let cancelled = false;
    setAdminChecked(false);
    void (async () => {
      const auth = await getNexusAuthHeaders();
      const res = await fetch("/api/nexus/tenant/admin/status", { headers: { ...auth } });
      if (cancelled) return;
      if (res.ok) {
        const j = (await res.json()) as { is_platform_admin?: boolean };
        setIsPlatformAdmin(Boolean(j.is_platform_admin));
      } else {
        setIsPlatformAdmin(false);
      }
      setAdminChecked(true);
    })();
    return () => {
      cancelled = true;
    };
  }, [userId]);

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
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Definições</h1>
        <p className="text-sm text-muted-foreground">
          Integrações por canal e, para administradores, configuração operacional do sistema (sem substituir
          segredos no <code className="text-xs bg-muted px-1 rounded">.env</code>).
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

      {showSkeleton ? (
        <div className="space-y-2">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-40 w-full" />
        </div>
      ) : null}

      {userId && integrations !== null ? (
        <Tabs defaultValue="integrations">
          <TabsList className="flex flex-wrap h-auto gap-1">
            <TabsTrigger value="integrations">Integrações</TabsTrigger>
            {adminChecked && isPlatformAdmin ? (
              <TabsTrigger value="admin">Administração do sistema</TabsTrigger>
            ) : null}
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
              onAfterSave={loadIntegrations}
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
              onAfterSave={loadIntegrations}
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
              onAfterSave={loadIntegrations}
            />
          </TabsContent>
            </Tabs>
          </TabsContent>
          {adminChecked && isPlatformAdmin ? (
            <TabsContent value="admin" className="mt-4">
              <RuntimeAdminPanel userId={userId} />
            </TabsContent>
          ) : null}
        </Tabs>
      ) : null}
    </div>
  );
}
