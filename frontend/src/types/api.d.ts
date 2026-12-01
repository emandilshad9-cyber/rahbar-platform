/**
 * Auto-generated API types from OpenAPI spec.
 * Run `npm run gen:types` to regenerate.
 * 
 * Generated from: http://localhost:8000/openapi.json
 * Generated at: 2026-11-30T19:00:02.880Z
 */

/* eslint-disable @typescript-eslint/no-empty-object-type */

export interface AllocationEntry {
  asset_class: AssetClass;
  current_value: string;
  weight_pct: string | null;
}

export type AssetClass = "GOLD" | "STOCK" | "PROPERTY" | "BUSINESS";

export interface AuthSyncResponse {
  user_id: string;
  email: string | null;
  role: UserRole;
  has_profile: boolean;
}

export type EntryUnit = "TOLA" | "GRAM" | "TEN_GRAM" | "UNIT";

export interface GoldCurrentResponse {
  pkr_per_tola: string;
  pkr_per_10g: string;
  pkr_per_gram: string;
  usd_per_oz: string | null;
  usd_pkr: string | null;
  price_date: string;
  fetched_at: string;
  source: PriceOrigin;
  is_stale: boolean;
  changes: PriceChange[];
  high_365d: string | null;
  low_365d: string | null;
  disclaimer?: string;
}

export interface GoldHistoryPoint {
  date: string;
  pkr_per_tola: string;
  pkr_per_10g: string;
}

export interface GoldHistoryResponse {
  range: HistoryRange;
  start_date: string | null;
  end_date: string | null;
  count: number;
  points: GoldHistoryPoint[];
  disclaimer?: string;
}

export interface HTTPValidationError {
  detail?: ValidationError[];
}

export interface HealthResponse {
  status: "ok";
}

export type HistoryRange = "1M" | "3M" | "6M" | "1Y" | "ALL";

export interface HoldingCreateRequest {
  asset_class?: AssetClass;
  quantity: number | string;
  unit: EntryUnit;
  buy_price_pkr: number | string;
  purchase_date: string;
}

export interface HoldingCreateResponse {
  holding: HoldingRecord;
  warnings: HoldingWarning[];
}

export interface HoldingRecord {
  id: string;
  asset_class: AssetClass;
  entered_quantity: string;
  entered_unit: EntryUnit;
  entered_price_pkr: string;
  purchase_date: string;
  quantity_grams: string;
  quantity_tola: string;
  buy_price_per_gram: string;
  total_invested: string;
  created_at: string;
}

export interface HoldingValuation {
  id: string;
  asset_class: AssetClass;
  entered_quantity: string;
  entered_unit: EntryUnit;
  entered_price_pkr: string;
  purchase_date: string;
  quantity_grams: string;
  quantity_tola: string;
  buy_price_per_gram: string;
  total_invested: string;
  current_value: string;
  unrealised_pl: string;
  unrealised_return_pct: string | null;
  portfolio_weight_pct: string | null;
}

export type HoldingWarning = "PRICE_DEVIATION";

export interface HoldingsPage {
  items: HoldingValuation[];
  total: number;
  limit: number;
  offset: number;
}

export type Horizon = "SHORT_TERM" | "MEDIUM_TERM" | "LONG_TERM";

export interface PortfolioSummaryResponse {
  total_invested: string;
  current_value: string;
  net_pl: string;
  net_pl_pct: string | null;
  total_grams: string;
  total_tola: string;
  holdings_count: number;
  holdings: HoldingValuation[];
  allocation: AllocationEntry[];
  price_meta: PriceMeta | null;
  disclaimer?: string;
}

export interface PriceChange {
  window: string;
  available: boolean;
  reason: string | null;
  from_date: string | null;
  from_price: string | null;
  to_price: string | null;
  change_pct: string | null;
}

export interface PriceMeta {
  pkr_per_gram: string;
  fetched_at: string;
  source: PriceOrigin;
  is_stale: boolean;
}

export type PriceOrigin = "LIVE_API" | "CACHE" | "HISTORY_FALLBACK";

