import { z } from "zod";

export const UserRoleSchema = z.enum(["USER", "ADMIN"]);

export const ErrorCodeSchema = z.enum([
  "VALIDATION_ERROR",
  "UNAUTHENTICATED",
  "FORBIDDEN",
  "NOT_FOUND",
  "METHOD_NOT_ALLOWED",
  "PAYLOAD_TOO_LARGE",
  "PROFILE_REQUIRED",
  "RATE_LIMITED",
  "INTERNAL_ERROR",
  "PRICE_UNAVAILABLE",
  "SERVICE_UNAVAILABLE",
]);

export const HealthResponseSchema = z.object({
  status: z.literal("ok"),
});

export const ReadinessResponseSchema = z.object({
  status: z.literal("ok"),
  checks: z.record(z.string(), z.string()),
});

export const AuthSyncResponseSchema = z.object({
  user_id: z.string().uuid(),
  email: z.string().email().nullable(),
  role: UserRoleSchema,
  has_profile: z.boolean(),
});

export const ErrorDetailSchema = z.object({
  field: z.string(),
  issue: z.string(),
});

export const ErrorBodySchema = z.object({
  code: ErrorCodeSchema,
  message: z.string(),
  request_id: z.string(),
  details: z.array(ErrorDetailSchema).optional().default([]),
});

export const ErrorResponseSchema = z.object({
  error: ErrorBodySchema,
});

export type HealthResponseParsed = z.infer<typeof HealthResponseSchema>;
export type ReadinessResponseParsed = z.infer<typeof ReadinessResponseSchema>;
export type AuthSyncResponseParsed = z.infer<typeof AuthSyncResponseSchema>;
export type ErrorResponseParsed = z.infer<typeof ErrorResponseSchema>;
export type ErrorBodyParsed = z.infer<typeof ErrorBodySchema>;

export const RiskToleranceSchema = z.enum(["CONSERVATIVE", "MODERATE", "GROWTH"]);

export const HorizonSchema = z.enum(["SHORT_TERM", "MEDIUM_TERM", "LONG_TERM"]);

export const FinancialProfileUpsertSchema = z.object({
  monthly_income: z
    .number({ invalid_type_error: "Monthly income is required" })
    .gt(0, "Monthly income must be greater than 0")
    .lte(100_000_000, "Monthly income cannot exceed 100,000,000 PKR"),
  monthly_expenses: z
    .number({ invalid_type_error: "Monthly expenses are required" })
    .min(0, "Monthly expenses cannot be negative")
    .lte(100_000_000, "Monthly expenses cannot exceed 100,000,000 PKR"),
  dependents: z
    .number({ invalid_type_error: "Dependents count is required" })
    .int("Dependents must be a whole number")
    .min(0, "Dependents cannot be negative")
    .max(20, "Dependents cannot exceed 20"),
  existing_savings: z
    .number({ invalid_type_error: "Existing savings are required" })
    .min(0, "Existing savings cannot be negative")
    .lte(10_000_000_000, "Existing savings cannot exceed 10,000,000,000 PKR"),
  risk_tolerance: RiskToleranceSchema,
  horizon: HorizonSchema,
});

export const FinancialProfileResponseSchema = z.object({
  monthly_income: z.string(),
  monthly_expenses: z.string(),
  dependents: z.number().int(),
  existing_savings: z.string(),
  risk_tolerance: RiskToleranceSchema,
  horizon: HorizonSchema,
  investable_surplus: z.string(),
  recommended_emergency_reserve: z.string(),
  emergency_ratio: z.string().nullable(),
  liquidity_priority: z.boolean(),
  updated_at: z.string(),
});

export type FinancialProfileResponseParsed = z.infer<typeof FinancialProfileResponseSchema>;

export const PriceOriginSchema = z.enum(["LIVE_API", "CACHE", "HISTORY_FALLBACK"]);

export const PriceChangeSchema = z.object({
  window: z.string(),
  available: z.boolean(),
  reason: z.string().nullable(),
  from_date: z.string().nullable(),
  from_price: z.string().nullable(),
  to_price: z.string().nullable(),
  change_pct: z.string().nullable(),
});

