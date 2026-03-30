import type { ReactNode } from "react";
import { RedirectIfAuthenticated } from "@/components/auth/redirect-if-authenticated";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-background p-6">
      <div className="w-full max-w-md">
        <RedirectIfAuthenticated>{children}</RedirectIfAuthenticated>
      </div>
    </div>
  );
}