export interface ProfileRequest {
  monthly_income: number | string;
  monthly_expenses: number | string;
  dependents: number;
  existing_savings: number | string;
  risk_tolerance: RiskTolerance;
  horizon: Horizon;
}

export interface ProfileResponse {
  monthly_income: string;
  monthly_expenses: string;
  dependents: number;
  existing_savings: string;
  risk_tolerance: RiskTolerance;
  horizon: Horizon;
  investable_surplus: string;
  recommended_emergency_reserve: string;
  emergency_ratio: string | null;
  liquidity_priority: boolean;
  updated_at: string;
}

export interface ReadinessResponse {
  status: "ok";
  checks: Record<string, string>;
}

export type RiskTolerance = "CONSERVATIVE" | "MODERATE" | "GROWTH";

export type UserRole = "USER" | "ADMIN";

export interface ValidationError {
  loc: string | number[];
  msg: string;
  type: string;
  input?: unknown;
  ctx?: Record<string, unknown>;
}


export type MessageSender = "USER" | "ASSISTANT";

export interface CitedSource {
  chunk_id: string;
  source_title: string;
  standard_reference: string;
  section: string;
  snippet: string;
  similarity: string;
  review_status: string;
  shariah_certified: boolean;
}

export interface MessageResponse {
  message_id: string;
  sender: MessageSender;
  content: string;
  cited_sources: CitedSource[];
  guard_flags: string[];
  llm_model: string | null;
  latency_ms: number | null;
  created_at: string;
}

export interface SessionResponse {
  session_id: string;
  title: string | null;
  created_at: string;
  updated_at: string;
}

export interface SessionListResponse {
  items: SessionResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface MessageListResponse {
  session_id: string;
  items: MessageResponse[];
  total: number;
}

export interface SessionCreateRequest {
  title?: string | null;
}

export interface ChatMessageRequest {
  session_id: string;
  query: string;
  asset_filter?: AssetClass | null;
}

export interface ChatMessageResponse {
  message_id: string;
  session_id: string;
  response: string;
  cited_sources: CitedSource[];
  guard_flags: string[];
  llm_model: string | null;
  latency_ms: number;
  grounded: boolean;
  refused: boolean;
  degraded: boolean;
  disclaimer: string;
}

export type AuditStatus = "PENDING" | "VERIFIED_COMPLIANT" | "NEEDS_REFINEMENT";

export type ReviewStatus = "DRAFT" | "REVIEWED" | "APPROVED";

export interface KnowledgeBaseSource {
  id: string;
  title: string;
  source_type: string;
  standard_reference: string | null;
  review_status: ReviewStatus;
  shariah_certified: boolean;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeBaseSourceDetail extends KnowledgeBaseSource {
  content_summary: string | null;
  metadata: Record<string, unknown>;
}

export interface KnowledgeBaseListResponse {
  items: KnowledgeBaseSource[];
  total: number;
  limit: number;
  offset: number;
}

export interface UpdateReviewStatusRequest {
  review_status: ReviewStatus;
  shariah_certified: boolean;
}

export interface AuditMessageRecord {
  message_id: string;
  session_id: string;
  sender: MessageSender;
  content: string;
  audit_status: AuditStatus;
  reviewer_notes: string | null;
  cited_sources: CitedSource[];
  guard_flags: string[];
  created_at: string;
  user_email: string | null;
}

export interface AuditMessagesListResponse {
  items: AuditMessageRecord[];
  total: number;
  limit: number;
  offset: number;
}

export interface UpdateAuditStatusRequest {
  audit_status: AuditStatus;
  reviewer_notes?: string | null;
}

export interface SystemMetrics {
  total_users: number;
  active_sessions: number;
  total_messages: number;
  pending_audits: number;
  knowledge_sources: number;
  draft_sources: number;
}

export interface ComponentHealth {
  name: string;
  status: "ok" | "failed";
  last_checked: string;
  details?: Record<string, unknown>;
}

export interface SystemHealthResponse {
  overall_status: "ok" | "degraded" | "down";
  components: ComponentHealth[];
  metrics: SystemMetrics;
}