export const GoldCurrentResponseSchema = z.object({
  pkr_per_tola: z.string(),
  pkr_per_10g: z.string(),
  pkr_per_gram: z.string(),
  usd_per_oz: z.string().nullable(),
  usd_pkr: z.string().nullable(),
  price_date: z.string(),
  fetched_at: z.string(),
  source: PriceOriginSchema,
  is_stale: z.boolean(),
  changes: z.array(PriceChangeSchema),
  high_365d: z.string().nullable(),
  low_365d: z.string().nullable(),
  disclaimer: z.string().optional(),
});

export const AssetClassSchema = z.enum(["GOLD", "STOCK", "PROPERTY", "BUSINESS"]);

export const EntryUnitSchema = z.enum(["TOLA", "GRAM", "TEN_GRAM", "UNIT"]);

export const HoldingRecordSchema = z.object({
  id: z.string(),
  asset_class: AssetClassSchema,
  entered_quantity: z.string(),
  entered_unit: EntryUnitSchema,
  entered_price_pkr: z.string(),
  purchase_date: z.string(),
  quantity_grams: z.string(),
  quantity_tola: z.string(),
  buy_price_per_gram: z.string(),
  total_invested: z.string(),
  created_at: z.string(),
});

export const HoldingCreateRequestSchema = z.object({
  asset_class: AssetClassSchema.default("GOLD"),
  quantity: z
    .string()
    .trim()
    .min(1, "Quantity is required")
    .regex(/^\d+(\.\d+)?$/, "Quantity must be a positive number")
    .refine((val) => !/^0+(\.0+)?$/.test(val), "Quantity must be greater than 0"),
  unit: EntryUnitSchema,
  buy_price_pkr: z
    .string()
    .trim()
    .min(1, "Buy price is required")
    .regex(/^\d+(\.\d+)?$/, "Buy price must be a positive number")
    .refine((val) => !/^0+(\.0+)?$/.test(val), "Buy price must be greater than 0"),
  purchase_date: z
    .string()
    .trim()
    .regex(/^\d{4}-\d{2}-\d{2}$/, "Purchase date is required"),
});

export const HoldingCreateResponseSchema = z.object({
  holding: HoldingRecordSchema,
  warnings: z.array(z.enum(["PRICE_DEVIATION"])),
});

export const HoldingValuationSchema = z.object({
  id: z.string(),
  asset_class: AssetClassSchema,
  entered_quantity: z.string(),
  entered_unit: EntryUnitSchema,
  entered_price_pkr: z.string(),
  purchase_date: z.string(),
  quantity_grams: z.string(),
  quantity_tola: z.string(),
  buy_price_per_gram: z.string(),
  total_invested: z.string(),
  current_value: z.string(),
  unrealised_pl: z.string(),
  unrealised_return_pct: z.string().nullable(),
  portfolio_weight_pct: z.string().nullable(),
});

export const AllocationEntrySchema = z.object({
  asset_class: AssetClassSchema,
  current_value: z.string(),
  weight_pct: z.string().nullable(),
});

export const PriceMetaSchema = z.object({
  pkr_per_gram: z.string(),
  fetched_at: z.string(),
  source: PriceOriginSchema,
  is_stale: z.boolean(),
});

export const PortfolioSummaryResponseSchema = z.object({
  total_invested: z.string(),
  current_value: z.string(),
  net_pl: z.string(),
  net_pl_pct: z.string().nullable(),
  total_grams: z.string(),
  total_tola: z.string(),
  holdings_count: z.number().int(),
  holdings: z.array(HoldingValuationSchema),
  allocation: z.array(AllocationEntrySchema),
  price_meta: PriceMetaSchema.nullable(),
  disclaimer: z.string().optional(),
});

export const EmptyResponseSchema = z.void().or(z.undefined()).or(z.null());

export const HistoryRangeSchema = z.enum(["1M", "3M", "6M", "1Y", "ALL"]);

export const GoldHistoryPointSchema = z.object({
  date: z.string(),
  pkr_per_tola: z.string(),
  pkr_per_10g: z.string(),
});

export const GoldHistoryResponseSchema = z.object({
  range: HistoryRangeSchema,
  start_date: z.string().nullable(),
  end_date: z.string().nullable(),
  count: z.number().int(),
  points: z.array(GoldHistoryPointSchema),
  disclaimer: z.string().optional(),
});

export const MessageSenderSchema = z.enum(["USER", "ASSISTANT"]);

export const CitedSourceSchema = z.object({
  chunk_id: z.string(),
  source_title: z.string(),
  standard_reference: z.string(),
  section: z.string(),
  snippet: z.string(),
  similarity: z.string(),
  review_status: z.string(),
  shariah_certified: z.boolean(),
});

