import type { NexusSin } from "@/components/nexus/sins";

export type CampaignCopyBlock = {
  headline_mobile: string;
  body_text: string;
  cta_text: string;
};

export type CampaignGenerateResponse = {
  /** Presente quando a API persiste (PostgreSQL). */
  campaign_id?: number;
  persisted_at?: string;
  product?: {
    name?: string;
    cost_usd?: number;
    prices?: Record<string, number>;
    aliexpress_url?: string | null;
  };
  copies?: Record<string, CampaignCopyBlock>;
  image_prompts?: Record<string, string>;
  /** IMG-1 — URLs DALL·E e metadados por gatilho. */
  generated_images?: Record<
    string,
    {
      url?: string;
      dalle_temporary_url?: string;
      storage_bucket?: string;
      storage_path?: string;
      stored_at?: string;
      storage_error?: string;
      revised_prompt?: string;
      model?: string;
      size?: string;
      quality?: string;
      generated_at?: string;
    }
  >;
  strategy?: {
    cognitive_arbitrage?: {
      pecado_primario?: string;
      justificativa?: string;
    };
    /** IMG-3 — capa no publish (bulk/single a partir do ORM). */
    cover_image_sin?: string;
  };
};

export type CopyVariant = { key: string } & CampaignCopyBlock;

function variantSortKey(name: string, sin: NexusSin): number {
  const suffix = name.replace(`${sin}_`, "");
  const n = parseInt(suffix, 10);
  return Number.isFinite(n) ? n : 0;
}

export function getCopyVariantsForSin(
  copies: Record<string, CampaignCopyBlock> | undefined,
  sin: NexusSin
): CopyVariant[] {
  if (!copies) return [];
  return Object.entries(copies)
    .filter(([k]) => k.startsWith(`${sin}_`))
    .map(([key, block]) => ({ key, ...block }))
    .sort(
      (a, b) => variantSortKey(a.key, sin) - variantSortKey(b.key, sin)
    );
}

export function narrowCampaignResponse(
  data: unknown
): CampaignGenerateResponse | null {
  if (typeof data !== "object" || data === null) return null;
  return data as CampaignGenerateResponse;
}
