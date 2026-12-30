import { z } from "zod";

export const SourceTypeSchema = z.enum(["SHARIAH_KB", "POLICY_DOC", "CSV_DATASET", "OTHER"]);

export const IngestionModeSchema = z.enum(["REPLACE", "MERGE"]);

export const DocumentStatusSchema = z.enum(["STAGED", "ACTIVE", "SUPERSEDED", "ROLLED_BACK", "FAILED"]);

export const IngestionActionSchema = z.enum([
  "STAGE",
  "VALIDATE",
  "COMMIT_REPLACE",
  "COMMIT_MERGE",
  "ROLLBACK",
  "DELETE_STAGED",
]);

export const IngestionLogStatusSchema = z.enum(["SUCCESS", "ERROR"]);

export const PreviewStatsSchema = z.object({
  char_count: z.number().int(),
  chunk_count: z.number().int().nullable(),
  row_count: z.number().int().nullable(),
  columns: z.array(z.string()).nullable(),
  sample_rows: z.array(z.record(z.unknown())).nullable(),
  is_duplicate: z.boolean(),
  duplicate_of_id: z.string().uuid().nullable(),
});

export const StageDocumentResponseSchema = z.object({
  id: z.string().uuid(),
  title: z.string(),
  source_type: SourceTypeSchema,
  filename: z.string(),
  content_type: z.string(),
  file_hash: z.string(),
  status: DocumentStatusSchema,
  preview_stats: PreviewStatsSchema,
  created_at: z.string(),
});

export const CommitResponseSchema = z.object({
  id: z.string().uuid(),
  title: z.string(),
  source_type: SourceTypeSchema,
  status: DocumentStatusSchema,
  ingestion_mode: IngestionModeSchema,
  version_number: z.number().int(),
  is_active: z.boolean(),
  chunk_count: z.number().int().nullable(),
  row_count: z.number().int().nullable(),
  activated_at: z.string().nullable(),
  superseded_document_ids: z.array(z.string().uuid()),
});

export const RollbackResponseSchema = z.object({
  id: z.string().uuid(),
  title: z.string(),
  source_type: SourceTypeSchema,
  status: DocumentStatusSchema,
  version_number: z.number().int(),
  is_active: z.boolean(),
  reactivated_from_status: DocumentStatusSchema,
  superseded_document_ids: z.array(z.string().uuid()),
});

export const DocumentSummarySchema = z.object({
  id: z.string().uuid(),
  title: z.string(),
  source_type: SourceTypeSchema,
  filename: z.string(),
  status: DocumentStatusSchema,
  version_number: z.number().int(),
  is_active: z.boolean(),
  chunk_count: z.number().int().nullable(),
  row_count: z.number().int().nullable(),
  created_at: z.string(),
  activated_at: z.string().nullable(),
});

export const DocumentListResponseSchema = z.object({
  documents: z.array(DocumentSummarySchema),
  total: z.number().int(),
  page: z.number().int(),
  page_size: z.number().int(),
});

export const VersionHistoryItemSchema = z.object({
  id: z.string().uuid(),
  version_number: z.number().int(),
  status: DocumentStatusSchema,
  is_active: z.boolean(),
  ingestion_mode: IngestionModeSchema.nullable(),
  created_at: z.string(),
  activated_at: z.string().nullable(),
});

export const DocumentDetailResponseSchema = z.object({
  id: z.string().uuid(),
  title: z.string(),
  source_type: SourceTypeSchema,
  filename: z.string(),
  content_type: z.string(),
  file_hash: z.string(),
  ingestion_mode: IngestionModeSchema.nullable(),
  version_number: z.number().int(),
  is_active: z.boolean(),
  status: DocumentStatusSchema,
  chunk_count: z.number().int().nullable(),
  row_count: z.number().int().nullable(),
  metadata_json: z.record(z.unknown()).nullable(),
  uploaded_by: z.string().uuid().nullable(),
  created_at: z.string(),
  activated_at: z.string().nullable(),
  version_history: z.array(VersionHistoryItemSchema),
});

export const IngestionLogResponseSchema = z.object({
  id: z.string().uuid(),
  document_id: z.string().uuid().nullable(),
  action: IngestionActionSchema,
  actor_user_id: z.string().uuid().nullable(),
  status: IngestionLogStatusSchema,
  summary_json: z.record(z.unknown()).nullable(),
  error_message: z.string().nullable(),
  created_at: z.string(),
});

export const IngestionLogListResponseSchema = z.object({
  logs: z.array(IngestionLogResponseSchema),
  total: z.number().int(),
  page: z.number().int(),
  page_size: z.number().int(),
});

export const DeleteStagedResponseSchema = z.object({
  id: z.string().uuid(),
  deleted: z.boolean(),
  message: z.string(),
});
