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
import { resolveListingLink } from "@/lib/marketplace-listing-link";
import {
  marketplaceBadgeLabelFromSource,
  stripMiningChannelPrefix,
} from "@/lib/mining-product-display";

export type ProductRow = {
  product_id: number;
  created_at?: string | null;
  name: string;
  /** Custo fornecedor (USD), ex. AliExpress — opcional na vitrine só com listagem BR. */
  cost_usd?: number | null;
  /** Preço observado na listagem (marketplace BR). */
  listing_price_brl?: number | null;
  prices?: Record<string, number>;
  aliexpress_url?: string | null;
  /** URL do anúncio na origem (spy / mineração); usada quando não há AliExpress. */
  external_url?: string | null;
  status?: string | null;
  /** AM-1 / AM-5: proveniência auto-mining */
  source?: string | null;
  mined_at?: string | null;
  cognitive_selection?: { pecado_primario?: string } | null;
  /** ISO; se definido, o produto está em “Meus produtos”. */
  seller_shortlist_at?: string | null;
  /** Radar / listas tendência (vitrine). */
  is_trending?: boolean | null;
};

type Props = {
  data: ProductRow[];
  selected: Set<number>;
  onToggle: (id: number) => void;
  /** Por defeito mostra checkboxes para lote em “Meus produtos”. */
  selectionMode?: "multi" | "none";
  /** Adicionar / remover dos favoritos (exploração Produtos). */
  onToggleShortlist?: (productId: number, inShortlist: boolean) => void;
  shortlistBusyId?: number | null;
  /** Rótulos do botão: defeito Adicionar / Nos meus; em “Meus produtos” usa-se Retirar. */
  shortlistLabels?: { add: string; remove: string };
  /** Coluna com link para o laboratório de campanha (`/meus-produtos`). */
  showLaboratoryLink?: boolean;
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

export function InventoryDataTable({
  data,
  selected,
  onToggle,
  selectionMode = "multi",
  onToggleShortlist,
  shortlistBusyId = null,
  shortlistLabels = { add: "Adicionar", remove: "Nos meus" },
  showLaboratoryLink = false,
}: Props) {
  const [sorting, setSorting] = React.useState<SortingState>([]);
  const [globalFilter, setGlobalFilter] = React.useState("");
  const showSelect = selectionMode !== "none";

  const columns = React.useMemo<ColumnDef<ProductRow>[]>(
    () => [
      ...(showSelect
        ? [
            {
              id: "select",
              header: () => <span className="sr-only">Selecionar</span>,
              cell: ({ row }: { row: { original: ProductRow } }) => (
                <input
                  type="checkbox"
                  className="size-4 rounded border-input"
                  checked={selected.has(row.original.product_id)}
                  onChange={() => onToggle(row.original.product_id)}
                  aria-label={`Selecionar ${stripMiningChannelPrefix(row.original.name)}`}
                />
              ),
              enableSorting: false,
              size: 40,
            } satisfies ColumnDef<ProductRow>,
          ]
        : []),
      {
        accessorKey: "product_id",
        header: "ID",
        cell: ({ getValue }) => (
          <span className="font-mono text-xs text-muted-foreground">#{getValue() as number}</span>
        ),
      },
      {
        accessorKey: "name",
        header: "Produto",
        cell: ({ row }) => {
          const displayName = stripMiningChannelPrefix(row.original.name);
          const originBadge = marketplaceBadgeLabelFromSource(row.original.source);
          return (
          <div className="min-w-0 max-w-[220px] sm:max-w-md">
            <div className="flex flex-wrap items-center gap-2">
              <span className="truncate font-medium" title={row.original.name}>
                {displayName}
              </span>
              {row.original.status ? (
                <Badge variant="secondary" className="shrink-0 font-normal text-xs">
                  {row.original.status}
                </Badge>
              ) : null}
              {row.original.is_trending === true ? (
                <Badge className="shrink-0 border-amber-500/60 bg-amber-500/15 font-normal text-[0.65rem] text-amber-950 dark:text-amber-100">
                  Em alta
                </Badge>
              ) : null}
              {originBadge ? (
                <Badge
                  variant="outline"
                  className="shrink-0 font-normal text-[0.65rem]"
                  title={row.original.source ?? undefined}
                >
                  {originBadge}
                </Badge>
              ) : null}
              {row.original.cognitive_selection?.pecado_primario ? (
                <Badge variant="secondary" className="shrink-0 font-normal text-[0.65rem]">
                  {row.original.cognitive_selection.pecado_primario}
                </Badge>
              ) : null}
            </div>
            {row.original.prices && Object.keys(row.original.prices).length > 0 ? (
              <div className="mt-1 flex flex-wrap gap-1">
                {Object.entries(row.original.prices).slice(0, 4).map(([cur, val]) => (
                  <Badge key={cur} variant="outline" className="text-[0.65rem] font-normal">
                    {cur}{" "}
                    {typeof val === "number" ? val.toFixed(2) : String(val)}
                  </Badge>
                ))}
              </div>
            ) : null}
          </div>
          );
        },
      },
      {
        accessorKey: "listing_price_brl",
        id: "listing_price_brl",
        header: ({ column }) => (
          <SortButton
            label="Lista (R$)"
            active={column.getIsSorted() !== false}
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          />
        ),
        sortingFn: (a, b, id) => {
          const va = Number(a.getValue(id)) || 0;
          const vb = Number(b.getValue(id)) || 0;
          return va - vb;
        },
        cell: ({ row }) => {
          const v = row.original.listing_price_brl;
          return typeof v === "number" ? v.toFixed(2) : "—";
        },
      },
      {
        accessorKey: "cost_usd",
        header: ({ column }) => (
          <SortButton
            label="Custo (US$)"
            active={column.getIsSorted() !== false}
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          />
        ),
        sortingFn: (a, b, id) => {
          const va = Number(a.getValue(id)) || 0;
          const vb = Number(b.getValue(id)) || 0;
          return va - vb;
        },
        cell: ({ getValue }) => {
          const v = getValue() as number | null | undefined;
          return typeof v === "number" ? v.toFixed(2) : "—";
        },
      },
      {
        accessorKey: "created_at",
        header: ({ column }) => (
          <SortButton
            label="Criado"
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
      ...(onToggleShortlist
        ? [
            {
              id: "shortlist",
              header: "Favorito",
              cell: ({ row }: { row: { original: ProductRow } }) => {
                const pinned = Boolean(row.original.seller_shortlist_at);
                const busy = shortlistBusyId === row.original.product_id;
                return (
                  <Button
                    type="button"
                    variant={pinned ? "secondary" : "outline"}
                    size="xs"
                    disabled={busy}
                    className="h-7 text-xs"
                    onClick={() =>
                      onToggleShortlist(row.original.product_id, !pinned)
                    }
                  >
                    {busy ? "…" : pinned ? shortlistLabels.remove : shortlistLabels.add}
                  </Button>
                );
              },
              enableSorting: false,
            } satisfies ColumnDef<ProductRow>,
          ]
        : []),
      ...(showLaboratoryLink
        ? [
            {
              id: "lab",
              header: "Campanha",
              cell: ({ row }: { row: { original: ProductRow } }) => (
                <Link
                  href={`/campaigns/new?existing_product_id=${row.original.product_id}`}
                  className="whitespace-nowrap text-xs text-primary underline underline-offset-4"
                >
                  Laboratório
                </Link>
              ),
              enableSorting: false,
            } satisfies ColumnDef<ProductRow>,
          ]
        : []),
      {
        id: "link",
        header: () => <span className="sr-only">Link</span>,
        cell: ({ row }) => {
          const link = resolveListingLink(row.original);
          return link ? (
            <Link
              className="whitespace-nowrap text-xs text-primary underline underline-offset-4"
              href={link.href}
              target="_blank"
              rel="noopener noreferrer"
            >
              {link.label}
            </Link>
          ) : (
            "—"
          );
        },
        enableSorting: false,
      },
    ],
    [selected, onToggle, showSelect, onToggleShortlist, shortlistBusyId, shortlistLabels, showLaboratoryLink],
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
      const name = stripMiningChannelPrefix(String(row.original.name)).toLowerCase();
      const src = String(row.original.source ?? "").toLowerCase();
      const sin = String(row.original.cognitive_selection?.pecado_primario ?? "").toLowerCase();
      return name.includes(q) || src.includes(q) || sin.includes(q);
    },
  });

  return (
    <div className="space-y-3">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <Input
          placeholder="Filtrar por nome…"
          value={globalFilter}
          onChange={(e) => setGlobalFilter(e.target.value)}
          className="max-w-sm"
          aria-label="Filtrar produtos por nome"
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
                Nenhum produto com este filtro.
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </div>
  );
}
