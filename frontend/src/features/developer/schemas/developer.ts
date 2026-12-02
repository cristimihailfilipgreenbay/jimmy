import { z } from 'zod'

// Mirrors the backend's SettingsOut, ModelOut and UsageOut (app/settings/schemas.py).
export const toolSchema = z.object({ name: z.string(), label: z.string(), description: z.string(), enabled: z.boolean() })

export const settingsSchema = z.object({
  tutor_model: z.string(),
  temperature: z.number(),
  max_tokens: z.number(),
  tools: z.array(toolSchema),
  show_usage: z.boolean(),
  embedding_model: z.string(),
  embedding_dimensions: z.number(),
  embedding_locked: z.boolean(),
  // The Student's Daily limit in dollars (0: none), the most it can be set to, and what is spent today.
  daily_limit_usd: z.number(),
  max_daily_limit_usd: z.number(),
  spent_today_usd: z.number(),
})
export type DeveloperSettings = z.infer<typeof settingsSchema>

/** What PUT /settings takes; only what is sent changes. */
export type SettingsChange = Partial<Pick<DeveloperSettings, 'tutor_model' | 'temperature' | 'max_tokens' | 'show_usage' | 'daily_limit_usd'>> & {
  tools?: Record<string, boolean>
}

export const MAX_TOKENS_RANGE = { min: 128, max: 8192, step: 128 }
export const maxTokensSchema = z.number().int().min(MAX_TOKENS_RANGE.min).max(MAX_TOKENS_RANGE.max)

export const modelSchema = z.object({
  id: z.string(),
  name: z.string(),
  description: z.string(),
  prompt: z.number().nullable(),
  completion: z.number().nullable(),
  // Whether the model uses a temperature; null when OpenRouter could not be asked.
  supports_temperature: z.boolean().nullable(),
})
export type ModelOption = z.infer<typeof modelSchema>
export const modelsSchema = z.array(modelSchema)

// One Model call from the ledger.
export const usageItemSchema = z.object({
  id: z.string(),
  created_at: z.string(),
  purpose: z.string(),
  model: z.string(),
  tokens_in: z.number(),
  tokens_out: z.number(),
  cost_usd: z.number().nullable(),
  // True when the cost is tokens times the list price, not OpenRouter's own figure.
  cost_estimated: z.boolean(),
  latency_ms: z.number(),
  status: z.string(),
})
// How full the model's context window is for the latest chat; null before any chat.
export const contextSchema = z.object({
  model: z.string(),
  window_tokens: z.number(),
  used_tokens: z.number(),
  // Above this the older messages are replaced by a Conversation summary.
  threshold_tokens: z.number(),
  summarised: z.boolean(),
})
export const usageSchema = z.object({
  total_usd: z.number(),
  calls: z.number(),
  today_usd: z.number(),
  daily_limit_usd: z.number(),
  resets_at: z.string(),
  context: contextSchema.nullable(),
  items: z.array(usageItemSchema),
})
export type Usage = z.infer<typeof usageSchema>
