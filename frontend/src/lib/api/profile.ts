/**
 * Financial profile API endpoints.
 */

import { api } from "@/lib/api-client";
import { FinancialProfileResponseSchema } from "@/lib/schemas/api";
import type {
  FinancialProfileResponse,
  FinancialProfileUpsertRequest,
} from "@/types/api";

/**
 * Retrieve the authenticated user's financial profile.
 */
export async function getProfile(): Promise<FinancialProfileResponse> {
  return api.get("/profile", FinancialProfileResponseSchema);
}

/**
 * Create or update the authenticated user's financial profile.
 */
export async function saveProfile(
  payload: FinancialProfileUpsertRequest
): Promise<FinancialProfileResponse> {
  return api.post("/profile", FinancialProfileResponseSchema, payload);
}