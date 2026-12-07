import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { errMessage } from "@/lib/api"

interface Options<TArgs, TResult> {
  /** Ham goi API. */
  run: (args: TArgs) => Promise<TResult>
  /** Thong bao khi xong. Nhan ket qua de ghep so vao cau thong bao. */
  success?: string | ((result: TResult, args: TArgs) => string)
  /** Cac tien to khoa cache can lam moi. Vi du ["fanpages", "queues"]. */
  invalidate?: readonly (readonly unknown[])[]
  onDone?: (result: TResult) => void
}

/**
 * Mot cho duy nhat cho moi hanh dong ghi: goi API, bao toast, lam moi cache.
 *
 * Vi sao khong goi useMutation truc tiep o tung man: ba thu tren de quen mot
 * thu — hay quen nhat la invalidate, va UI hien so cu sau khi luu, nguoi dung
 * tuong khong luu duoc roi bam lai.
 */
export function useAction<TArgs = void, TResult = unknown>({
  run,
  success,
  invalidate,
  onDone,
}: Options<TArgs, TResult>) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: run,
    onSuccess: async (result, args) => {
      const text = typeof success === "function" ? success(result, args) : success
      if (text) toast.success(text)
      for (const key of invalidate ?? []) {
        await qc.invalidateQueries({ queryKey: key })
      }
      onDone?.(result)
    },
    onError: (error) => {
      toast.error("Không thực hiện được", { description: errMessage(error) })
    },
  })
}
