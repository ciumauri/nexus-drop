import Link from "next/link";
import { RedirectIfAuthenticated } from "@/components/auth/redirect-if-authenticated";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export default function HomePage() {
  return (
    <RedirectIfAuthenticated>
    <div className="min-h-screen flex flex-col items-center justify-center p-8 bg-gradient-to-b from-background to-muted/30">
      <Card className="max-w-lg w-full border-border/60 shadow-xl">
        <CardHeader className="text-center space-y-2">
          <CardTitle className="text-3xl font-semibold tracking-tight">
            Nexus Drop
          </CardTitle>
          <CardDescription className="text-base">
            Plataforma SaaS para vendedores — metodologia dos 7 pecados,
            arbitragem e integrações de marketplace.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 sm:flex-row sm:justify-center">
          <Link href="/login">
            <Button className="w-full sm:w-auto">Entrar</Button>
          </Link>
          <Link href="/register">
            <Button variant="outline" className="w-full sm:w-auto">
              Criar conta
            </Button>
          </Link>
          <Link href="/dashboard">
            <Button variant="secondary" className="w-full sm:w-auto">
              Dashboard (dev)
            </Button>
          </Link>
        </CardContent>
      </Card>
    </div>
    </RedirectIfAuthenticated>
  );
}
