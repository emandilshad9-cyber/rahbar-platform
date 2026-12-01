import { api } from "@/lib/api-client";
import { GoldCurrentResponseSchema, GoldHistoryResponseSchema } from "@/lib/schemas/api";
import type { GoldCurrentResponse, GoldHistoryResponse, HistoryRange } from "@/types/api";

export async function getCurrentGoldPrice(): Promise<GoldCurrentResponse> {
  return api.get("/market/gold/current", GoldCurrentResponseSchema);
}

export async function getGoldHistory(range: HistoryRange): Promise<GoldHistoryResponse> {
  return api.get(`/market/gold/history?range=${range}`, GoldHistoryResponseSchema);
}