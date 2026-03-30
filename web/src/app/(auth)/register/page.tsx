import Link from "next/link";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { AuthSupabaseNote } from "@/components/shared/auth-supabase-note";

export default function RegisterPage() {
  return (
    <Card className="border-border/80 shadow-lg">
      <CardHeader className="space-y-1">
        <CardTitle className="text-xl">Criar conta</CardTitle>
        <CardDescription>Novo vendedor na plataforma.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <AuthSupabaseNote />
        <div className="space-y-2">
          <label className="text-xs font-medium text-muted-foreground">
            Nome da loja
          </label>
          <Input placeholder="Minha loja" />
        </div>
        <div className="space-y-2">
          <label className="text-xs font-medium text-muted-foreground">
            Email
          </label>
          <Input type="email" autoComplete="email" />
        </div>
        <div className="space-y-2">
          <label className="text-xs font-medium text-muted-foreground">
            Palavra-passe
          </label>
          <Input type="password" autoComplete="new-password" />
        </div>
        <Button className="w-full" disabled>
          Registar (pendente Supabase)
        </Button>
        <p className="text-center text-xs text-muted-foreground">
          <Link href="/login" className="underline underline-offset-4">
            Entrar
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
