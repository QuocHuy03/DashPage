import { useEffect, useState } from "react"
import { useNavigate } from "react-router"
import { Search } from "lucide-react"
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command"
import { Button } from "@/components/ui/button"
import { visibleNav } from "@/config/nav"
import { effectiveRole, useAuth } from "@/stores/auth"

/**
 * Ctrl/Cmd+K — 20 muc nav thi click lau hon go. Bat buoc co o dashboard nhieu man.
 */
export function CommandPalette() {
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()
  const user = useAuth((s) => s.user)
  const groups = visibleNav(effectiveRole(user))

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault()
        setOpen((v) => !v)
      }
    }
    document.addEventListener("keydown", onKey)
    return () => document.removeEventListener("keydown", onKey)
  }, [])

  return (
    <>
      <Button
        variant="outline"
        size="sm"
        onClick={() => setOpen(true)}
        className="text-muted-foreground size-9 shrink-0 justify-center gap-2 px-0 font-normal sm:w-64 sm:justify-start sm:px-3"
      >
        <Search className="size-4" />
        {/* Man hep chi con icon — chu + phim tat chiem het cho cua header */}
        <span className="hidden flex-1 text-left sm:inline">Tìm nhanh…</span>
        <kbd className="bg-muted text-muted-foreground hidden rounded border px-1.5 py-0.5 text-[10px] sm:inline-block">
          Ctrl K
        </kbd>
      </Button>

      <CommandDialog open={open} onOpenChange={setOpen} title="Tìm nhanh">
        <CommandInput placeholder="Gõ tên màn hình hoặc chức năng…" />
        <CommandList>
          <CommandEmpty>Không tìm thấy.</CommandEmpty>
          {groups.map((group) => (
            <CommandGroup key={group.label} heading={group.label}>
              {group.items.map((item) => (
                <CommandItem
                  key={item.url}
                  value={`${item.title} ${group.label} ${item.feature ?? ""}`}
                  onSelect={() => {
                    setOpen(false)
                    navigate(item.url)
                  }}
                >
                  {item.icon ? <item.icon className="size-4" /> : null}
                  <span>{item.title}</span>
                  {item.feature ? (
                    <span className="text-muted-foreground ml-auto text-xs">{item.feature}</span>
                  ) : null}
                </CommandItem>
              ))}
            </CommandGroup>
          ))}
        </CommandList>
      </CommandDialog>
    </>
  )
}
