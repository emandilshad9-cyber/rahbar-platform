import { api } from "@/lib/api-client";
import { GoldCurrentResponseSchema } from "@/lib/schemas/api";
import type { GoldCurrentResponse } from "@/types/api";

export async function getCurrentGoldPrice(): Promise<GoldCurrentResponse> {
  return api.get("/market/gold/current", GoldCurrentResponseSchema);
}