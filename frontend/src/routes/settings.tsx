import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Bot, KeyRound, Save, Send, Target, Wrench } from "lucide-react"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PageHeader } from "@/components/common/page-header"
import { StatGrid } from "@/components/common/stat-grid"
import { useAction } from "@/hooks/use-action"
import { ds, type SettingRow } from "@/lib/data-source"
import { qk } from "@/lib/query"

const GROUP_META: Record<string, { label: string; hint: string }> = {
  target: {
    label: "Chỉ tiêu",
    hint: "Chỉ tiêu bài/ngày toàn công ty dùng cho cổng chặn xin lưu kho và cho validation chỉ tiêu từng page.",
  },
  ai: {
    label: "AI Writer",
    hint: "API key được mã hóa khi lưu và chỉ hiện bản che. Không có cách xem lại bản gốc.",
  },
  telegram: {
    label: "Telegram",
    hint: "Mỗi loại báo cáo có công tắc riêng. Tắt thì cron vẫn chạy nhưng không gửi tin.",
  },
  ga4: {
    label: "GA4",
    hint: "Dán JSON Service Account. Thiếu cái này là không đồng bộ được traffic, và traffic là số tính lương.",
  },
  facebook: { label: "Facebook", hint: "App ID / App secret để debug_token và claim BM." },
  hrm: { label: "Chấm công & Lương", hint: "Giờ chuẩn, mức phạt, hạn mức phép." },
  system: { label: "Hệ thống", hint: "Các tham số vận hành khác." },
}

const BOOL_KEYS = new Set([
  "telegram_enable_morning",
  "telegram_enable_missing_posts",
  "telegram_enable_traffic",
  "telegram_enable_uptime",
])

const LONG_KEYS = new Set(["ga4_service_account_json"])

type ProviderInfo = { base_url: string; recommended_model: string; models?: string[] }

/**
 * Dialog nay duoc mount lai bang key={group} nen draft tu rong khi doi tab —
 * khong can effect reset, va khong co setState trong effect.
 */
