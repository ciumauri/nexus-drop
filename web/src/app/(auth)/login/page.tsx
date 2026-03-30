import Link from "next/link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { AuthSupabaseNote } from "@/components/shared/auth-supabase-note";

export default function LoginPage() {
  return (
    <Card className="border-border/80 shadow-lg">
      <CardHeader className="space-y-1">
        <CardTitle className="text-xl">Entrar</CardTitle>
        <CardDescription>
          Acesso multi-vendedor via Supabase Auth (ligar env e fluxo).
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <AuthSupabaseNote />
        <div className="space-y-2">
          <label className="text-xs font-medium text-muted-foreground">
            Email
          </label>
          <Input type="email" autoComplete="email" placeholder="voce@loja.com" />
        </div>
        <div className="space-y-2">
          <label className="text-xs font-medium text-muted-foreground">
            Palavra-passe
          </label>
          <Input type="password" autoComplete="current-password" />
        </div>
        <Button className="w-full" disabled>
          Entrar (pendente Supabase)
        </Button>
        <p className="text-center text-xs text-muted-foreground">
          <Link href="/forgot" className="underline underline-offset-4">
            Recuperar palavra-passe
          </Link>
          {" · "}
          <Link href="/register" className="underline underline-offset-4">
            Criar conta
          </Link>
        </p>
        <p className="text-center text-xs">
          <Link href="/dashboard" className="text-primary underline-offset-4 hover:underline">
            Ir ao dashboard (dev)
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
