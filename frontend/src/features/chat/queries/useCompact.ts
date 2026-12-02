import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { compactThread, threadContext } from './chat'
import { messagesKey } from './useThreads'

export const contextKey = (threadId: string) => ['context', threadId] as const

/** The chat's context fill, so the Student can be offered a summary when it gets long. */
export const useThreadContext = (threadId: string | undefined) =>
  useQuery({ queryKey: contextKey(threadId ?? ''), queryFn: () => threadContext(threadId!), enabled: !!threadId })

/** Summarise the older messages of a chat. */
export function useCompactThread(threadId: string | undefined) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => compactThread(threadId!),
    onSuccess: (context) => {
      qc.setQueryData(contextKey(threadId!), context)
      // The chat now shows its "Earlier messages summarised" line.
      return qc.invalidateQueries({ queryKey: messagesKey(threadId!) })
    },
  })
}
