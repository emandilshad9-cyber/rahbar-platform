import { api } from "@/lib/api-client";
import {
  KnowledgeBaseListResponseSchema,
  KnowledgeBaseSourceDetailSchema,
  UpdateReviewStatusRequestSchema,
  AuditMessagesListResponseSchema,
  UpdateAuditStatusRequestSchema,
  SystemHealthResponseSchema,
  EmptyResponseSchema,
} from "@/lib/schemas/api";
import type {
  KnowledgeBaseListResponse,
  KnowledgeBaseSourceDetail,
  UpdateReviewStatusRequest,
  AuditMessagesListResponse,
  UpdateAuditStatusRequest,
  SystemHealthResponse,
} from "@/types/api";

export async function getKnowledgeBaseSources(
  limit = 20,
  offset = 0
): Promise<KnowledgeBaseListResponse> {
  return api.get(
    `/admin/knowledge-base?limit=${limit}&offset=${offset}`,
    KnowledgeBaseListResponseSchema
  );
}

export async function getKnowledgeBaseSource(id: string): Promise<KnowledgeBaseSourceDetail> {
  return api.get(`/admin/knowledge-base/${id}`, KnowledgeBaseSourceDetailSchema);
}

export async function updateKnowledgeBaseReviewStatus(
  id: string,
  payload: UpdateReviewStatusRequest
): Promise<KnowledgeBaseSourceDetail> {
  UpdateReviewStatusRequestSchema.parse(payload);
  return api.patch(`/admin/knowledge-base/${id}/review`, KnowledgeBaseSourceDetailSchema, payload);
}

export async function deleteKnowledgeBaseSource(id: string): Promise<void> {
  await api.delete(`/admin/knowledge-base/${id}`, EmptyResponseSchema);
}

export async function getAuditMessages(
  limit = 20,
  offset = 0,
  status?: string
): Promise<AuditMessagesListResponse> {
  const params = new URLSearchParams({
    limit: limit.toString(),
    offset: offset.toString(),
  });
  if (status) {
    params.append("status", status);
  }
  return api.get(`/admin/audit/messages?${params.toString()}`, AuditMessagesListResponseSchema);
}

export async function updateAuditMessageStatus(
  messageId: string,
  payload: UpdateAuditStatusRequest
): Promise<void> {
  UpdateAuditStatusRequestSchema.parse(payload);
  await api.patch(`/admin/audit/messages/${messageId}`, EmptyResponseSchema, payload);
}

export async function getSystemHealth(): Promise<SystemHealthResponse> {
  return api.get("/admin/system/health", SystemHealthResponseSchema);
}
