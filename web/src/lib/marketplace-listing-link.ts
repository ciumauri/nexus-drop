/** URLs internas de demo — não mostrar como link de marketplace real. */
const STUB_INVALID_HOST = "stub.nexus-drop.invalid";

export type ListingLink = { href: string; label: string };

function isStubOrInvalidHttp(url: string): boolean {
  const t = url.trim().toLowerCase();
  if (!t.startsWith("http")) return true;
  try {
    return new URL(t).hostname.includes(STUB_INVALID_HOST);
  } catch {
    return true;
  }
}

function labelForHostname(host: string): string {
  const h = host.replace(/^www\./, "").toLowerCase();
  if (h.includes("amazon")) return "Amazon";
  if (h.includes("mercadolivre") || h.includes("mercadolibre")) return "Mercado Livre";
  if (h.includes("shopee")) return "Shopee";
  if (h.includes("magazineluiza") || h.includes("magalu")) return "Magalu";
  if (h.includes("aliexpress")) return "AliExpress";
  return "Anúncio";
}

/**
 * Link clicável para o anúncio real: prioriza `aliexpress_url` válido, senão `external_url` (Amazon, etc.).
 */
export function resolveListingLink(row: {
  aliexpress_url?: string | null;
  external_url?: string | null;
}): ListingLink | null {
  const ae = row.aliexpress_url?.trim();
  if (ae && !isStubOrInvalidHttp(ae)) {
    try {
      return { href: ae, label: labelForHostname(new URL(ae).hostname) };
    } catch {
      /* fall through */
    }
  }
  const ext = row.external_url?.trim();
  if (!ext || isStubOrInvalidHttp(ext)) return null;
  try {
    const { hostname } = new URL(ext);
    return { href: ext, label: labelForHostname(hostname) };
  } catch {
    return null;
  }
}
