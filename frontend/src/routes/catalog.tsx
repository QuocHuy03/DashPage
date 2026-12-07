import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Plus, Trash2 } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PageHeader } from "@/components/common/page-header"
import { DataTable } from "@/components/common/data-table"
import { useAction } from "@/hooks/use-action"
import { ds, type CatalogItem } from "@/lib/data-source"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { n } from "@/lib/format"

/** Loai danh muc he thong dung. Them loai moi khong can migration. */
const KINDS: { kind: string; label: string; hint: string }[] = [
  { kind: "niche", label: "Chủ đề", hint: "Gắn cho fanpage và website để lọc theo ngách." },
  { kind: "category", label: "Chuyên mục bài", hint: "Phân loại bài viết trên website." },
  { kind: "country", label: "Quốc gia", hint: "Dùng cho fanpage, website và báo cáo theo geo." },
  { kind: "language", label: "Ngôn ngữ", hint: "Ngôn ngữ nội dung của page/site." },
  { kind: "reject_reason", label: "Lý do từ chối", hint: "Chọn nhanh khi từ chối bài." },
]

function AddDialog({ kind }: { kind: string }) {
  const [open, setOpen] = useState(false)
  const [name, setName] = useState("")
  const [slug, setSlug] = useState("")

  const create = useAction({
    run: () => ds.createCatalogItem({ kind, name, slug: slug || null }),
    success: "Đã thêm mục.",
    invalidate: [qk.catalog(), qk.catalogKinds],
    onDone: () => {
      setOpen(false)
      setName("")
      setSlug("")
    },
  })

  const label = KINDS.find((k) => k.kind === kind)?.label ?? kind

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button>
          <Plus className="size-4" /> Thêm {label.toLowerCase()}
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Thêm {label.toLowerCase()}</DialogTitle>
          <DialogDescription>
            Để trống slug thì hệ thống tự sinh từ tên (bỏ dấu, nối bằng gạch ngang).
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="cname">Tên</Label>
            <Input id="cname" value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="cslug">Slug (tùy chọn)</Label>
            <Input
              id="cslug"
              value={slug}
              onChange={(e) => setSlug(e.target.value)}
              placeholder="tu-sinh-neu-de-trong"
            />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            Hủy
          </Button>
          <Button onClick={() => create.mutate()} disabled={!name.trim() || create.isPending}>
            {create.isPending ? "Đang lưu…" : "Thêm"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function CatalogTable({ kind }: { kind: string }) {
  const items = useQuery({
    queryKey: qk.catalog({ kind, all: true }),
    queryFn: () => ds.catalog({ kind, include_inactive: true }),
  })

  const toggle = useAction({
    run: (row: CatalogItem) =>
      ds.updateCatalogItem(row.id, { kind: row.kind, name: row.name, is_active: !row.is_active }),
    success: "Đã đổi trạng thái mục.",
    invalidate: [qk.catalog()],
  })
  const remove = useAction({
    run: (id: number) => ds.deleteCatalogItem(id),
    success: "Đã xóa mục.",
    invalidate: [qk.catalog(), qk.catalogKinds],
  })

  const columns: DtColumn<CatalogItem>[] = [
    {
      accessorKey: "name",
      header: "Tên",
      meta: { label: "Tên" },
      enableHiding: false,
      cell: ({ row }) => <span className="font-medium">{row.original.name}</span>,
    },
    {
      accessorKey: "slug",
      header: "Slug",
      meta: { label: "Slug" },
      cell: ({ row }) => (
        <span className="text-muted-foreground font-mono text-xs">{row.original.slug}</span>
      ),
    },
    {
      accessorKey: "sort_order",
      header: "Thứ tự",
      meta: { label: "Thứ tự", align: "right" },
      cell: ({ row }) => n(row.original.sort_order),
    },
    {
      accessorKey: "is_active",
      header: "Đang dùng",
      meta: { label: "Đang dùng" },
      cell: ({ row }) => (
        <Switch
          checked={row.original.is_active}
          onCheckedChange={() => toggle.mutate(row.original)}
          aria-label={`Bật/tắt ${row.original.name}`}
        />
      ),
    },
    {
      id: "actions",
      header: "",
      meta: { label: "Thao tác", align: "right" },
      enableSorting: false,
      cell: ({ row }) => (
        <Button
          size="sm"
          variant="ghost"
          className="text-critical hover:text-critical"
          onClick={() => remove.mutate(row.original.id)}
        >
          <Trash2 className="size-3.5" />
          <span className="sr-only">Xóa</span>
        </Button>
      ),
    },
  ]

  return (
    <DataTable
      data={items.data ?? []}
      columns={columns}
      loading={items.isLoading}
      searchPlaceholder="Tìm trong danh mục…"
      pageSize={25}
      actions={<AddDialog kind={kind} />}
      emptyTitle="Danh mục này còn trống"
      emptyDescription="Thêm mục đầu tiên để fanpage và website có thứ để chọn."
    />
  )
}

export default function CatalogPage() {
  const kinds = useQuery({ queryKey: qk.catalogKinds, queryFn: ds.catalogKinds })
  const counts = useMemo(
    () => Object.fromEntries((kinds.data ?? []).map((k) => [k.kind, k.count])),
    [kinds.data],
  )

  return (
    <>
      <PageHeader
        title="Danh mục"
        description="Mục đang được fanpage hoặc website tham chiếu thì không xóa được — hệ thống báo rõ còn bao nhiêu chỗ đang dùng, để bạn tắt thay vì xóa."
        feature="F-04"
      />

      <Tabs defaultValue={KINDS[0].kind}>
        <TabsList className="flex-wrap">
          {KINDS.map((k) => (
            <TabsTrigger key={k.kind} value={k.kind}>
              {k.label}
              {counts[k.kind] ? (
                <Badge variant="secondary" className="ml-1.5 px-1.5 text-[10px]">
                  {counts[k.kind]}
                </Badge>
              ) : null}
            </TabsTrigger>
          ))}
        </TabsList>

        {KINDS.map((k) => (
          <TabsContent key={k.kind} value={k.kind} className="mt-4 space-y-3">
            <p className="text-muted-foreground text-sm">{k.hint}</p>
            <CatalogTable kind={k.kind} />
          </TabsContent>
        ))}
      </Tabs>
    </>
  )
}
