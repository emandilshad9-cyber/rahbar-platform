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
