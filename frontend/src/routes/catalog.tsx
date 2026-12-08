import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Pencil, Plus, Trash2 } from "lucide-react"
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
import { atLeast, useAuth } from "@/stores/auth"

/** Loai danh muc he thong dung. Them loai moi khong can migration. */
const KINDS: { kind: string; label: string; hint: string }[] = [
  { kind: "niche", label: "Chủ đề", hint: "Gắn cho fanpage và website để lọc theo ngách." },
  { kind: "category", label: "Chuyên mục bài", hint: "Phân loại bài viết trên website." },
  { kind: "country", label: "Quốc gia", hint: "Dùng cho fanpage, website và báo cáo theo geo." },
  { kind: "language", label: "Ngôn ngữ", hint: "Ngôn ngữ nội dung của page/site." },
  { kind: "reject_reason", label: "Lý do từ chối", hint: "Chọn nhanh khi từ chối bài." },
]

/* Them moi hoac sua (F-04-01..03: sua ten / slug). Backend chi cho admin ghi. */
function ItemDialog({ kind, item }: { kind: string; item?: CatalogItem }) {
  const editing = item !== undefined
  const [open, setOpen] = useState(false)
  const [name, setName] = useState(item?.name ?? "")
  const [slug, setSlug] = useState(item?.slug ?? "")

  const save = useAction({
    run: () =>
      editing
        ? ds.updateCatalogItem(item.id, {
            kind,
            name: name.trim(),
            ...(slug.trim() ? { slug: slug.trim() } : {}),
          })
        : ds.createCatalogItem({ kind, name: name.trim(), slug: slug.trim() || null }),
    success: editing ? "Đã lưu mục." : "Đã thêm mục.",
    invalidate: [qk.catalog(), qk.catalogKinds],
    onDone: () => {
      setOpen(false)
      if (!editing) {
        setName("")
        setSlug("")
      }
    },
  })

  const label = KINDS.find((k) => k.kind === kind)?.label ?? kind

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        {editing ? (
          <Button size="sm" variant="ghost" aria-label={`Sửa ${item.name}`}>
            <Pencil className="size-3.5" />
          </Button>
        ) : (
          <Button>
            <Plus className="size-4" /> Thêm {label.toLowerCase()}
          </Button>
        )}
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            {editing ? "Sửa" : "Thêm"} {label.toLowerCase()}
          </DialogTitle>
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
          <Button onClick={() => save.mutate()} disabled={!name.trim() || save.isPending}>
            {save.isPending ? "Đang lưu…" : editing ? "Lưu" : "Thêm"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function CatalogTable({ kind }: { kind: string }) {
  // Manager xem duoc danh muc, nhung moi thao tac ghi la RequireAdmin.
  const isAdmin = atLeast(useAuth((s) => s.user), "admin")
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
          disabled={!isAdmin}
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
      cell: ({ row }) =>
        isAdmin ? (
          <div className="flex justify-end gap-1">
            <ItemDialog kind={kind} item={row.original} />
            <Button
              size="sm"
              variant="ghost"
              className="text-critical hover:text-critical"
              onClick={() => remove.mutate(row.original.id)}
            >
              <Trash2 className="size-3.5" />
              <span className="sr-only">Xóa</span>
            </Button>
          </div>
        ) : null,
    },
  ]

  return (
    <DataTable
      data={items.data ?? []}
      columns={columns}
      loading={items.isLoading}
      searchPlaceholder="Tìm trong danh mục…"
      pageSize={25}
      actions={isAdmin ? <ItemDialog kind={kind} /> : null}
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
