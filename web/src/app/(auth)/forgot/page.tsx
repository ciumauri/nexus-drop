"use client";

import Link from "next/link";
import { useState } from "react";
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
import {
  getSupabaseBrowser,
  isSupabaseConfigured,
} from "@/lib/supabase/client";

export default function ForgotPage() {
  const [email, setEmail] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setInfo(null);
    const supabase = getSupabaseBrowser();
    if (!supabase) {
      setError("Supabase não configurado neste ambiente.");
      return;
    }
    setPending(true);
    try {
      const redirect =
        typeof window !== "undefined"
          ? `${window.location.origin}/login`
          : undefined;
      const { error: resetErr } = await supabase.auth.resetPasswordForEmail(
        email.trim(),
        { redirectTo: redirect }
      );
      if (resetErr) {
        setError(resetErr.message);
        return;
      }
      setInfo(
        "Se existir conta com este email, receberá um link para redefinir a palavra-passe."
      );
    } finally {
      setPending(false);
    }
  }

  const ready = isSupabaseConfigured();

  return (
    <Card className="border-border/80 shadow-lg">
      <CardHeader className="space-y-1">
        <CardTitle className="text-xl">Recuperar acesso</CardTitle>
        <CardDescription>Link por email (Supabase).</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <AuthSupabaseNote />
          <div className="space-y-2">
            <label className="text-xs font-medium text-muted-foreground">
              Email
            </label>
            <Input
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          {error ? (
            <p className="text-sm text-destructive">{error}</p>
          ) : null}
          {info ? (
            <p className="text-sm text-muted-foreground">{info}</p>
          ) : null}
          <Button className="w-full" type="submit" disabled={!ready || pending}>
            {pending ? "A enviar…" : "Enviar link"}
          </Button>
        </form>
        <p className="mt-4 text-center text-xs text-muted-foreground">
          <Link href="/login" className="underline underline-offset-4">
            Voltar ao login
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
