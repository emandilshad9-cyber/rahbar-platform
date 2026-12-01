/**
 * Financial profile API endpoints.
 */

import { api } from "@/lib/api-client";
import { FinancialProfileResponseSchema } from "@/lib/schemas/api";
import type {
  ProfileResponse,
  ProfileRequest,
} from "@/types/api";

/**
 * Retrieve the authenticated user's financial profile.
 */
export async function getProfile(): Promise<ProfileResponse> {
  return api.get("/profile", FinancialProfileResponseSchema);
}

/**
 * Create or update the authenticated user's financial profile.
 */
export async function saveProfile(
  payload: ProfileRequest
): Promise<ProfileResponse> {
  return api.put("/profile", FinancialProfileResponseSchema, payload);
}


