import { z } from 'zod'
import { apiErrorSchema } from '@/lib/schemas/apiError'

export class ApiError extends Error {
  status: number
  code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

/** What the Student sees when the server's reply is not what the app expects. */
export const CONTRACT_MESSAGE = 'Jimmy got a reply the app did not understand. Please try again.'

/** A reply that does not match its schema: the details go to the console for developers. */
export function reportContractError(source: string, error: z.ZodError, received: unknown) {
  console.error(`[contract] ${source} does not match its schema`, error.issues, received)
}

export const errorMessage = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback)

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers)
  // A FormData body sets its own Content-Type (with the multipart boundary).
  if (typeof init.body === 'string') headers.set('Content-Type', 'application/json')
  const res = await fetch(`/api${path}`, { ...init, headers, credentials: 'same-origin' })
  if (!res.ok) {
    const body = apiErrorSchema.safeParse(await res.json().catch(() => null))
    throw new ApiError(
      res.status,
      body.success ? body.data.error.code : 'unknown',
      body.success ? body.data.error.message : `Request failed (${res.status})`,
    )
  }
  return res
}

/** Calls the API and parses the response with the schema, so types come from the schema. */
export async function request<S extends z.ZodType>(path: string, schema: S, init: RequestInit = {}): Promise<z.infer<S>> {
  const res = await send(path, init)
  const body: unknown = await res.json()
  const parsed = schema.safeParse(body)
  if (!parsed.success) {
    reportContractError(`${init.method ?? 'GET'} ${path}`, parsed.error, body)
    throw new ApiError(res.status, 'contract', CONTRACT_MESSAGE)
  }
  return parsed.data
}

/** For endpoints that answer 204 with no body. */
export async function requestVoid(path: string, init: RequestInit = {}): Promise<void> {
  await send(path, init)
}

/** For streaming endpoints: the response with its body unread, after the same error handling. */
export const requestStream = (path: string, init: RequestInit = {}) => send(path, init)
