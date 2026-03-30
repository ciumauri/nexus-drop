/** Alinhado a src/Domain/Marketing/frameworks.py EmotionalSins.GATILHOS */
export const NEXUS_SINS = [
  "LUXURIA",
  "INVEJA",
  "SOBERBA",
  "AVAREZA",
  "IRA",
  "GULA",
  "PREGUICA",
] as const;

export type NexusSin = (typeof NEXUS_SINS)[number];

export const SIN_DESCRIPTIONS: Record<NexusSin, string> = {
  LUXURIA:
    "Foco na estética, prazer visual, toque e desejo sensorial.",
  INVEJA:
    "Status social, exclusividade e o desejo de ter o que o outro cobiça.",
  SOBERBA:
    "Sentimento de superioridade, pertencer a uma elite e autoridade.",
  AVAREZA:
    "Sensação de levar vantagem, segredo de preço e ganho de elite.",
  IRA:
    "Revolta contra a ineficiência, proteção e solução de frustrações.",
  GULA:
    "Abundância, consumo sem culpa, combos irresistíveis e saciedade.",
  PREGUICA:
    "Esforço zero, automação, conforto extremo e ganho de tempo.",
};

export const SIN_ACCENT: Record<NexusSin, string> = {
  LUXURIA: "border-fuchsia-500/50 shadow-[0_0_0_1px_rgba(217,70,239,0.35)]",
  INVEJA: "border-emerald-500/50 shadow-[0_0_0_1px_rgba(16,185,129,0.35)]",
  SOBERBA: "border-violet-500/50 shadow-[0_0_0_1px_rgba(139,92,246,0.35)]",
  AVAREZA: "border-amber-400/60 shadow-[0_0_0_1px_rgba(251,191,36,0.45)]",
  IRA: "border-red-500/60 shadow-[0_0_0_1px_rgba(239,68,68,0.45)]",
  GULA: "border-orange-500/50 shadow-[0_0_0_1px_rgba(249,115,22,0.35)]",
  PREGUICA: "border-sky-500/50 shadow-[0_0_0_1px_rgba(14,165,233,0.35)]",
};
