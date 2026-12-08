import { useMemo, useState } from "react"
import { useTable } from "@tanstack/react-table"
import type { RowData } from "@tanstack/react-table"
import {
  ArrowDown,
  ArrowUp,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  ChevronsUpDown,
  Columns3,
  Search,
  X,
} from "lucide-react"
import type { ReactNode } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Checkbox } from "@/components/ui/checkbox"
import { EmptyState } from "@/components/common/empty-state"
import { TableSkeleton } from "@/components/common/loading"
import { dtFeatures, type DtColumn } from "@/lib/table"
import { cn } from "@/lib/utils"
import { n } from "@/lib/format"

interface Props<TData extends RowData> {
  data: TData[]
  columns: DtColumn<TData>[]
  loading?: boolean
  /** Placeholder cho o tim kiem. Bo trong = an o tim. */
  searchPlaceholder?: string
  /** Node chen vao hang cong cu — filter rieng cua tung man. */
  toolbar?: ReactNode
  /** Hanh dong ben phai hang cong cu. */
  actions?: ReactNode
  pageSize?: number
  onRowClick?: (row: TData) => void
  emptyTitle?: string
  emptyDescription?: string
  /** Chieu cao toi da vung cuon; header dinh o tren. */
  maxHeight?: string
  /**
   * Hang TONG o cuoi bang, dinh duoi khi cuon. Nhan danh sach dong DANG HIEN
   * sau khi loc — tong cua ca bang trong khi bang dang loc la mot con so khong
   * tra loi cau hoi nao nguoi dung dang hoi.
   */
  footer?: (rows: TData[]) => ReactNode
  /**
   * Khoa on dinh cua mot dong. BAT BUOC khi dung `selection`: khong co no thi
   * khoa chon la CHI SO dong, nen loc hay sap xep lai la danh dau nhay sang
   * dong khac — nguoi dung chon 5 page, go mot chu vao o tim, va bam hanh dong
   * len 5 page hoan toan khac.
   */
  rowId?: (row: TData) => string
  /**
   * Bat chon nhieu dong. Nhan cac dong DANG CHON va ham bo chon, tra ve thanh
   * cong cu hang loat hien phia tren bang.
   */
  selection?: (rows: TData[], clear: () => void) => ReactNode
}

const ALIGN = {
  left: "text-left",
  center: "text-center",
  right: "text-right tabular-nums",
} as const

/** Cot ghim: dung position:sticky trong vung overflow-auto, nen can nen mo de khong lo chu ben duoi. */
const PIN = {
  left: "sticky left-0 bg-card border-r",
  right: "sticky right-0 bg-card border-l",
} as const

