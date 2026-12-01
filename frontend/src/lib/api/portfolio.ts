import { api } from "@/lib/api-client";
import {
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

export async function deleteHolding(holdingId: string): Promise<PortfolioSummaryResponse> {
  return api.delete(`/portfolio/holdings/${holdingId}`, PortfolioSummaryResponseSchema);
}