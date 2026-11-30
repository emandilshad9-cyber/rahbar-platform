/**
 * Authentication API endpoints.
 */

import { api } from "@/lib/api-client";
import { AuthSyncResponseSchema } from "@/lib/schemas/api";
import type { AuthSyncResponse } from "@/types/api";

/**
 * Sync Firebase user with backend.
 * Creates user if doesn't exist, updates email/name if changed.
 *
 * Requires valid Firebase ID token (handled by api-client).
 */
export async function syncUser(): Promise<AuthSyncResponse> {
  return api.post("/auth/sync", AuthSyncResponseSchema);
}
