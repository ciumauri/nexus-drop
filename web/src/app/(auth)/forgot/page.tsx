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

export default function ForgotPage() {
  return (
    <Card className="border-border/80 shadow-lg">
      <CardHeader className="space-y-1">
        <CardTitle className="text-xl">Recuperar acesso</CardTitle>
        <CardDescription>Link por email (Supabase).</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <AuthSupabaseNote />
        <div className="space-y-2">
          <label className="text-xs font-medium text-muted-foreground">
            Email
          </label>
          <Input type="email" autoComplete="email" />
        </div>
        <Button className="w-full" disabled>
          Enviar link
        </Button>
        <p className="text-center text-xs text-muted-foreground">
          <Link href="/login" className="underline underline-offset-4">
            Voltar ao login
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
