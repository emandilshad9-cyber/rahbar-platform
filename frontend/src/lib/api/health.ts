/**
 * Health check API endpoints.
 */

import { api } from "@/lib/api-client";
import {
  HealthResponseSchema,
  ReadinessResponseSchema,
} from "@/lib/schemas/api";
import type { HealthResponse, ReadinessResponse } from "@/types/api";

/**
 * Check basic API health.
 * Public endpoint, no authentication required.
 */
export async function getHealth(): Promise<HealthResponse> {
  return api.get("/health", HealthResponseSchema, { skipAuth: true });
}

/**
 * Check API readiness with component checks.
 * Public endpoint, no authentication required.
 */
export async function getReadiness(): Promise<ReadinessResponse> {
  return api.get("/health/ready", ReadinessResponseSchema, { skipAuth: true });
}
