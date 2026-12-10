/**
 * Checks, at build time, that each Zod schema describes the same data as the backend's
 * response model. `lib/api-types.ts` is generated from the backend's OpenAPI schema
 * (`npm run contract:types`); a type that is not the same in both directions fails `tsc`.
 * Nothing imports this file: it exists only to be type-checked.
 */
import type { z } from 'zod'
import type { components } from '@/lib/api-types'
import type { studentSchema } from '@/features/auth/schemas/auth'
import type { onboardingResponseSchema } from '@/features/onboarding/schemas/onboarding'
import type { profileSchema } from '@/features/settings/schemas/settings'
import type { settingsSchema, usageSchema } from '@/features/developer/schemas/developer'
import type { spaceSchema, spacesPageSchema } from '@/features/spaces/schemas/space'
import type { packsPageSchema, shelfPageSchema, libraryStateSchema } from '@/features/library/schemas/library'
import type { contextSchema, feedbackSchema, messagesPageSchema, streamEventSchema, threadItemSchema, threadSchema, threadsPageSchema } from '@/features/chat/schemas/chat'
import type { answerOutSchema, historySchema, pastSessionsSchema, recapSchema, sessionSchema, weakTopicsPageSchema } from '@/features/study/schemas/study'
import type { documentSchema } from '@/features/notes/schemas/document'
import type { deckPageSchema, draftsPageSchema } from '@/features/flashcards/schemas/flashcards'
import type { learnedMaterialSchema, jobEventSchema } from '@/features/learned/schemas/learned'
import type { threadDetailSchema, topicSchema, topicsPageSchema } from '@/features/topics/schemas/topic'

type Api = components['schemas']
type Same<A, B> = [A] extends [B] ? ([B] extends [A] ? true : false) : false
type Expect<T extends true> = T

export type Contract = [
  Expect<Same<z.infer<typeof studentSchema>, Api['StudentOut']>>,
  Expect<Same<z.infer<typeof onboardingResponseSchema>, Api['OnboardingOut']>>,
  Expect<Same<z.infer<typeof profileSchema>, Api['ProfileOut']>>,
  Expect<Same<z.infer<typeof settingsSchema>, Api['SettingsOut']>>,
  Expect<Same<z.infer<typeof usageSchema>, Api['UsageOut']>>,
  Expect<Same<z.infer<typeof contextSchema>, Api['ContextOut']>>,
  Expect<Same<z.infer<typeof spaceSchema>, Api['SpaceOut']>>,
  Expect<Same<z.infer<typeof spacesPageSchema>, Api['SpacesPage']>>,
  Expect<Same<z.infer<typeof packsPageSchema>, Api['CursorPage_PackOut_']>>,
  Expect<Same<z.infer<typeof shelfPageSchema>, Api['CursorPage_ShelfBook_']>>,
  Expect<Same<z.infer<typeof libraryStateSchema>, Api['LibraryOut']>>,
  Expect<Same<z.infer<typeof threadSchema>, Api['ThreadOut']>>,
  Expect<Same<z.infer<typeof threadItemSchema>, Api['ThreadItemOut']>>,
  Expect<Same<z.infer<typeof threadsPageSchema>, Api['CursorPage_ThreadItemOut_']>>,
  Expect<Same<z.infer<typeof messagesPageSchema>, Api['CursorPage_MessageOut_']>>,
  Expect<Same<z.infer<typeof feedbackSchema>, Api['app__feedback__schemas__FeedbackOut']>>,
  Expect<Same<z.infer<typeof streamEventSchema>, Api['StreamEvent']>>,
  Expect<Same<z.infer<typeof jobEventSchema>, Api['JobEvent']>>,
  Expect<Same<z.infer<typeof sessionSchema>, Api['SessionOut']>>,
  Expect<Same<z.infer<typeof answerOutSchema>, Api['AnswerOut']>>,
  Expect<Same<z.infer<typeof historySchema>, Api['HistoryOut']>>,
  Expect<Same<z.infer<typeof recapSchema>, Api['RecapOut']>>,
  Expect<Same<z.infer<typeof pastSessionsSchema>, Api['PastSessionsOut']>>,
  Expect<Same<z.infer<typeof weakTopicsPageSchema>, Api['CursorPage_WeakTopicOut_']>>,
  Expect<Same<z.infer<typeof documentSchema>, Api['DocumentOut']>>,
  Expect<Same<z.infer<typeof deckPageSchema>, Api['DeckPage']>>,
  Expect<Same<z.infer<typeof draftsPageSchema>, Api['CursorPage_DraftOut_']>>,
  Expect<Same<z.infer<typeof learnedMaterialSchema>, Api['LearnedMaterialOut']>>,
  Expect<Same<z.infer<typeof topicSchema>, Api['TopicOut']>>,
  Expect<Same<z.infer<typeof topicsPageSchema>, Api['CursorPage_TopicOut_']>>,
  Expect<Same<z.infer<typeof threadDetailSchema>, Api['ThreadDetail']>>,
]
