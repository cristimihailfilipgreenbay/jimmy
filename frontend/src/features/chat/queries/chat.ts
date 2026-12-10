import { z } from 'zod'
import { ApiError, CONTRACT_MESSAGE, reportContractError, request, requestStream, requestVoid } from '@/lib/http'
import { pageQuery } from '@/lib/pagination'
import { MESSAGES_PAGE, THREADS_PAGE, contextSchema, feedbackSchema, messagesPageSchema, storedConflictSchema, threadItemSchema, threadsPageSchema, streamEventSchema, threadSchema, type ConflictDecision, type Rating, type StreamEvent } from '../schemas/chat'

/** A page of the Space's chats, the most recently active first. */
export const listThreads = (spaceId: string, cursor: string | null) => request(`/spaces/${spaceId}/threads${pageQuery(cursor, { limit: THREADS_PAGE })}`, threadsPageSchema)
/** Rename a chat; an empty name goes back to the first question. */
export const renameThread = (threadId: string, title: string) => request(`/threads/${threadId}`, threadItemSchema, { method: 'PATCH', body: JSON.stringify({ title }) })
export const deleteThread = (threadId: string) => requestVoid(`/threads/${threadId}`, { method: 'DELETE' })
export const createThread = (spaceId: string) => request(`/spaces/${spaceId}/threads`, threadSchema, { method: 'POST' })
/** The newest messages when `cursor` is null, else the ones before it; each page is oldest first. */
export const listMessages = (threadId: string, cursor: string | null) =>
  request(`/threads/${threadId}/messages${pageQuery(cursor, { limit: MESSAGES_PAGE })}`, messagesPageSchema)

/** Calls `onEvent` for each server-sent event of a response until the stream ends. */
async function readEvents(res: Response, onEvent: (e: StreamEvent) => void) {
  if (!res.body) throw new ApiError(res.status, 'unknown', 'The answer did not stream.')
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += value
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() ?? ''
    for (const block of blocks) {
      const type = /^event: (.+)$/m.exec(block)?.[1]
      const data = /^data: (.+)$/m.exec(block)?.[1]
      if (!type || !data) continue
      let received: unknown
      try {
        received = { type, ...JSON.parse(data) }
      } catch {
        received = data
      }
      const parsed = streamEventSchema.safeParse(received)
      if (parsed.success) onEvent(parsed.data)
      else {
        // An event the app cannot read is shown as an error, never dropped.
        reportContractError(`stream event "${type}"`, parsed.error, received)
        onEvent({ type: 'error', code: 'contract', message: CONTRACT_MESSAGE })
      }
    }
  }
}

/** Sends a question and streams the answer. */
export async function sendMessage(threadId: string, content: string, onEvent: (e: StreamEvent) => void, signal: AbortSignal) {
  const res = await requestStream(`/threads/${threadId}/messages`, { method: 'POST', body: JSON.stringify({ content }), signal })
  await readEvents(res, onEvent)
}

/** Answers a pause and streams the rest of the answer. */
export async function resumeThread(
  threadId: string,
  interruptId: string,
  decision: ConflictDecision,
  onEvent: (e: StreamEvent) => void,
  signal: AbortSignal,
) {
  const res = await requestStream(`/threads/${threadId}/resume`, {
    method: 'POST',
    body: JSON.stringify({ interrupt_id: interruptId, decision }),
    signal,
  })
  await readEvents(res, onEvent)
}

export const listConflicts = (spaceId: string) => request(`/spaces/${spaceId}/conflicts`, z.array(storedConflictSchema))
export const forgetConflict = (spaceId: string, id: string) => requestVoid(`/spaces/${spaceId}/conflicts/${id}`, { method: 'DELETE' })

/** Rate an answer; a new rating replaces the old one. */
export const rateAnswer = (messageId: string, rating: Rating, comment?: string) =>
  request(`/messages/${messageId}/feedback`, feedbackSchema, { method: 'POST', body: JSON.stringify({ rating, comment }) })
export const clearRating = (messageId: string) => requestVoid(`/messages/${messageId}/feedback`, { method: 'DELETE' }).then(() => null)

/** How full the model's context window is for a chat. */
export const threadContext = (threadId: string) => request(`/threads/${threadId}/context`, contextSchema)
/** Replace the older messages by a Conversation summary; only when the Student asked. */
export const compactThread = (threadId: string) => request(`/threads/${threadId}/compact`, contextSchema, { method: 'POST' })
