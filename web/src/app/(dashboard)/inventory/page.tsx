import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function Page() {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Meus produtos
        </h1>
        <p className="text-sm text-muted-foreground">
          Lista de URLs AliExpress (integrar Supabase).
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Inventario</CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          Placeholder: tabela de produtos.
        </CardContent>
      </Card>
    </div>
  );
}
