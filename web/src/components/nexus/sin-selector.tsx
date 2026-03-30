"use client";

import { cn } from "@/lib/utils";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  NEXUS_SINS,
  SIN_ACCENT,
  SIN_DESCRIPTIONS,
  type NexusSin,
} from "@/components/nexus/sins";

type SinSelectorProps = {
  value: NexusSin | null;
  onChange: (sin: NexusSin) => void;
  disabled?: boolean;
};

export function SinSelector({ value, onChange, disabled }: SinSelectorProps) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {NEXUS_SINS.map((sin) => {
        const selected = value === sin;
        return (
          <button
            key={sin}
            type="button"
            disabled={disabled}
            onClick={() => onChange(sin)}
            className={cn(
              "text-left transition-all rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              disabled && "opacity-50 pointer-events-none"
            )}
          >
            <Card
              className={cn(
                "h-full border-2 bg-card/40 backdrop-blur-sm transition-all hover:bg-card/60",
                selected ? SIN_ACCENT[sin] : "border-border/60"
              )}
            >
              <CardHeader className="p-4">
                <CardTitle className="text-sm font-semibold tracking-wide">
                  {sin}
                </CardTitle>
                <CardDescription className="text-xs leading-relaxed">
                  {SIN_DESCRIPTIONS[sin]}
                </CardDescription>
              </CardHeader>
            </Card>
          </button>
        );
      })}
    </div>
  );
}
