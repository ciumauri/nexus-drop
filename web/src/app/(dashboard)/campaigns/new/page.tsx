import { Suspense } from "react";
import { CampaignNewPage } from "@/components/nexus/campaign-new-page";

export default function Page() {
  return (
    <Suspense fallback={<p className="p-4 text-sm text-muted-foreground">A carregar…</p>}>
      <CampaignNewPage />
    </Suspense>
  );
}
