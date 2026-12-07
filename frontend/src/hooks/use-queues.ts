import { useQuery } from "@tanstack/react-query"
import { ds } from "@/lib/data-source"
import { qk } from "@/lib/query"

/** Hang doi "can xu ly" — dung o ca sidebar badge va dashboard, nen 1 query dung chung cache. */
export function useQueues() {
  return useQuery({ queryKey: qk.queues, queryFn: ds.queues, staleTime: 120_000 })
}
