"use client";

import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { getSupabaseBrowser, isSupabaseConfigured } from "@/lib/supabase/client";
import { useNexusRealtime } from "@/hooks/use-nexus-realtime";
import { ActivityFeed } from "@/components/nexus/activity-feed";

const chartData = [
  { m: "Jan", v: 1200 },
  { m: "Fev", v: 1800 },
  { m: "Mar", v: 2400 },
  { m: "Abr", v: 2100 },
  { m: "Mai", v: 3200 },
  { m: "Jun", v: 3800 },
];

const recent = [
  { name: "Smartwatch X", sin: "AVAREZA", status: "Rascunho" },
  { name: "Fone ANC", sin: "IRA", status: "Processando" },
  { name: "Luz LED", sin: "GULA", status: "Publicado" },
];

export function DashboardOverview() {
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const { logs, error } = useNexusRealtime(userId);

  useEffect(() => {
    const sb = getSupabaseBrowser();
    if (!isSupabaseConfigured() || !sb) {
      queueMicrotask(() => setUserId(null));
      return;
    }
    void sb.auth.getSession().then(({ data }) => {
      queueMicrotask(() => setUserId(data.session?.user.id ?? null));
    });
    const { data: sub } = sb.auth.onAuthStateChange((_e, session) => {
      queueMicrotask(() => setUserId(session?.user.id ?? null));
    });
    return () => sub.subscription.unsubscribe();
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Dashboard</h1>
        <p className="text-sm text-muted-foreground">
          Visão geral (dados mock até Supabase + API por tenant).
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Lucro total (est.)</CardDescription>
            <CardTitle className="text-2xl tabular-nums">R$ 48.920</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Vendas hoje</CardDescription>
            <CardTitle className="text-2xl tabular-nums">127</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>ROI medio</CardDescription>
            <CardTitle className="text-2xl tabular-nums">34%</CardTitle>
          </CardHeader>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Volume de arbitragem</CardTitle>
          <CardDescription>
            AreaChart (Recharts) — substituir por dados reais
          </CardDescription>
        </CardHeader>
        <CardContent className="h-[240px] pl-0">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData} margin={{ left: 0, right: 8 }}>
              <defs>
                <linearGradient id="fillV" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="oklch(0.7 0.15 250)" stopOpacity={0.4} />
                  <stop offset="100%" stopColor="oklch(0.7 0.15 250)" stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis dataKey="m" tickLine={false} axisLine={false} fontSize={12} />
              <YAxis hide />
              <Tooltip
                contentStyle={{
                  borderRadius: 8,
                  border: "1px solid oklch(0.3 0 0)",
                  background: "oklch(0.2 0 0)",
                }}
              />
              <Area
                type="monotone"
                dataKey="v"
                stroke="oklch(0.65 0.18 260)"
                fill="url(#fillV)"
                strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Atividade recente</CardTitle>
          <CardDescription>
            Geração e publicação (Supabase). Realtime opcional na tabela activity_logs.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {userId === undefined ? (
            <p className="text-sm text-muted-foreground">A carregar…</p>
          ) : !userId ? (
            <p className="text-sm text-muted-foreground">Inicie sessão para ver o feed.</p>
          ) : (
            <ActivityFeed logs={logs} error={error} />
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Campanhas recentes</CardTitle>
          <CardDescription>Últimos anúncios (mock)</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {recent.map((row) => (
            <div
              key={row.name}
              className="flex items-center justify-between rounded-lg border border-border/60 px-3 py-2"
            >
              <div>
                <p className="text-sm font-medium">{row.name}</p>
                <p className="text-xs text-muted-foreground">{row.sin}</p>
              </div>
              <Badge variant="secondary">{row.status}</Badge>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
