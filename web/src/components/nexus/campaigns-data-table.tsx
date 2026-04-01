"use client";

import * as React from "react";
import Link from "next/link";
import {
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type SortingState,
} from "@tanstack/react-table";
import { ArrowUpDown } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { cn } from "@/lib/utils";

export type CampaignRow = {
  campaign_id: number;
  persisted_at?: string | null;
  status?: string | null;
  product: {
    name?: string;
    cost_usd?: number;
    prices?: Record<string, number>;
    aliexpress_url?: string | null;
  };
  strategy?: {
    cognitive_arbitrage?: { pecado_primario?: string };
  };
};

type Props = {
  data: CampaignRow[];
  selected: Set<number>;
  onToggle: (id: number) => void;
};

function SortButton({
  label,
  onClick,
  active,
}: {
  label: string;
  onClick: () => void;
  active: boolean;
}) {
  return (
    <Button
      type="button"
      variant="ghost"
      size="xs"
      className={cn("-ml-2 h-7 gap-0.5 font-medium text-muted-foreground", active && "text-foreground")}
      onClick={onClick}
    >
      {label}
      <ArrowUpDown className="size-3 opacity-60" />
    </Button>
  );
}

export function CampaignsDataTable({ data, selected, onToggle }: Props) {
  const [sorting, setSorting] = React.useState<SortingState>([]);
  const [globalFilter, setGlobalFilter] = React.useState("");

  const columns = React.useMemo<ColumnDef<CampaignRow>[]>(
    () => [
      {
        id: "select",
        header: () => <span className="sr-only">Selecionar</span>,
        cell: ({ row }) => (
          <input
            type="checkbox"
            className="size-4 rounded border-input"
            checked={selected.has(row.original.campaign_id)}
            onChange={() => onToggle(row.original.campaign_id)}
            aria-label={`Selecionar campanha ${row.original.campaign_id}`}
          />
        ),
        enableSorting: false,
      },
      {
        accessorKey: "campaign_id",
        header: "ID",
        cell: ({ getValue }) => (
          <span className="font-mono text-xs text-muted-foreground">#{getValue() as number}</span>
        ),
      },
      {
        id: "title",
        accessorFn: (row) => row.product?.name ?? `Campanha #${row.campaign_id}`,
        header: "Campanha",
        cell: ({ row }) => {
          const primary = row.original.strategy?.cognitive_arbitrage?.pecado_primario;
          return (
            <div className="min-w-0 max-w-[200px] sm:max-w-lg">
              <Link
                href={`/campaigns/${row.original.campaign_id}`}
                className="font-medium text-foreground underline-offset-4 hover:underline"
              >
                <span className="line-clamp-2">
                  {row.original.product?.name ?? `Campanha #${row.original.campaign_id}`}
                </span>
              </Link>
              <div className="mt-1 flex flex-wrap gap-1">
                {primary ? (
                  <Badge variant="outline" className="text-xs font-normal">
                    {primary}
                  </Badge>
                ) : null}
                {row.original.status ? (
                  <Badge variant="secondary" className="text-xs font-normal">
                    {row.original.status}
                  </Badge>
                ) : null}
              </div>
            </div>
          );
        },
      },
      {
        accessorKey: "persisted_at",
        header: ({ column }) => (
          <SortButton
            label="Data"
            active={column.getIsSorted() !== false}
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          />
        ),
        sortingFn: (a, b, id) => {
          const ta = a.getValue(id) ? new Date(String(a.getValue(id))).getTime() : 0;
          const tb = b.getValue(id) ? new Date(String(b.getValue(id))).getTime() : 0;
          return ta - tb;
        },
        cell: ({ getValue }) => {
          const raw = getValue() as string | null | undefined;
          if (!raw) return "—";
          return new Date(raw).toLocaleString("pt-BR", {
            dateStyle: "short",
            timeStyle: "short",
          });
        },
      },
      {
        id: "open",
        header: () => <span className="sr-only">Abrir</span>,
        cell: ({ row }) => (
          <Link
            className="text-xs text-muted-foreground hover:text-foreground"
            href={`/campaigns/${row.original.campaign_id}`}
          >
            Abrir
          </Link>
        ),
        enableSorting: false,
      },
    ],
    [selected, onToggle],
  );

  const table = useReactTable({
    data,
    columns,
    state: { sorting, globalFilter },
    onSortingChange: setSorting,
    onGlobalFilterChange: setGlobalFilter,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    globalFilterFn: (row, _columnId, filterValue) => {
      const q = String(filterValue ?? "").toLowerCase().trim();
      if (!q) return true;
      const name = row.original.product?.name ?? "";
      const id = String(row.original.campaign_id);
      return name.toLowerCase().includes(q) || id.includes(q);
    },
  });

  return (
    <div className="space-y-3">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <Input
          placeholder="Filtrar por nome ou ID…"
          value={globalFilter}
          onChange={(e) => setGlobalFilter(e.target.value)}
          className="max-w-sm"
          aria-label="Filtrar campanhas"
        />
        <p className="text-xs text-muted-foreground">
          {table.getFilteredRowModel().rows.length} de {data.length} linhas
        </p>
      </div>
      <Table>
        <TableHeader>
          {table.getHeaderGroups().map((hg) => (
            <TableRow key={hg.id}>
              {hg.headers.map((h) => (
                <TableHead key={h.id} className={h.column.id === "select" ? "w-10" : undefined}>
                  {h.isPlaceholder ? null : flexRender(h.column.columnDef.header, h.getContext())}
                </TableHead>
              ))}
            </TableRow>
          ))}
        </TableHeader>
        <TableBody>
          {table.getRowModel().rows.length ? (
            table.getRowModel().rows.map((row) => (
              <TableRow key={row.id}>
                {row.getVisibleCells().map((cell) => (
                  <TableCell key={cell.id}>
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </TableCell>
                ))}
              </TableRow>
            ))
          ) : (
            <TableRow>
              <TableCell colSpan={columns.length} className="h-24 text-center text-muted-foreground">
                Nenhuma campanha com este filtro.
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </div>
  );
}
