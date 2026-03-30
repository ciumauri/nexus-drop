"use client";

import { useQuery } from "@tanstack/react-query";
import type { CampaignGenerateResponse } from "@/lib/campaign-generate-types";

/** Sem campanha ou indisponível → null (formulário novo, sem mensagem de erro). */
async function fetchLatestCampaign(): Promise<CampaignGenerateResponse | null> {
  try {
    const res = await fetch("/api/nexus/campaign/latest");
    if (res.status === 404) return null;
    if (!res.ok) return null;
    return (await res.json()) as CampaignGenerateResponse;
  } catch {
    return null;
  }
}

/** Última campanha persistida no PostgreSQL (via FastAPI). */
export function useLatestCampaign() {
  return useQuery({
    queryKey: ["campaign", "latest"],
    queryFn: fetchLatestCampaign,
    staleTime: 60_000,
  });
}
