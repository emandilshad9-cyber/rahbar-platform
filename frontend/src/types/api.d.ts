/**
 * Auto-generated API types from OpenAPI spec.
 * Run `npm run gen:types` to regenerate.
 * 
 * Generated from: http://localhost:8000/openapi.json
 * Generated at: 2026-11-30T14:44:50.936Z
 */

export interface AuthSyncResponse {
  user_id: string;
  email: string | null;
  role: UserRole;
  has_profile: boolean;
}

export interface FinancialProfileResponse {
  id: string;
  user_id: string;
  monthly_income: string;
  monthly_expenses: string;
  dependents: number;
  existing_savings: string;
  risk_tolerance: RiskTolerance;
  horizon: Horizon;
  updated_at: string;
}

export interface FinancialProfileUpsertRequest {
  monthly_income: number | string;
  monthly_expenses: number | string;
  dependents: number;
  existing_savings: number | string;
  risk_tolerance: RiskTolerance;
  horizon: Horizon;
}

export interface HTTPValidationError {
  detail?: ValidationError[];
}

export interface HealthResponse {
  status: "ok";
}

export type Horizon = "SHORT_TERM" | "MEDIUM_TERM" | "LONG_TERM";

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

export type ErrorCode =
  | "VALIDATION_ERROR"
  | "UNAUTHENTICATED"
  | "FORBIDDEN"
  | "NOT_FOUND"
  | "METHOD_NOT_ALLOWED"
  | "PAYLOAD_TOO_LARGE"
  | "PROFILE_REQUIRED"
  | "RATE_LIMITED"
  | "INTERNAL_ERROR"
  | "PRICE_UNAVAILABLE"
  | "SERVICE_UNAVAILABLE";

export interface ErrorDetail {
  field: string;
  issue: string;
}

export interface ErrorBody {
  code: ErrorCode;
  message: string;
  request_id: string;
  details: ErrorDetail[];
}
