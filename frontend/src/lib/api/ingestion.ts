import {
  StageDocumentResponseSchema,
  CommitResponseSchema,
  RollbackResponseSchema,
  DocumentListResponseSchema,
  DocumentDetailResponseSchema,
  IngestionLogListResponseSchema,
  DeleteStagedResponseSchema,
} from "@/lib/schemas/ingestion";
import type {
  StageDocumentResponse,
  CommitResponse,
  RollbackResponse,
  DocumentListResponse,
  DocumentDetailResponse,
  IngestionLogListResponse,
  DeleteStagedResponse,
  SourceType,
  IngestionMode,
  ListDocumentsParams,
  ListLogsParams,
} from "@/types/ingestion";
import { ApiError, NetworkError, ValidationError } from "@/lib/api-client";

function getBaseUrl(): string {
  const envUrl = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (!envUrl) {
    throw new Error("NEXT_PUBLIC_API_BASE_URL environment variable is not set");
  }
  return envUrl.replace(/\/+$/, "");
}

async function getAuthToken(): Promise<string | null> {
  const { getIdToken } = await import("@/lib/firebase/auth");
  return getIdToken();
}

export async function stageDocument(
  file: File,
  title: string,
  sourceType: SourceType
): Promise<StageDocumentResponse> {
  const url = getBaseUrl() + "/admin/ingestion/stage";
  const token = await getAuthToken();

  const formData = new FormData();
  formData.append("file", file);
  formData.append("title", title);
  formData.append("source_type", sourceType);

  let response: Response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: token ? { Authorization: "Bearer " + token } : {},
      body: formData,
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Network request failed";
    throw new NetworkError(message);
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({
      error: { code: "INTERNAL_ERROR", message: response.statusText, request_id: "unknown", details: [] },
    }));
    throw new ApiError(response.status, errorData, null);
  }

  const data: unknown = await response.json();
  const result = StageDocumentResponseSchema.safeParse(data);
  if (!result.success) {
    throw new ValidationError(result.error);
  }
  return result.data;
}

export async function listDocuments(params: ListDocumentsParams = {}): Promise<DocumentListResponse> {
  const url = new URL(getBaseUrl() + "/admin/ingestion/documents");
  if (params.source_type) url.searchParams.set("source_type", params.source_type);
  if (params.status) url.searchParams.set("status", params.status);
  if (params.page) url.searchParams.set("page", params.page.toString());
  if (params.page_size) url.searchParams.set("page_size", params.page_size.toString());

  const token = await getAuthToken();

  let response: Response;
  try {
    response = await fetch(url.toString(), {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Network request failed";
    throw new NetworkError(message);
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({
      error: { code: "INTERNAL_ERROR", message: response.statusText, request_id: "unknown", details: [] },
    }));
    throw new ApiError(response.status, errorData, null);
  }

  const data: unknown = await response.json();
  const result = DocumentListResponseSchema.safeParse(data);
  if (!result.success) {
    throw new ValidationError(result.error);
  }
  return result.data;
}

export async function getDocument(documentId: string): Promise<DocumentDetailResponse> {
  const url = getBaseUrl() + "/admin/ingestion/documents/" + documentId;
  const token = await getAuthToken();

  let response: Response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Network request failed";
    throw new NetworkError(message);
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({
      error: { code: "INTERNAL_ERROR", message: response.statusText, request_id: "unknown", details: [] },
    }));
    throw new ApiError(response.status, errorData, null);
  }

  const data: unknown = await response.json();
  const result = DocumentDetailResponseSchema.safeParse(data);
  if (!result.success) {
    throw new ValidationError(result.error);
  }
  return result.data;
}

export async function commitDocument(documentId: string, mode: IngestionMode): Promise<CommitResponse> {
  const url = getBaseUrl() + "/admin/ingestion/documents/" + documentId + "/commit";
  const token = await getAuthToken();

  let response: Response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
      body: JSON.stringify({ mode }),
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Network request failed";
    throw new NetworkError(message);
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({
      error: { code: "INTERNAL_ERROR", message: response.statusText, request_id: "unknown", details: [] },
    }));
    throw new ApiError(response.status, errorData, null);
  }

  const data: unknown = await response.json();
  const result = CommitResponseSchema.safeParse(data);
  if (!result.success) {
    throw new ValidationError(result.error);
  }
  return result.data;
}

export async function rollbackDocument(documentId: string): Promise<RollbackResponse> {
  const url = getBaseUrl() + "/admin/ingestion/documents/" + documentId + "/rollback";
  const token = await getAuthToken();

  let response: Response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
      body: JSON.stringify({}),
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Network request failed";
    throw new NetworkError(message);
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({
      error: { code: "INTERNAL_ERROR", message: response.statusText, request_id: "unknown", details: [] },
    }));
    throw new ApiError(response.status, errorData, null);
  }

  const data: unknown = await response.json();
  const result = RollbackResponseSchema.safeParse(data);
  if (!result.success) {
    throw new ValidationError(result.error);
  }
  return result.data;
}

export async function deleteStagedDocument(documentId: string): Promise<DeleteStagedResponse> {
  const url = getBaseUrl() + "/admin/ingestion/documents/" + documentId;
  const token = await getAuthToken();

  let response: Response;
  try {
    response = await fetch(url, {
      method: "DELETE",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Network request failed";
    throw new NetworkError(message);
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({
      error: { code: "INTERNAL_ERROR", message: response.statusText, request_id: "unknown", details: [] },
    }));
    throw new ApiError(response.status, errorData, null);
  }

  const data: unknown = await response.json();
  const result = DeleteStagedResponseSchema.safeParse(data);
  if (!result.success) {
    throw new ValidationError(result.error);
  }
  return result.data;
}

export async function listLogs(params: ListLogsParams = {}): Promise<IngestionLogListResponse> {
  const url = new URL(getBaseUrl() + "/admin/ingestion/logs");
  if (params.document_id) url.searchParams.set("document_id", params.document_id);
  if (params.page) url.searchParams.set("page", params.page.toString());
  if (params.page_size) url.searchParams.set("page_size", params.page_size.toString());

  const token = await getAuthToken();

  let response: Response;
  try {
    response = await fetch(url.toString(), {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Network request failed";
    throw new NetworkError(message);
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({
      error: { code: "INTERNAL_ERROR", message: response.statusText, request_id: "unknown", details: [] },
    }));
    throw new ApiError(response.status, errorData, null);
  }

  const data: unknown = await response.json();
  const result = IngestionLogListResponseSchema.safeParse(data);
  if (!result.success) {
    throw new ValidationError(result.error);
  }
  return result.data;
}