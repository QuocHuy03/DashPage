import {
  columnFacetingFeature,
  columnFilteringFeature,
  columnVisibilityFeature,
  createFacetedRowModel,
  createFacetedUniqueValues,
  createFilteredRowModel,
  createPaginatedRowModel,
  createSortedRowModel,
  filterFn_arrIncludesSome,
  filterFn_includesString,
  globalFilteringFeature,
  rowPaginationFeature,
  rowSelectionFeature,
  rowSortingFeature,
  sortFn_alphanumeric,
  sortFn_basic,
  sortFn_datetime,
  sortFn_text,
  tableFeatures,
} from "@tanstack/react-table"
import type { ColumnDef, RowData } from "@tanstack/react-table"

/**
 * TanStack Table v9: feature nao can thi khai bao, khong keo ca thu vien.
 * Khai bao MOT lan o day — moi bang dung chung nen bundle khong nhan ban.
 */
export const dtFeatures = tableFeatures({
  columnFacetingFeature,
  columnFilteringFeature,
  columnVisibilityFeature,
  globalFilteringFeature,
  rowPaginationFeature,
  rowSelectionFeature,
  rowSortingFeature,

  facetedRowModel: createFacetedRowModel(),
  facetedUniqueValues: createFacetedUniqueValues(),
  filteredRowModel: createFilteredRowModel(),
  paginatedRowModel: createPaginatedRowModel(),
  sortedRowModel: createSortedRowModel(),

  filterFns: {
    includesString: filterFn_includesString,
    arrIncludesSome: filterFn_arrIncludesSome,
  },
  sortFns: {
    alphanumeric: sortFn_alphanumeric,
    basic: sortFn_basic,
    datetime: sortFn_datetime,
    text: sortFn_text,
  },

  columnMeta: {} as {
    /** Cot so can can phai — doc theo cot thi mat mat lam. */
    align?: "left" | "center" | "right"
    /** Ten ngan hien trong menu an/hien cot. */
    label?: string
    /** Ghim cot khi bang phai cuon ngang: cot dinh danh ghim trai, cot thao tac ghim phai. */
    pin?: "left" | "right"
    /**
     * Cot nuot toan bo cho thua cua bang. Khong khai bao thi DataTable tu chon
     * cot dinh danh dau tien — nho vay cot so co lai bang be rong noi dung va
     * dung sat nhau ben phai, thay vi bi keo dan ra khap bang.
     */
    grow?: boolean
    /** Be rong co dinh (vd "9rem") cho cot can giu nguyen kich thuoc. */
    width?: string
    className?: string
  },
})

export type DtFeatures = typeof dtFeatures

/** Kieu cot dung chung — khoi phai viet lai 3 generic moi file. */
export type DtColumn<TData extends RowData> = ColumnDef<DtFeatures, TData, any>
