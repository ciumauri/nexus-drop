"use client";

import { LogOut, User } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { useSidebar } from "@/components/ui/sidebar";
import {
  getSupabaseBrowser,
  isSupabaseConfigured,
} from "@/lib/supabase/client";
import type { User as SupabaseUser } from "@supabase/supabase-js";
import { cn } from "@/lib/utils";

export function UserButton() {
  const router = useRouter();
  const { state } = useSidebar();
  const isCollapsed = state === "collapsed";
  const configured = isSupabaseConfigured();
  const [user, setUser] = useState<SupabaseUser | null>(null);

  useEffect(() => {
    if (!configured) return;
    const supabase = getSupabaseBrowser();
    if (!supabase) return;

    supabase.auth.getSession().then(({ data: { session } }) => {
      setUser(session?.user ?? null);
    });

    const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
      setUser(session?.user ?? null);
    });
    return () => sub.subscription.unsubscribe();
  }, [configured]);

  async function handleSignOut() {
    const supabase = getSupabaseBrowser();
    if (supabase) await supabase.auth.signOut();
    router.replace("/login");
    router.refresh();
  }

  const label = user?.email ?? (configured ? "Conta" : "Convidado");
  const sub =
    configured && user
      ? "Sessão ativa"
      : configured
        ? "Não autenticado"
        : "Auth pendente";

  return (
    <div className="flex flex-col gap-2">
      <div className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm">
        <Avatar className="h-8 w-8 shrink-0 rounded-lg">
          <AvatarFallback className="rounded-lg bg-sidebar-primary text-sidebar-primary-foreground">
            <User className="h-4 w-4" />
          </AvatarFallback>
        </Avatar>
        <div
          className={cn(
            "grid min-w-0 flex-1 text-left text-sm leading-tight",
            isCollapsed && "hidden",
          )}
        >
          <span className="truncate font-medium">{label}</span>
          <span className="truncate text-xs text-muted-foreground">{sub}</span>
        </div>
      </div>

      {configured && user ? (
        <Button
          type="button"
          variant="outline"
          size={isCollapsed ? "icon" : "sm"}
          className={cn(
            "w-full border-sidebar-border bg-sidebar hover:bg-sidebar-accent",
            isCollapsed && "shrink-0",
          )}
          onClick={handleSignOut}
          title="Sair da conta"
        >
          <LogOut className="size-4" />
          {!isCollapsed ? <span className="ml-2">Sair</span> : null}
        </Button>
      ) : null}

      {configured && !user ? (
        <Button
          type="button"
          variant="secondary"
          size="sm"
          className="w-full"
          onClick={() => router.push("/login")}
        >
          Entrar / registo
        </Button>
      ) : null}
    </div>
  );
}
