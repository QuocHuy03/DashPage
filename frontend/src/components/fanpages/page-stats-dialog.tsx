import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Area, AreaChart, CartesianGrid, XAxis, YAxis } from "recharts";
import { KeyRound, RefreshCw, Trash2, UserPlus } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import { EmptyState } from "@/components/common/empty-state";
import { ChartSkeleton } from "@/components/common/loading";
import { TokenBadge } from "@/components/common/status-badge";
import { useAction } from "@/hooks/use-action";
import { ds, type PageHolder, type TokenSource } from "@/lib/data-source";
import { nc, relative } from "@/lib/format";
import { qk } from "@/lib/query";
import { atLeast, useAuth } from "@/stores/auth";
import type { Fanpage } from "@/types";

const CHART: ChartConfig = {
  views: { label: "Lượt xem", color: "var(--chart-1)" },
};

interface Props {
  page: Fanpage | null;
  onClose: () => void;
}

/**
 * F-05-33 — modal thong ke mot page, ba tab.
 *
 * Gop ba thu vao mot cho vi khi xem mot page nguoi ta hoi ba cau lien tiep: ai
 * dang cam no, token con song khong, va no dang len hay xuong. Tach ra ba man
 * thi phai nho page nay ten gi roi di tim lai o ca ba noi.
 */