export const MessageResponseSchema = z.object({
  message_id: z.string().uuid(),
  sender: MessageSenderSchema,
  content: z.string(),
  cited_sources: z.array(CitedSourceSchema),
  guard_flags: z.array(z.string()),
  llm_model: z.string().nullable(),
  latency_ms: z.number().int().nullable(),
  created_at: z.string(),
});

export const SessionResponseSchema = z.object({
  session_id: z.string().uuid(),
  title: z.string().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
});

export const SessionListResponseSchema = z.object({
  items: z.array(SessionResponseSchema),
  total: z.number().int(),
  limit: z.number().int(),
  offset: z.number().int(),
});

export const MessageListResponseSchema = z.object({
  session_id: z.string().uuid(),
  items: z.array(MessageResponseSchema),
  total: z.number().int(),
});

export const SessionCreateRequestSchema = z.object({
  title: z.string().max(120).nullable().optional(),
});

export const ChatMessageRequestSchema = z.object({
  session_id: z.string().uuid(),
  query: z.string().trim().min(1, "Question cannot be empty"),
  asset_filter: AssetClassSchema.nullable().optional(),
});

export const ChatMessageResponseSchema = z.object({
  message_id: z.string().uuid(),
  session_id: z.string().uuid(),
  response: z.string(),
  cited_sources: z.array(CitedSourceSchema),
  guard_flags: z.array(z.string()),
  llm_model: z.string().nullable(),
  latency_ms: z.number().int(),
  grounded: z.boolean(),
  refused: z.boolean(),
  degraded: z.boolean(),
  disclaimer: z.string(),
});

export const AuditStatusSchema = z.enum(["PENDING", "VERIFIED_COMPLIANT", "NEEDS_REFINEMENT"]);

export const ReviewStatusSchema = z.enum(["DRAFT", "REVIEWED", "APPROVED"]);

export const KnowledgeBaseSourceSchema = z.object({
  id: z.string(),
  title: z.string(),
  source_type: z.string(),
  standard_reference: z.string().nullable(),
  review_status: ReviewStatusSchema,
  shariah_certified: z.boolean(),
  chunk_count: z.number().int(),
  created_at: z.string(),
  updated_at: z.string(),
});

export const KnowledgeBaseSourceDetailSchema = KnowledgeBaseSourceSchema.extend({
  content_summary: z.string().nullable(),
  metadata: z.record(z.unknown()),
});

export const KnowledgeBaseListResponseSchema = z.object({
  items: z.array(KnowledgeBaseSourceSchema),
  total: z.number().int(),
  limit: z.number().int(),
  offset: z.number().int(),
});

export const UpdateReviewStatusRequestSchema = z.object({
  review_status: ReviewStatusSchema,
  shariah_certified: z.boolean(),
});

export const AuditMessageRecordSchema = z.object({
  message_id: z.string().uuid(),
  session_id: z.string().uuid(),
  sender: MessageSenderSchema,
  content: z.string(),
  audit_status: AuditStatusSchema,
  reviewer_notes: z.string().nullable(),
  cited_sources: z.array(CitedSourceSchema),
  guard_flags: z.array(z.string()),
  created_at: z.string(),
  user_email: z.string().nullable(),
});

export const AuditMessagesListResponseSchema = z.object({
  items: z.array(AuditMessageRecordSchema),
  total: z.number().int(),
  limit: z.number().int(),
  offset: z.number().int(),
});

export const UpdateAuditStatusRequestSchema = z.object({
  audit_status: AuditStatusSchema,
  reviewer_notes: z.string().nullable().optional(),
});

export const SystemMetricsSchema = z.object({
  total_users: z.number().int(),
  active_sessions: z.number().int(),
  total_messages: z.number().int(),
  pending_audits: z.number().int(),
  knowledge_sources: z.number().int(),
  draft_sources: z.number().int(),
});

export const ComponentHealthSchema = z.object({
  name: z.string(),
  status: z.enum(["ok", "failed"]),
  last_checked: z.string(),
  details: z.record(z.unknown()).optional(),
});

export const SystemHealthResponseSchema = z.object({
  overall_status: z.enum(["ok", "degraded", "down"]),
  components: z.array(ComponentHealthSchema),
  metrics: SystemMetricsSchema,
});