export function DataTable<TData extends RowData>({
  data,
  columns,
  loading,
  searchPlaceholder,
  toolbar,
  actions,
  pageSize = 25,
  onRowClick,
  emptyTitle = "Chưa có dữ liệu",
  emptyDescription,
  maxHeight = "calc(100dvh - 12rem)",
  footer,
  rowId,
  selection,
}: Props<TData>) {
  const [search, setSearch] = useState("")
  // v9: RowSelectionState chi nhan `true` — bo chon la XOA khoa, khong phai dat false.
  const [selected, setSelected] = useState<Record<string, true>>({})

  /* Cot checkbox chen o dau, chi khi man co dung `selection`. Ghim trai cung
     cot dinh danh de keo ngang van thay minh dang chon dong nao. */
  const allColumns = useMemo(() => {
    if (!selection) return columns
    const picker: DtColumn<TData> = {
      id: "__select",
      header: ({ table: t }) => (
        <Checkbox
          checked={
            t.getIsAllRowsSelected() ? true : t.getIsSomeRowsSelected() ? "indeterminate" : false
          }
          onCheckedChange={(v) => t.toggleAllRowsSelected(Boolean(v))}
          aria-label="Chọn tất cả dòng"
        />
      ),
      cell: ({ row }) => (
        <Checkbox
          checked={row.getIsSelected()}
          onCheckedChange={(v) => row.toggleSelected(Boolean(v))}
          onClick={(e) => e.stopPropagation()}
          aria-label="Chọn dòng này"
        />
      ),
      enableSorting: false,
      enableHiding: false,
      meta: { label: "Chọn", width: "2.75rem", pin: "left" },
    }
    return [picker, ...columns]
  }, [columns, selection])

  const table = useTable({
    features: dtFeatures,
    data,
    columns: allColumns,
    globalFilterFn: "includesString",
    getRowId: rowId ? (row: TData) => rowId(row) : undefined,
    state: { globalFilter: search, rowSelection: selected },
    onGlobalFilterChange: setSearch as (v: unknown) => void,
    onRowSelectionChange: setSelected as (v: unknown) => void,
    initialState: { pagination: { pageIndex: 0, pageSize } },
  })

  const rows = table.getRowModel().rows
  const totalRows = table.getFilteredRowModel().rows.length
  const { pageIndex, pageSize: size } = table.state.pagination ?? { pageIndex: 0, pageSize }
  const pageCount = table.getPageCount()

  /* Luon chen size dang dung vao danh sach: thieu no thi Select khong khop
     item nao va o chon hien RONG — nguoi dung tuong bang hong. */
  const pageSizeOptions = useMemo(
    () => [...new Set([10, 25, 50, 100, size])].sort((a, b) => a - b),
    [size],
  )

  const hideableColumns = useMemo(
    () => table.getAllLeafColumns().filter((c) => c.getCanHide()),
    [table],
  )

  /*
   * Mot cot phai nuot cho thua, neu khong trinh duyet chia deu phan du cho MOI
   * cot: bang 5 cot tren man rong thanh ra thua thot, doc mot dong phai luot mat
   * qua ca gang tay khoang trang. Cho cot dinh danh gian ra, cot so co lai bang
   * noi dung va dung thanh cum sat phai.
   */
  const growId = useMemo(() => {
    const visible = table.getAllLeafColumns().filter((c) => c.getIsVisible())
    const declared = visible.find((c) => c.columnDef.meta?.grow)
    if (declared) return declared.id
    const fallback = visible.find((c) => {
      const meta = c.columnDef.meta
      return meta?.align !== "right" && meta?.pin !== "right" && !meta?.width
    })
    return fallback?.id
  }, [table])

  const picked = useMemo(
    () => table.getFilteredRowModel().rows.filter((r) => r.getIsSelected()).map((r) => r.original),
    [table, selected],
  )
  const clearSelection = () => setSelected({})

  return (
    <div className="space-y-3">
      {/* Hang cong cu: tim + filter + an/hien cot — mot hang, khong rai rac */}
      <div className="flex flex-wrap items-center gap-2">
        {searchPlaceholder ? (
          <div className="relative w-full sm:w-72">
            <Search className="text-muted-foreground pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={searchPlaceholder}
              className="pl-8"
              aria-label={searchPlaceholder}
            />
            {search ? (
              <Button
                variant="ghost"
                size="icon"
                onClick={() => setSearch("")}
                className="absolute top-1/2 right-0.5 size-7 -translate-y-1/2"
                aria-label="Xoá từ khoá"
              >
                <X className="size-3.5" />
              </Button>
            ) : null}
          </div>
        ) : null}

        {toolbar}

        <div className="ml-auto flex items-center gap-2">
          {actions}
          {hideableColumns.length > 0 ? (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline">
                  <Columns3 className="size-4" />
                  <span className="hidden sm:inline">Cột</span>
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-52">
                <DropdownMenuLabel>Hiện cột</DropdownMenuLabel>
                <DropdownMenuSeparator />
                {hideableColumns.map((col) => (
                  <DropdownMenuCheckboxItem
                    key={col.id}
                    checked={col.getIsVisible()}
                    onCheckedChange={(v) => col.toggleVisibility(!!v)}
                    onSelect={(e) => e.preventDefault()}
                  >
                    {col.columnDef.meta?.label ?? col.id}
                  </DropdownMenuCheckboxItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
          ) : null}
        </div>
      </div>

      {/* Thanh hang loat: chi hien khi co dong duoc chon. Luon co nut Bo chon —
          khong co no thi nguoi dung phai di tim lai tung o tick da danh dau. */}
      {selection && picked.length > 0 ? (
        <div className="bg-muted/60 flex flex-wrap items-center gap-2 rounded-md border px-3 py-2">
          <span className="text-sm font-medium">
            Đã chọn <span className="num">{picked.length}</span> dòng
          </span>
          <Button variant="ghost" size="sm" onClick={clearSelection}>
            Bỏ chọn
          </Button>
          <div className="ml-auto flex flex-wrap items-center gap-2">
            {selection(picked, clearSelection)}
          </div>
        </div>
      ) : null}

      <div className="bg-card overflow-hidden rounded-lg border">
        {loading ? (
          <TableSkeleton />
        ) : rows.length === 0 ? (
          <EmptyState
            title={emptyTitle}
            description={
              emptyDescription ??
              (search ? `Không có dòng nào khớp “${search}”.` : undefined)
            }
          />
        ) : (
          <Table
              containerClassName="scroll-thin overflow-auto"
              containerStyle={{ maxHeight }}
            >
              <TableHeader className="bg-card sticky top-0 z-10">
                {table.getHeaderGroups().map((hg) => (
                  <TableRow key={hg.id} className="hover:bg-transparent">
                    {hg.headers.map((header) => {
                      const meta = header.column.columnDef.meta
                      const sorted = header.column.getIsSorted?.()
                      const canSort = header.column.getCanSort?.()
                      return (
                        <TableHead
                          key={header.id}
                          style={{
                            width: header.column.id === growId ? "100%" : meta?.width,
                          }}
                          className={cn(
                            "h-9 whitespace-nowrap",
                            ALIGN[meta?.align ?? "left"],
                            meta?.pin && `${PIN[meta.pin]} z-20`,
                            meta?.className,
                          )}
                          aria-sort={
                            sorted === "asc"
                              ? "ascending"
                              : sorted === "desc"
                                ? "descending"
                                : undefined
                          }
                        >
                          {canSort ? (
                            <button
                              type="button"
                              onClick={header.column.getToggleSortingHandler()}
                              className="hover:text-foreground inline-flex items-center gap-1 select-none"
                            >
                              <table.FlexRender header={header} />
                              {sorted === "asc" ? (
                                <ArrowUp className="size-3.5" />
                              ) : sorted === "desc" ? (
                                <ArrowDown className="size-3.5" />
                              ) : (
                                <ChevronsUpDown className="size-3.5 opacity-40" />
                              )}
                            </button>
                          ) : (
                            <table.FlexRender header={header} />
                          )}
                        </TableHead>
                      )
                    })}
                  </TableRow>
                ))}
              </TableHeader>
              <TableBody>
                {rows.map((row) => (
                  <TableRow
                    key={row.id}
                    onClick={onRowClick ? () => onRowClick(row.original) : undefined}
                    className={cn("group/row", onRowClick && "cursor-pointer")}
                  >
                    {row.getVisibleCells().map((cell) => {
                      const meta = cell.column.columnDef.meta
                      return (
                        <TableCell
                          key={cell.id}
                          className={cn(
                            "py-2",
                            ALIGN[meta?.align ?? "left"],
                            meta?.pin && `${PIN[meta.pin]} z-10`,
                            meta?.className,
                          )}
                        >
                          <table.FlexRender cell={cell} />
                        </TableCell>
                      )
                    })}
                  </TableRow>
                ))}
              </TableBody>
              {footer ? (
                <TableFooter className="bg-background sticky bottom-0 z-10">
                  {footer(table.getFilteredRowModel().rows.map((r) => r.original))}
                </TableFooter>
              ) : null}
            </Table>
        )}
      </div>

      {/* Phan trang — luon hien tong so dong that, khong chi so trang */}
      <div className="text-muted-foreground flex flex-wrap items-center justify-between gap-3 text-sm">
        <span className="num">
          {n(totalRows)} dòng
          {totalRows !== data.length ? ` (lọc từ ${n(data.length)})` : ""}
        </span>

        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <span className="hidden sm:inline">Mỗi trang</span>
            <Select
              value={String(size)}
              onValueChange={(v) => table.setPageSize(Number(v))}
            >
              <SelectTrigger className="w-[4.5rem]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {pageSizeOptions.map((s) => (
                  <SelectItem key={s} value={String(s)}>
                    {s}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <span className="num whitespace-nowrap">
            Trang {pageCount === 0 ? 0 : pageIndex + 1} / {pageCount}
          </span>

          <div className="flex items-center gap-1">
            <Button
              variant="outline"
              size="icon"
              className="size-8"
              onClick={() => table.setPageIndex(0)}
              disabled={!table.getCanPreviousPage()}
              aria-label="Trang đầu"
            >
              <ChevronsLeft className="size-4" />
            </Button>
            <Button
              variant="outline"
              size="icon"
              className="size-8"
              onClick={() => table.previousPage()}
              disabled={!table.getCanPreviousPage()}
              aria-label="Trang trước"
            >
              <ChevronLeft className="size-4" />
            </Button>
            <Button
              variant="outline"
              size="icon"
              className="size-8"
              onClick={() => table.nextPage()}
              disabled={!table.getCanNextPage()}
              aria-label="Trang sau"
            >
              <ChevronRight className="size-4" />
            </Button>
            <Button
              variant="outline"
              size="icon"
              className="size-8"
              onClick={() => table.setPageIndex(pageCount - 1)}
              disabled={!table.getCanNextPage()}
              aria-label="Trang cuối"
            >
              <ChevronsRight className="size-4" />
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}