export function PageStatsDialog({ page, onClose }: Props) {
  const me = useAuth((s) => s.user);
  const canAssign = atLeast(me, "leader");
  const [days, setDays] = useState("30");

  const stats = useQuery({
    queryKey: [...qk.fanpageStats(page?.id ?? 0), days],
    queryFn: () => ds.fanpageStats(page!.id, Number(days)),
    enabled: Boolean(page),
  });

  return (
    <Dialog open={Boolean(page)} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle className="truncate">
            {page?.name ?? "Thống kê page"}
          </DialogTitle>
          <DialogDescription>
            <span className="num">{page?.page_id}</span>
            {stats.data?.posts_total != null
              ? ` · ${nc(stats.data.posts_total)} bài từ trước tới nay`
              : ""}
          </DialogDescription>
        </DialogHeader>

        <Tabs defaultValue="people">
          <TabsList>
            <TabsTrigger value="people">Nhân sự &amp; Domain bọc</TabsTrigger>
            <TabsTrigger value="tokens">Access Token</TabsTrigger>
            <TabsTrigger value="chart">Biểu đồ</TabsTrigger>
          </TabsList>

          <TabsContent value="people" className="mt-4">
            <HoldersTab
              page={page}
              holders={stats.data?.holders ?? []}
              canAssign={canAssign}
            />
            <WrapDomain
              domain={stats.data?.wrap_domain ?? null}
              website={page?.website_domain ?? null}
            />
          </TabsContent>

          <TabsContent value="tokens" className="mt-4">
            <TokensTab
              pageId={page?.id ?? 0}
              tokens={stats.data?.tokens ?? []}
              loading={stats.isLoading}
              canManage={atLeast(me, "manager")}
            />
          </TabsContent>

          <TabsContent value="chart" className="mt-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <p className="text-muted-foreground text-sm">
                Lượt xem theo ngày
              </p>
              <Select value={days} onValueChange={setDays}>
                <SelectTrigger className="w-[7.5rem]" aria-label="Khoảng ngày">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="7">7 ngày</SelectItem>
                  <SelectItem value="30">30 ngày</SelectItem>
                  <SelectItem value="90">90 ngày</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <SeriesChart
              series={stats.data?.series ?? []}
              loading={stats.isLoading}
            />
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}

/* ------------------------------------------------------- tab 1: nhan su */

function HoldersTab({
  page,
  holders,
  canAssign,
}: {
  page: Fanpage | null;
  holders: PageHolder[];
  canAssign: boolean;
}) {
  const [userId, setUserId] = useState("");
  const [limit, setLimit] = useState("4");

  const employees = useQuery({
    queryKey: qk.employees(),
    queryFn: () => ds.employees(),
    enabled: canAssign,
  });

  const invalidate = page
    ? [qk.fanpageStats(page.id), qk.fanpages(), qk.employees(), qk.queues]
    : [];

  const add = useAction({
    run: () =>
      ds.addPageHolder(page!.id, {
        user_id: Number(userId),
        daily_post_limit: Number(limit) || 0,
      }),
    success: "Đã gán nhân sự vào page.",
    invalidate,
    onDone: () => setUserId(""),
  });
  const drop = useAction({
    run: (uid: number) => ds.removePageHolder(page!.id, uid),
    success: "Đã gỡ khỏi page. Lượt xem lúc gỡ đã chốt vào lịch sử.",
    invalidate,
  });

  // Nguoi dang cam roi thi khong hien trong o chon nua: chon lai chi am tham
  // doi chi tieu, khong ai doi the ma lai khong co gi bao da doi.
  const held = new Set(holders.map((h) => h.user_id));
  const free = (employees.data ?? []).filter(
    (e) => e.is_active && !held.has(e.id),
  );

  return (
    <div className="space-y-3">
      {holders.length === 0 ? (
        <EmptyState
          icon={UserPlus}
          title="Chưa ai cầm page này"
          description="Page không có người phụ trách thì không ai bị tính chỉ tiêu bài cho nó."
        />
      ) : (
        <ul className="divide-border divide-y rounded-md border">
          {holders.map((h) => (
            <li key={h.user_id} className="flex items-center gap-3 px-3 py-2">
              <span className="min-w-0 flex-1 truncate text-sm font-medium">
                {h.user_name ?? `#${h.user_id}`}
              </span>
              <Badge variant="outline" className="shrink-0">
                {h.daily_post_limit} bài/ngày
              </Badge>
              {canAssign ? (
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Gỡ ${h.user_name ?? h.user_id} khỏi page`}
                  onClick={() => drop.mutate(h.user_id)}
                  disabled={drop.isPending}
                >
                  <Trash2 className="text-critical size-4" />
                </Button>
              ) : null}
            </li>
          ))}
        </ul>
      )}

      {canAssign ? (
        <div className="flex flex-wrap items-end gap-2">
          <div className="grid min-w-52 flex-1 gap-1.5">
            <Label htmlFor="holder-user">Thêm nhân sự</Label>
            <Select value={userId} onValueChange={setUserId}>
              <SelectTrigger id="holder-user" className="w-full">
                <SelectValue placeholder="Chọn người…" />
              </SelectTrigger>
              <SelectContent>
                {free.map((e) => (
                  <SelectItem key={e.id} value={String(e.id)}>
                    {e.full_name}
                    {e.team_name ? ` · ${e.team_name}` : ""}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid w-28 gap-1.5">
            <Label htmlFor="holder-limit">Bài/ngày</Label>
            <Input
              id="holder-limit"
              type="number"
              min={0}
              value={limit}
              onChange={(e) => setLimit(e.target.value)}
            />
          </div>
          <Button
            onClick={() => add.mutate()}
            disabled={!userId || add.isPending}
          >
            <UserPlus className="size-4" /> Gán
          </Button>
        </div>
      ) : null}
    </div>
  );
}

function WrapDomain({
  domain,
  website,
}: {
  domain: string | null;
  website: string | null;
}) {
  return (
    <div className="bg-muted/50 mt-4 rounded-md px-3 py-2 text-sm">
      <p className="text-muted-foreground text-xs">Domain bọc</p>
      {domain ? (
        <p className="num truncate">{domain}</p>
      ) : (
        <p className="text-muted-foreground">
          {website
            ? `Website ${website} chưa gắn domain bọc — link đăng lên sẽ lộ domain thật.`
            : "Page chưa gắn website nào."}
        </p>
      )}
    </div>
  );
}

/* --------------------------------------------------------- tab 2: token */

/* F-05-34 — nhieu token / page, kiem tung token. Manager quan ly ngay tai day
   (endpoint /graph/tokens la RequireManager), khong can vao man Graph API (admin). */
function TokensTab({
  pageId,
  tokens,
  loading,
  canManage,
}: {
  pageId: number;
  tokens: TokenSource[];
  loading: boolean;
  canManage: boolean;
}) {
  const [label, setLabel] = useState("");
  const [token, setToken] = useState("");
  const invalidate = [qk.fanpageStats(pageId), qk.fanpages(), qk.tokens()];
  const add = useAction({
    run: () =>
      ds.addToken({
        label: label.trim(),
        token: token.trim(),
        kind: "page",
        fanpage_id: pageId,
      }),
    success: "Đã thêm token.",
    invalidate,
    onDone: () => {
      setLabel("");
      setToken("");
    },
  });
  const check = useAction({
    run: (id: number) => ds.checkToken(id),
    success: (r) =>
      String(
        r.message ?? (r.ok ? "Token còn sống." : "Token không dùng được."),
      ),
    invalidate,
  });
  const revoke = useAction({
    run: (id: number) => ds.revokeToken(id),
    success: "Đã gỡ token.",
    invalidate,
  });

  if (loading) return <ChartSkeleton className="h-32 w-full" />;
  return (
    <div className="space-y-3">
      {canManage ? (
        <div className="flex flex-wrap items-end gap-2">
          <div className="grid gap-1.5">
            <Label htmlFor="tk-label">Tên token</Label>
            <Input
              id="tk-label"
              className="w-40"
              placeholder="Token chính"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
            />
          </div>
          <div className="grid min-w-0 flex-1 gap-1.5">
            <Label htmlFor="tk-value">Page access token</Label>
            <Input
              id="tk-value"
              type="password"
              autoComplete="off"
              placeholder="EAAG…"
              value={token}
              onChange={(e) => setToken(e.target.value)}
            />
          </div>
          <Button
            disabled={
              !label.trim() || token.trim().length < 10 || add.isPending
            }
            onClick={() => add.mutate()}
          >
            <KeyRound className="size-4" /> Thêm
          </Button>
        </div>
      ) : null}
      {tokens.length === 0 ? (
        <EmptyState
          icon={KeyRound}
          title="Page chưa có token nào"
          description="Không có token thì không kéo được số liệu, và mọi con số của page này sẽ đứng yên."
        />
      ) : (
        <ul className="divide-border divide-y rounded-md border">
          {tokens.map((t) => (
            <li key={t.id} className="space-y-1 px-3 py-2">
              <div className="flex items-center gap-2">
                <span className="min-w-0 flex-1 truncate text-sm font-medium">
                  {t.label}
                </span>
                <TokenBadge value={t.health} />
                {canManage ? (
                  <>
                    <Button
                      size="icon"
                      variant="ghost"
                      className="size-7"
                      title="Kiểm token"
                      disabled={check.isPending}
                      onClick={() => check.mutate(t.id)}
                    >
                      <RefreshCw className="size-3.5" />
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      className="text-critical hover:text-critical size-7"
                      title="Gỡ token"
                      onClick={() => {
                        if (window.confirm(`Gỡ token "${t.label}"?`))
                          revoke.mutate(t.id);
                      }}
                    >
                      <Trash2 className="size-3.5" />
                    </Button>
                  </>
                ) : null}
              </div>
              <p className="text-muted-foreground num truncate text-xs">
                {t.token_masked ?? "—"}
                {t.expires_at
                  ? ` · hết hạn ${relative(t.expires_at)}`
                  : " · không hạn cố định"}
              </p>
              {t.last_error ? (
                <p className="text-critical text-xs">{t.last_error}</p>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/* -------------------------------------------------------- tab 3: bieu do */

function SeriesChart({
  series,
  loading,
}: {
  series: { date: string; views: number; followers: number }[];
  loading: boolean;
}) {
  const data = useMemo(
    () => series.map((d) => ({ ...d, label: d.date.slice(5) })),
    [series],
  );
  if (loading) return <ChartSkeleton className="h-64 w-full" />;
  if (data.length === 0) {
    return (
      <EmptyState
        title="Chưa có số liệu ngày nào"
        description="Biểu đồ hiện ra sau lần đồng bộ GA4 đầu tiên có dữ liệu của page này."
      />
    );
  }
  return (
    <ChartContainer config={CHART} className="h-64 w-full">
      <AreaChart data={data} margin={{ left: 4, right: 8, top: 8 }}>
        <CartesianGrid vertical={false} strokeDasharray="3 3" />
        <XAxis
          dataKey="label"
          tickLine={false}
          axisLine={false}
          tickMargin={8}
          minTickGap={24}
        />
        <YAxis
          tickLine={false}
          axisLine={false}
          width={48}
          tickFormatter={(v) => nc(Number(v))}
        />
        <ChartTooltip content={<ChartTooltipContent />} />
        <Area
          dataKey="views"
          type="monotone"
          stroke="var(--color-views)"
          fill="var(--color-views)"
          fillOpacity={0.15}
          strokeWidth={2}
        />
      </AreaChart>
    </ChartContainer>
  );
}
