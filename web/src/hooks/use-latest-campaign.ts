"use client";

import { useQuery } from "@tanstack/react-query";
import type { CampaignGenerateResponse } from "@/lib/campaign-generate-types";

async function fetchLatestCampaign(): Promise<CampaignGenerateResponse | null> {
  const res = await fetch("/api/nexus/campaign/latest");
  if (res.status === 404) return null;
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  return res.json() as Promise<CampaignGenerateResponse>;
}

/** Última campanha persistida no PostgreSQL (via FastAPI). */
export function useLatestCampaign() {
  return useQuery({
    queryKey: ["campaign", "latest"],
    queryFn: fetchLatestCampaign,
    staleTime: 60_000,
  });
}
