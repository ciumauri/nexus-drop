/** Formatação de produtos vindos da mineração (AM-3): nome limpo + badge da loja. */

const MINING_NAME_PREFIX_RE = /^\[[\w.]+\]\s+/;

/** Remove prefixo legado `[amazon_com_br]` etc. de nomes já gravados na vitrine. */
export function stripMiningChannelPrefix(name: string): string {
  const t = (name || "").trim();
  const s = t.replace(MINING_NAME_PREFIX_RE, "").trim();
  return s || t;
}

const SPY_SOURCE_RE = /^spy_(amazon_com_br|meli_br|shopee_br|magalu_br)(?::|$)/i;

const SPY_LABELS: Record<string, string> = {
  amazon_com_br: "Amazon",
  meli_br: "Mercado Livre",
  shopee_br: "Shopee",
  magalu_br: "Magalu",
};

/** Texto curto para o badge da origem (ex.: `spy_amazon_com_br:B0…` → Amazon). */
export function marketplaceBadgeLabelFromSource(source: string | null | undefined): string | null {
  if (!source?.trim()) return null;
  const raw = source.trim();
  const m = raw.match(SPY_SOURCE_RE);
  if (!m) {
    if (raw.startsWith("spy_")) return "Mineração";
    return raw.length > 28 ? `${raw.slice(0, 26)}…` : raw;
  }
  const key = m[1].toLowerCase();
  return SPY_LABELS[key] ?? m[1].replace(/_/g, " ");
}