function GroupForm({ group, rows }: { group: string; rows: SettingRow[] }) {
  const [draft, setDraft] = useState<Record<string, string>>({})

  const changed = Object.keys(draft).length > 0
  const current = (key: string) =>
    draft[key] ?? String(rows.find((r) => r.key === key)?.value ?? "")

  // F-04-08/09 — chon provider thi tu dien base URL + model khuyen dung.
  const aiConfig = useQuery({
    queryKey: qk.aiConfig,
    queryFn: ds.aiConfig,
    enabled: group === "ai",
  })
  const providers = (aiConfig.data?.providers ?? {}) as Record<string, ProviderInfo>
  const providerInfo = providers[current("ai_provider")]

  const aiSelect = (row: SettingRow) => {
    if (row.key === "ai_provider") {
      const names = Object.keys(providers)
      const value = current(row.key)
      return (
        <Select
          value={value}
          onValueChange={(p) =>
            setDraft((d) => ({
              ...d,
              ai_provider: p,
              ai_base_url: providers[p]?.base_url ?? "",
              ai_model: providers[p]?.recommended_model ?? "",
            }))
          }
        >
          <SelectTrigger id={row.key}>
            <SelectValue placeholder="Chọn provider" />
          </SelectTrigger>
          <SelectContent>
            {(names.includes(value) || !value ? names : [value, ...names]).map((p) => (
              <SelectItem key={p} value={p}>
                {p}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      )
    }
    if (row.key === "ai_model" && providerInfo) {
      const value = current(row.key)
      const models = providerInfo.models ?? [providerInfo.recommended_model]
      const options = value && !models.includes(value) ? [...models, value] : models
      return (
        <Select value={value} onValueChange={(m) => setDraft((d) => ({ ...d, ai_model: m }))}>
          <SelectTrigger id={row.key}>
            <SelectValue placeholder="Chọn model" />
          </SelectTrigger>
          <SelectContent>
            {options.map((m) => (
              <SelectItem key={m} value={m}>
                {m}
                {m === providerInfo.recommended_model ? " (Khuyên dùng)" : ""}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      )
    }
    return null
  }

  const save = useAction({
    run: () => ds.saveSettings(draft),
    success: `Đã lưu ${Object.keys(draft).length} cấu hình.`,
    invalidate: [qk.settings(), qk.companyTarget, qk.aiConfig],
    onDone: () => setDraft({}),
  })

  const meta = GROUP_META[group] ?? { label: group, hint: "" }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{meta.label}</CardTitle>
        <CardDescription>{meta.hint}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {rows.map((row) => {
          const value = draft[row.key] ?? row.value ?? ""
          if (BOOL_KEYS.has(row.key)) {
            const on = value === "1" || value === "true"
            return (
              <div key={row.key} className="flex items-center justify-between gap-4">
                <div className="min-w-0">
                  <Label htmlFor={row.key} className="font-normal">
                    {row.label ?? row.key}
                  </Label>
                  <p className="text-muted-foreground font-mono text-xs">{row.key}</p>
                </div>
                <Switch
                  id={row.key}
                  checked={on}
                  onCheckedChange={(v) =>
                    setDraft((d) => ({ ...d, [row.key]: v ? "1" : "0" }))
                  }
                />
              </div>
            )
          }
          return (
            <div key={row.key} className="grid max-w-xl gap-1.5">
              <Label htmlFor={row.key} className="flex items-center gap-2 font-normal">
                {row.label ?? row.key}
                {row.is_secret ? (
                  <Badge variant="outline" className="gap-1 text-[10px]">
                    <KeyRound className="size-3" /> bí mật
                  </Badge>
                ) : null}
              </Label>
              {group === "ai" && aiSelect(row) ? (
                aiSelect(row)
              ) : LONG_KEYS.has(row.key) ? (
                <Textarea
                  id={row.key}
                  rows={4}
                  value={draft[row.key] ?? ""}
                  placeholder={row.value ?? "Dán JSON Service Account vào đây…"}
                  onChange={(e) => setDraft((d) => ({ ...d, [row.key]: e.target.value }))}
                  spellCheck={false}
                  className="font-mono text-xs"
                />
              ) : (
                <Input
                  id={row.key}
                  value={draft[row.key] ?? (row.is_secret ? "" : String(row.value ?? ""))}
                  placeholder={
                    row.is_secret
                      ? (row.value ?? "chưa đặt")
                      : row.key === "ai_base_url"
                        ? providerInfo?.base_url
                        : undefined
                  }
                  onChange={(e) => setDraft((d) => ({ ...d, [row.key]: e.target.value }))}
                  autoComplete="off"
                  spellCheck={false}
                />
              )}
              <p className="text-muted-foreground font-mono text-xs">{row.key}</p>
            </div>
          )
        })}
      </CardContent>
      <CardContent className="border-t pt-4">
        <Button onClick={() => save.mutate()} disabled={!changed || save.isPending} size="sm">
          <Save className="size-4" />
          {save.isPending ? "Đang lưu…" : changed ? `Lưu ${Object.keys(draft).length} thay đổi` : "Chưa có thay đổi"}
        </Button>
      </CardContent>
    </Card>
  )
}

export default function SettingsPage() {
  const settings = useQuery({ queryKey: qk.settings(), queryFn: () => ds.settings() })
  const aiConfig = useQuery({ queryKey: qk.aiConfig, queryFn: ds.aiConfig })
  const target = useQuery({ queryKey: qk.companyTarget, queryFn: ds.companyTarget })

  const grouped = useMemo(() => {
    const map: Record<string, SettingRow[]> = {}
    for (const row of settings.data ?? []) {
      ;(map[row.group] ??= []).push(row)
    }
    return map
  }, [settings.data])

  const testAi = useAction({
    run: ds.testAi,
    success: (r) => String(r.message ?? "Đã kiểm tra."),
  })
  const testTelegram = useAction({
    run: (kind: string) => ds.testTelegram(kind),
    success: (r) =>
      r.sent ? "Đã gửi tin thử qua Telegram." : `Không gửi được: ${r.reason ?? "không rõ"}`,
  })

  const groups = Object.keys(GROUP_META).filter((g) => (grouped[g] ?? []).length > 0)

  return (
    <>
      <PageHeader
        title="Cấu hình"
        description="Mọi bí mật (API key, token, JSON service account) được mã hóa khi lưu và chỉ hiện bản che. Để trống ô bí mật nghĩa là giữ nguyên giá trị cũ."
        feature="F-04"
      />

      <StatGrid cols={3}>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5">
              <Target className="size-3.5" /> Chỉ tiêu bài/ngày công ty
            </CardDescription>
            <CardTitle className="num text-2xl">{target.data?.target ?? "—"}</CardTitle>
          </CardHeader>
          <CardContent className="text-muted-foreground text-xs">
            Hôm nay bạn đã đăng {target.data?.user_today_posted ?? 0} bài, còn thiếu{" "}
            {target.data?.user_missing_today ?? 0}.
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5">
              <Bot className="size-3.5" /> AI Writer
            </CardDescription>
            <CardTitle className="text-base">
              {String(aiConfig.data?.provider ?? "—")} · {String(aiConfig.data?.model ?? "—")}
            </CardTitle>
          </CardHeader>
          <CardContent className="flex items-center gap-2">
            <Badge variant="outline">
              {aiConfig.data?.api_key_set ? "Đã có API key" : "Chưa có API key"}
            </Badge>
            <Button size="sm" variant="outline" onClick={() => testAi.mutate()} disabled={testAi.isPending}>
              <Wrench className="size-3.5" /> Kiểm tra
            </Button>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5">
              <Send className="size-3.5" /> Telegram
            </CardDescription>
            <CardTitle className="text-base">4 loại báo cáo</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-1.5">
            {[
              ["test", "Tin thử"],
              ["morning", "Báo cáo 8h"],
              ["missing_posts", "Thiếu bài"],
              ["traffic", "Traffic 3 ngày"],
            ].map(([kind, label]) => (
              <Button
                key={kind}
                size="sm"
                variant="outline"
                onClick={() => testTelegram.mutate(kind)}
                disabled={testTelegram.isPending}
              >
                {label}
              </Button>
            ))}
          </CardContent>
        </Card>
      </StatGrid>

      {!aiConfig.data?.api_key_set ? (
        <Alert className="mb-4">
          <Bot className="size-4" />
          <AlertTitle>Chưa cấu hình AI</AlertTitle>
          <AlertDescription>
            Màn AI Writer sẽ báo lỗi cho tới khi điền API key ở tab AI Writer bên dưới.
          </AlertDescription>
        </Alert>
      ) : null}

      <Tabs defaultValue={groups[0] ?? "target"}>
        <TabsList className="flex-wrap">
          {groups.map((g) => (
            <TabsTrigger key={g} value={g}>
              {GROUP_META[g].label}
            </TabsTrigger>
          ))}
        </TabsList>
        {groups.map((g) => (
          <TabsContent key={g} value={g} className="mt-4">
            <GroupForm key={g} group={g} rows={grouped[g]} />
          </TabsContent>
        ))}
      </Tabs>
    </>
  )
}
