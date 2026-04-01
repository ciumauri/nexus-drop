"use client";

import { cn } from "@/lib/utils";

type ProgressProps = {
  className?: string;
  /** 0–100; omitir com `indeterminate` */
  value?: number;
  /** Barra em movimento (pedido longo sem percentagem real da API) */
  indeterminate?: boolean;
  "aria-label"?: string;
};

function Progress({
  className,
  value,
  indeterminate = false,
  "aria-label": ariaLabel = "Progresso",
}: ProgressProps) {
  const v = value ?? 0;
  const clamped = Math.min(100, Math.max(0, v));

  return (
    <div
      role="progressbar"
      aria-label={ariaLabel}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={indeterminate ? undefined : clamped}
      data-slot="progress"
      className={cn("relative h-2 w-full overflow-hidden rounded-full bg-muted", className)}
    >
      <div
        className={cn(
          "rounded-full bg-primary",
          indeterminate
            ? "absolute top-0 h-full w-1/3 animate-nexus-indeterminate"
            : "h-full transition-[width] duration-300 ease-out",
        )}
        style={indeterminate ? undefined : { width: `${clamped}%` }}
      />
    </div>
  );
}

export { Progress };
