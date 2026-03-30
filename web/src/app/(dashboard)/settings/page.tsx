import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";

function ChannelForm({ name }: { name: string }) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <div>
          <CardTitle className="text-base">{name}</CardTitle>
          <CardDescription>Credenciais por tenant (nao persistir em texto plano).</CardDescription>
        </div>
        <Switch defaultChecked aria-label={`Ativar ${name}`} />
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="space-y-2">
          <label className="text-xs text-muted-foreground">Client ID / Partner</label>
          <Input placeholder="***" />
        </div>
        <div className="space-y-2">
          <label className="text-xs text-muted-foreground">Secret</label>
          <Input type="password" placeholder="••••••••" />
        </div>
        <Button variant="secondary" size="sm" disabled>
          Testar conexão
        </Button>
      </CardContent>
    </Card>
  );
}

export default function SettingsPage() {
  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Integracoes</h1>
        <p className="text-sm text-muted-foreground">
          Mercado Livre, Amazon e Shopee — alinhar com tabela Supabase{" "}
          <code className="text-xs bg-muted px-1 rounded">integrations</code>.
        </p>
      </div>

      <Tabs defaultValue="meli">
        <TabsList>
          <TabsTrigger value="meli">Mercado Livre</TabsTrigger>
          <TabsTrigger value="amazon">Amazon</TabsTrigger>
          <TabsTrigger value="shopee">Shopee</TabsTrigger>
        </TabsList>
        <TabsContent value="meli" className="mt-4">
          <ChannelForm name="Mercado Livre" />
        </TabsContent>
        <TabsContent value="amazon" className="mt-4">
          <ChannelForm name="Amazon SP-API" />
        </TabsContent>
        <TabsContent value="shopee" className="mt-4">
          <ChannelForm name="Shopee" />
        </TabsContent>
      </Tabs>
    </div>
  );
}
