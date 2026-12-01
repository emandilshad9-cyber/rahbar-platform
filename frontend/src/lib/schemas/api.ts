/**
 * Zod schemas for API response validation.
 * All API responses are validated through these schemas.
 */

import { z } from "zod";

// ============================================================================
// Enum Schemas
// ============================================================================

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

// ============================================================================
// Health Check Schemas
// ============================================================================

export const HealthResponseSchema = z.object({
  status: z.literal("ok"),
});

export const ReadinessResponseSchema = z.object({
  status: z.literal("ok"),
  checks: z.record(z.string(), z.string()),
});

// ============================================================================
// Auth Schemas
// ============================================================================

export const AuthSyncResponseSchema = z.object({
  user_id: z.string().uuid(),
  email: z.string().email().nullable(),
  role: UserRoleSchema,
  has_profile: z.boolean(),
});

// ============================================================================
// Error Schemas
// ============================================================================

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

// ============================================================================
// Inferred Types (use api.d.ts types for general use; these are for validation)
// ============================================================================

export type HealthResponseParsed = z.infer<typeof HealthResponseSchema>;
export type ReadinessResponseParsed = z.infer<typeof ReadinessResponseSchema>;
export type AuthSyncResponseParsed = z.infer<typeof AuthSyncResponseSchema>;
export type ErrorResponseParsed = z.infer<typeof ErrorResponseSchema>;
export type ErrorBodyParsed = z.infer<typeof ErrorBodySchema>;

// ============================================================================
// Financial Profile Schemas
// ============================================================================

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
