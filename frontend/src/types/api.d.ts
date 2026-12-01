/**
 * API types for Rahbar backend.
 * Based on backend schemas at backend/app/schemas/
 */

// ============================================================================
// Enums
// ============================================================================

export type UserRole = "USER" | "ADMIN";

export type RiskTolerance = "CONSERVATIVE" | "MODERATE" | "GROWTH";

export type Horizon = "SHORT_TERM" | "MEDIUM_TERM" | "LONG_TERM";

export type AssetClass = "GOLD" | "STOCK" | "PROPERTY" | "BUSINESS";

export type EntryUnit = "TOLA" | "GRAM" | "TEN_GRAM" | "UNIT";

export type PriceSource = "SEED" | "LIVE_API" | "MANUAL";

export type MessageSender = "USER" | "AI";

export type AuditStatus = "PENDING" | "VERIFIED_COMPLIANT" | "NEEDS_REFINEMENT";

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

// ============================================================================
// Health Check Responses
// ============================================================================

export interface HealthResponse {
  status: "ok";
}

export interface ReadinessResponse {
  status: "ok";
  checks: Record<string, string>;
}

// ============================================================================
// Auth Responses
// ============================================================================

export interface AuthSyncResponse {
  user_id: string;
  email: string | null;
  role: UserRole;
  has_profile: boolean;
}

// ============================================================================
// Error Responses
// ============================================================================

export interface ErrorDetail {
  field: string;
  issue: string;
}

export interface ErrorBody {
  code: ErrorCode;
  message: string;
  request_id: string;
  details?: ErrorDetail[];
}

export interface ErrorResponse {
  error: ErrorBody;
}

// ============================================================================
// API Paths
// ============================================================================

export interface ApiPaths {
  "/health": {
    get: {
      response: HealthResponse;
    };
  };
  "/health/ready": {
    get: {
      response: ReadinessResponse;
    };
  };
  "/auth/sync": {
    post: {
      response: AuthSyncResponse;
    };
  };
}