"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/ui/password-input";
import { Button } from "@/components/ui/button";
import { AuthSupabaseNote } from "@/components/shared/auth-supabase-note";
import {
  getSupabaseBrowser,
  isSupabaseConfigured,
} from "@/lib/supabase/client";

export function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const justRegistered = searchParams.get("registered") === "1";
  const needsEmailConfirm = searchParams.get("confirm") === "1";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const supabase = getSupabaseBrowser();
    if (!supabase) {
      setError("Supabase não configurado neste ambiente.");
      return;
    }
    setPending(true);
    try {
      const { error: signErr } = await supabase.auth.signInWithPassword({
        email: email.trim(),
        password,
      });
      if (signErr) {
        setError(signErr.message);
        return;
      }
      router.replace("/dashboard");
    } finally {
      setPending(false);
    }
  }

  const ready = isSupabaseConfigured();

  return (
    <Card className="border-border/80 shadow-lg">
      <CardHeader className="space-y-1">
        <CardTitle className="text-xl">Entrar</CardTitle>
        <CardDescription>Acesso com email e palavra-passe.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <AuthSupabaseNote />
          {justRegistered ? (
            <p className="rounded-md border border-primary/30 bg-primary/5 px-3 py-2 text-xs text-muted-foreground">
              {needsEmailConfirm
                ? "Conta criada. Confirme o link enviado por email e depois entre aqui."
                : "Conta criada. Entre com o email e a palavra-passe que definiu."}
            </p>
          ) : null}
          <div className="space-y-2">
            <label className="text-xs font-medium text-muted-foreground">
              Email
            </label>
            <Input
              type="email"
              autoComplete="email"
              placeholder="voce@loja.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div className="space-y-2">
            <label className="text-xs font-medium text-muted-foreground">
              Palavra-passe
            </label>
            <PasswordInput
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          {error ? (
            <p className="text-sm text-destructive">{error}</p>
          ) : null}
          <Button className="w-full" type="submit" disabled={!ready || pending}>
            {pending ? "A entrar…" : "Entrar"}
          </Button>
        </form>
        <p className="mt-4 text-center text-xs text-muted-foreground">
          <Link href="/forgot" className="underline underline-offset-4">
            Recuperar palavra-passe
          </Link>
          {" · "}
          <Link href="/register" className="underline underline-offset-4">
            Criar conta
          </Link>
        </p>
        <p className="mt-2 text-center text-xs">
          <Link
            href="/dashboard"
            className="text-primary underline-offset-4 hover:underline"
          >
            Ir ao dashboard (dev)
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
