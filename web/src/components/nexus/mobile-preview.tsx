"use client";

import { ScrollArea } from "@/components/ui/scroll-area";
import { Badge } from "@/components/ui/badge";
import type { NexusSin } from "@/components/nexus/sins";

type Props = {
  title: string;
  body: string;
  cta?: string;
  sin: NexusSin | null;
  conversionHint?: string;
};

export function MobilePreview({
  title,
  body,
  cta,
  sin,
  conversionHint = "—",
}: Props) {
  return (
    <div className="mx-auto w-[min(100%,280px)]">
      <div className="rounded-[2.25rem] border-4 border-muted bg-zinc-950 p-2 shadow-2xl">
        <div className="rounded-[1.75rem] bg-zinc-900 overflow-hidden">
          <div className="h-6 flex items-center justify-center gap-1 pt-1">
            <span className="h-1 w-10 rounded-full bg-zinc-700" />
          </div>
          <div className="px-3 pb-4 pt-1">
            <div className="mb-2 flex items-center justify-between gap-2">
              <span className="text-[10px] text-zinc-500 uppercase tracking-wider">
                Preview
              </span>
              {sin ? (
                <Badge variant="secondary" className="text-[10px] px-1.5 py-0">
                  {sin}
                </Badge>
              ) : null}
            </div>
            <ScrollArea className="h-[320px] rounded-lg border border-zinc-800 bg-zinc-950/80">
              <div className="p-3 space-y-2 text-left">
                <p className="text-sm font-semibold text-zinc-100 leading-snug">
                  {title || "Título do anúncio"}
                </p>
                <p className="text-xs text-zinc-400 whitespace-pre-wrap leading-relaxed">
                  {body || "A copy gerada pela IA aparece aqui (Mercado Livre / Shopee)."}
                </p>
                {cta ? (
                  <p className="text-[11px] font-semibold text-sky-400/90 leading-snug pt-1">
                    {cta}
                  </p>
                ) : null}
              </div>
            </ScrollArea>
            <div className="mt-2 flex items-center justify-between text-[10px] text-zinc-500">
              <span>Conversão (IA)</span>
              <span className="text-zinc-300">{conversionHint}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
