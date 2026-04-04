"use client";

import { useMutation } from "@tanstack/react-query";
import { getNexusAuthHeaders } from "@/lib/nexus-auth-headers";
type GeneratePayload = {
  name?: string;
  cost_usd?: number;
  aliexpress_url?: string;
  aliexpress_description?: string;
  user_id?: string;
  /** Reutiliza linha em `products` (URL/nome/custo ignorados pelo backend). */
  existing_product_id?: number;
};

/**
 * Usa o proxy Next `/api/nexus/*` para evitar CORS (browser -> FastAPI).
 */
export function useCampaignGenerate() {
  return useMutation({
    mutationFn: async (body: GeneratePayload) => {
      const auth = await getNexusAuthHeaders();
      const res = await fetch("/api/nexus/campaign/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...auth },
        body: JSON.stringify({
          ...body,
          target_markets: ["MELI"],
          persist: true,
        }),
      });
      if (!res.ok) {
        const text = await res.text();
        throw new Error(text || res.statusText);
      }
      return res.json() as Promise<Record<string, unknown>>;
    },
  });
}
