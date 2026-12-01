import { api } from "@/lib/api-client";
import {
  ChatMessageRequestSchema,
  ChatMessageResponseSchema,
  MessageListResponseSchema,
  SessionCreateRequestSchema,
  SessionListResponseSchema,
  SessionResponseSchema,
  EmptyResponseSchema,
} from "@/lib/schemas/api";
import type {
  ChatMessageRequest,
  ChatMessageResponse,
  MessageListResponse,
  SessionCreateRequest,
  SessionListResponse,
  SessionResponse,
} from "@/types/api";

export async function createSession(payload: SessionCreateRequest): Promise<SessionResponse> {
  const validated = SessionCreateRequestSchema.parse(payload);
  return api.post("/chat/sessions", SessionResponseSchema, validated);
}

export async function listSessions(
  limit: number = 20,
  offset: number = 0
): Promise<SessionListResponse> {
  return api.get(`/chat/sessions?limit=${limit}&offset=${offset}`, SessionListResponseSchema);
}

export async function listMessages(sessionId: string): Promise<MessageListResponse> {
  return api.get(`/chat/sessions/${sessionId}/messages`, MessageListResponseSchema);
}

export async function deleteSession(sessionId: string): Promise<void> {
  await api.delete(`/chat/sessions/${sessionId}`, EmptyResponseSchema);
}

export async function postMessage(payload: ChatMessageRequest): Promise<ChatMessageResponse> {
  const validated = ChatMessageRequestSchema.parse(payload);
  return api.post("/chat/message", ChatMessageResponseSchema, validated);
}