"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
import {
  IntegrationChannelPanel,
  type IntegrationRow,
  type TenantIntegrationsPayload,
} from "@/components/nexus/integration-channel-panel";
import { cn } from "@/lib/utils";

type Props = {
  userId: string;
};

export function IntegrationsOnboardingDialog({ userId }: Props) {
  const [open, setOpen] = useState(false);
  const [remoteAvailable, setRemoteAvailable] = useState(true);
  const [integrations, setIntegrations] = useState<IntegrationRow[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const loadIntegrations = useCallback(async () => {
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
    if (!open) return;
    void loadIntegrations();
  }, [open, loadIntegrations]);

  function rowFor(platform: string): IntegrationRow | null {
    return integrations?.find((r) => r.platform === platform) ?? null;
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger render={<Button variant="outline" size="sm" />}>Ligar lojas</DialogTrigger>
      <DialogContent className="max-h-[min(90vh,720px)] overflow-y-auto sm:max-w-lg" showCloseButton>
        <DialogHeader>
          <DialogTitle>Integrações</DialogTitle>
          <DialogDescription>
            Credenciais Mercado Livre, Amazon e Shopee ficam na tabela Supabase{" "}
            <code className="text-xs bg-muted px-1 rounded">integrations</code> (API com service role). A publicação
            Meli usa primeiro estas chaves por utilizador, depois variáveis de ambiente.
          </DialogDescription>
        </DialogHeader>

        {!remoteAvailable ? (
          <p className="text-xs text-amber-800 dark:text-amber-200">
            Service role em falta na API — só consegues ver o estado; a gravação falha.
          </p>
        ) : null}
        {loadError ? <p className="text-xs text-destructive whitespace-pre-wrap">{loadError}</p> : null}

        {open && integrations === null ? (
          <div className="space-y-2 py-2">
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-32 w-full" />
          </div>
        ) : null}

        {integrations ? (
          <Tabs defaultValue="meli" className="w-full">
            <TabsList className="w-full flex-wrap h-auto gap-1">
              <TabsTrigger value="meli">Meli</TabsTrigger>
              <TabsTrigger value="amazon">Amazon</TabsTrigger>
              <TabsTrigger value="shopee">Shopee</TabsTrigger>
            </TabsList>
            <TabsContent value="meli" className="mt-3 space-y-3">
              <IntegrationChannelPanel
                name="Mercado Livre"
                description="vazio = manter segredo já guardado."
                platform="meli"
                remoteAvailable={remoteAvailable}
                row={rowFor("meli")}
                userId={userId}
                onAfterSave={loadIntegrations}
              />
            </TabsContent>
            <TabsContent value="amazon" className="mt-3">
              <IntegrationChannelPanel
                name="Amazon SP-API"
                description="Campos genéricos (client_id / secret / token)."
                platform="amazon"
                remoteAvailable={remoteAvailable}
                row={rowFor("amazon")}
                userId={userId}
                onAfterSave={loadIntegrations}
              />
            </TabsContent>
            <TabsContent value="shopee" className="mt-3">
              <IntegrationChannelPanel
                name="Shopee"
                description="Idem — mapeamento em settings JSON."
                platform="shopee"
                remoteAvailable={remoteAvailable}
                row={rowFor("shopee")}
                userId={userId}
                onAfterSave={loadIntegrations}
              />
            </TabsContent>
          </Tabs>
        ) : null}

        <div className="flex flex-wrap gap-2 pt-1">
          <Link href="/settings" className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "text-xs")}>
            Abrir página Integrações
          </Link>
        </div>
      </DialogContent>
    </Dialog>
  );
}
