export type SourceType = "SHARIAH_KB" | "POLICY_DOC" | "CSV_DATASET" | "OTHER";

export type IngestionMode = "REPLACE" | "MERGE";

export type DocumentStatus = "STAGED" | "ACTIVE" | "SUPERSEDED" | "ROLLED_BACK" | "FAILED";

export type IngestionAction =
  | "STAGE"
  | "VALIDATE"
  | "COMMIT_REPLACE"
  | "COMMIT_MERGE"
  | "ROLLBACK"
  | "DELETE_STAGED";

export type IngestionLogStatus = "SUCCESS" | "ERROR";

export interface PreviewStats {
  char_count: number;
  chunk_count: number | null;
  row_count: number | null;
  columns: string[] | null;
  sample_rows: Record<string, unknown>[] | null;
  is_duplicate: boolean;
  duplicate_of_id: string | null;
}

export interface StageDocumentResponse {
  id: string;
  title: string;
  source_type: SourceType;
  filename: string;
  content_type: string;
  file_hash: string;
  status: DocumentStatus;
  preview_stats: PreviewStats;
  created_at: string;
}

export interface CommitResponse {
  id: string;
  title: string;
  source_type: SourceType;
  status: DocumentStatus;
  ingestion_mode: IngestionMode;
  version_number: number;
  is_active: boolean;
  chunk_count: number | null;
  row_count: number | null;
  activated_at: string | null;
  superseded_document_ids: string[];
}

export interface RollbackResponse {
  id: string;
  title: string;
  source_type: SourceType;
  status: DocumentStatus;
  version_number: number;
  is_active: boolean;
  reactivated_from_status: DocumentStatus;
  superseded_document_ids: string[];
}

export interface DocumentSummary {
  id: string;
  title: string;
  source_type: SourceType;
  filename: string;
  status: DocumentStatus;
  version_number: number;
  is_active: boolean;
  chunk_count: number | null;
  row_count: number | null;
  created_at: string;
  activated_at: string | null;
}

export interface DocumentListResponse {
  documents: DocumentSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface VersionHistoryItem {
  id: string;
  version_number: number;
  status: DocumentStatus;
  is_active: boolean;
  ingestion_mode: IngestionMode | null;
  created_at: string;
  activated_at: string | null;
}

export interface DocumentDetailResponse {
  id: string;
  title: string;
  source_type: SourceType;
  filename: string;
  content_type: string;
  file_hash: string;
  ingestion_mode: IngestionMode | null;
  version_number: number;
  is_active: boolean;
  status: DocumentStatus;
  chunk_count: number | null;
  row_count: number | null;
  metadata_json: Record<string, unknown> | null;
  uploaded_by: string | null;
  created_at: string;
  activated_at: string | null;
  version_history: VersionHistoryItem[];
}

export interface IngestionLogResponse {
  id: string;
  document_id: string | null;
  action: IngestionAction;
  actor_user_id: string | null;
  status: IngestionLogStatus;
  summary_json: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
}

export interface IngestionLogListResponse {
  logs: IngestionLogResponse[];
  total: number;
  page: number;
  page_size: number;
}

export interface DeleteStagedResponse {
  id: string;
  deleted: boolean;
  message: string;
}

export interface ListDocumentsParams {
  source_type?: SourceType;
  status?: DocumentStatus;
  page?: number;
  page_size?: number;
}

export interface ListLogsParams {
  document_id?: string;
  page?: number;
  page_size?: number;
}
