import { api } from "@/lib/api-client";
import {
  EmptyResponseSchema,
  HoldingCreateResponseSchema,
  PortfolioSummaryResponseSchema,
} from "@/lib/schemas/api";
import type {
  HoldingCreateRequest,
  HoldingCreateResponse,
  PortfolioSummaryResponse,
} from "@/types/api";

export async function getPortfolioSummary(): Promise<PortfolioSummaryResponse> {
  return api.get("/portfolio", PortfolioSummaryResponseSchema);
}

export async function createHolding(
  payload: HoldingCreateRequest
): Promise<HoldingCreateResponse> {
  return api.post("/portfolio/holdings", HoldingCreateResponseSchema, payload);
}

export async function deleteHolding(holdingId: string): Promise<void> {
  await api.delete(`/portfolio/holdings/${holdingId}`, EmptyResponseSchema);
}