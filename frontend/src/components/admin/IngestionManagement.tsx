'use client';

import { useCallback, useEffect, useState, useRef } from 'react';
import {
  stageDocument,
  listDocuments,
  commitDocument,
  rollbackDocument,
  deleteStagedDocument,
  listLogs,
} from '@/lib/api/ingestion';
import type {
  DocumentSummary,
  IngestionLogResponse,
  SourceType,
  DocumentStatus,
  IngestionMode,
} from '@/types/ingestion';

const SOURCE_TYPES: SourceType[] = ['SHARIAH_KB', 'POLICY_DOC', 'CSV_DATASET', 'OTHER'];
const ACCEPTED_EXTENSIONS = '.txt,.md,.pdf,.docx,.csv';

const statusColors: Record<DocumentStatus, string> = {
  STAGED: 'bg-yellow-100 text-yellow-800',
  ACTIVE: 'bg-green-100 text-green-800',
  SUPERSEDED: 'bg-gray-100 text-gray-800',
  ROLLED_BACK: 'bg-orange-100 text-orange-800',
  FAILED: 'bg-red-100 text-red-800',
};

const actionColors: Record<string, string> = {
  STAGE: 'text-blue-600',
  VALIDATE: 'text-purple-600',
  COMMIT_REPLACE: 'text-green-600',
  COMMIT_MERGE: 'text-green-600',
  ROLLBACK: 'text-orange-600',
  DELETE_STAGED: 'text-red-600',
};

export function IngestionManagement() {
  const [activeSection, setActiveSection] = useState<'upload' | 'documents' | 'logs'>('documents');

  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [sourceType, setSourceType] = useState<SourceType>('SHARIAH_KB');
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [docsTotal, setDocsTotal] = useState(0);
  const [docsPage, setDocsPage] = useState(1);
  const [docsPageSize] = useState(10);
  const [docsLoading, setDocsLoading] = useState(false);
  const [docsError, setDocsError] = useState<string | null>(null);
  const [actionInProgress, setActionInProgress] = useState<string | null>(null);

  const [logs, setLogs] = useState<IngestionLogResponse[]>([]);
  const [logsTotal, setLogsTotal] = useState(0);
  const [logsPage, setLogsPage] = useState(1);
  const [logsPageSize] = useState(20);
  const [logsLoading, setLogsLoading] = useState(false);
  const [logsError, setLogsError] = useState<string | null>(null);
  const [logsFilterDocId, setLogsFilterDocId] = useState('');

  const loadDocuments = useCallback(async () => {
    setDocsLoading(true);
    setDocsError(null);
    try {
      const data = await listDocuments({ page: docsPage, page_size: docsPageSize });
      setDocuments(data.documents);
      setDocsTotal(data.total);
    } catch (err) {
      setDocsError(err instanceof Error ? err.message : 'Failed to load documents');
    } finally {
      setDocsLoading(false);
    }
  }, [docsPage, docsPageSize]);

  const loadLogs = useCallback(async () => {
    setLogsLoading(true);
    setLogsError(null);
    try {
      const data = await listLogs({
        page: logsPage,
        page_size: logsPageSize,
        document_id: logsFilterDocId || undefined,
      });
      setLogs(data.logs);
      setLogsTotal(data.total);
    } catch (err) {
      setLogsError(err instanceof Error ? err.message : 'Failed to load logs');
    } finally {
      setLogsLoading(false);
    }
  }, [logsPage, logsPageSize, logsFilterDocId]);

  useEffect(() => {
    if (activeSection === 'documents') {
      void loadDocuments();
    }
  }, [activeSection, loadDocuments]);

  useEffect(() => {
    if (activeSection === 'logs') {
      void loadLogs();
    }
  }, [activeSection, loadLogs]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selectedFile = e.target.files?.[0];
    if (selectedFile) {
      setFile(selectedFile);
      if (!title) {
        setTitle(selectedFile.name.replace(/\.[^/.]+$/, ''));
      }
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !title.trim()) return;

    setUploading(true);
    setUploadError(null);
    setUploadSuccess(null);

    try {
      const result = await stageDocument(file, title.trim(), sourceType);
      setUploadSuccess(
        result.preview_stats.is_duplicate
          ? 'Document staged (duplicate detected). Review before committing.'
          : 'Document staged successfully. ' + result.preview_stats.char_count + ' characters, ' +
            (result.preview_stats.chunk_count ?? 0) + ' chunks.'
      );
      setFile(null);
      setTitle('');
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
      void loadDocuments();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : 'Failed to stage document');
    } finally {
      setUploading(false);
    }
  };

  const handleCommit = async (docId: string, mode: IngestionMode) => {
    if (mode === 'REPLACE') {
      const confirmed = window.confirm(
        'REPLACE will supersede all active documents of the same source type. Continue?'
      );
      if (!confirmed) return;
    }

    setActionInProgress(docId);
    try {
      await commitDocument(docId, mode);
      void loadDocuments();
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to commit document');
    } finally {
      setActionInProgress(null);
    }
  };

  const handleRollback = async (docId: string) => {
    setActionInProgress(docId);
    try {
      await rollbackDocument(docId);
      void loadDocuments();
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to rollback document');
    } finally {
      setActionInProgress(null);
    }
  };

  const handleDelete = async (docId: string, docTitle: string) => {
    const confirmed = window.confirm('Delete staged document "' + docTitle + '"? This cannot be undone.');
    if (!confirmed) return;

    setActionInProgress(docId);
    try {
      await deleteStagedDocument(docId);
      void loadDocuments();
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to delete document');
    } finally {
      setActionInProgress(null);
    }
  };

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleString('en-PK', {
      timeZone: 'Asia/Karachi',
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const getLogIdentifier = (log: IngestionLogResponse): string => {
    if (log.summary_json) {
      const summary = log.summary_json as Record<string, unknown>;
      const title = summary.title as string | undefined;
      const docId = summary.document_id as string | undefined;
      if (title) return title;
      if (docId) return docId.slice(0, 8) + '...';
    }
    if (log.document_id) {
      return log.document_id.slice(0, 8) + '...';
    }
    return 'Deleted';
  };

  const totalDocsPages = Math.ceil(docsTotal / docsPageSize);
  const totalLogsPages = Math.ceil(logsTotal / logsPageSize);

  return (
    <div className="space-y-4">
      <div className="flex gap-2 border-b border-gray-200 pb-2">
        <button
          onClick={() => setActiveSection('documents')}
          className={'px-3 py-1.5 text-sm font-medium rounded-md ' +
            (activeSection === 'documents' ? 'bg-blue-100 text-blue-700' : 'text-gray-600 hover:bg-gray-100')}
          type="button"
        >
          Documents
        </button>
        <button
          onClick={() => setActiveSection('upload')}
          className={'px-3 py-1.5 text-sm font-medium rounded-md ' +
            (activeSection === 'upload' ? 'bg-blue-100 text-blue-700' : 'text-gray-600 hover:bg-gray-100')}
          type="button"
        >
          Upload
        </button>
        <button
          onClick={() => setActiveSection('logs')}
          className={'px-3 py-1.5 text-sm font-medium rounded-md ' +
            (activeSection === 'logs' ? 'bg-blue-100 text-blue-700' : 'text-gray-600 hover:bg-gray-100')}
          type="button"
        >
          Audit Logs
        </button>
      </div>

      {activeSection === 'upload' && (
        <div className="rounded-lg border border-gray-200 bg-white p-6">
          <h3 className="mb-4 text-lg font-semibold text-gray-900">Stage New Document</h3>
          <form onSubmit={handleUpload} className="space-y-4">
            <div>
              <label htmlFor="file" className="block text-sm font-medium text-gray-700 mb-1">
                File
              </label>
              <input
                ref={fileInputRef}
                type="file"
                id="file"
                accept={ACCEPTED_EXTENSIONS}
                onChange={handleFileChange}
                className="block w-full text-sm text-gray-600 file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-sm file:font-medium file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
              />
              <p className="mt-1 text-xs text-gray-500">Supported: .txt, .md, .pdf, .docx, .csv</p>
            </div>

            <div>
              <label htmlFor="title" className="block text-sm font-medium text-gray-700 mb-1">
                Title
              </label>
              <input
                type="text"
                id="title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                maxLength={500}
                className="block w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
                placeholder="Document title"
              />
            </div>

            <div>
              <label htmlFor="sourceType" className="block text-sm font-medium text-gray-700 mb-1">
                Source Type
              </label>
              <select
                id="sourceType"
                value={sourceType}
                onChange={(e) => setSourceType(e.target.value as SourceType)}
                className="block w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
              >
                {SOURCE_TYPES.map((st) => (
                  <option key={st} value={st}>
                    {st.replace(/_/g, ' ')}
                  </option>
                ))}
              </select>
            </div>

            {uploadError && (
              <div className="rounded-md bg-red-50 p-3 text-sm text-red-700">{uploadError}</div>
            )}
            {uploadSuccess && (
              <div className="rounded-md bg-green-50 p-3 text-sm text-green-700">{uploadSuccess}</div>
            )}

            <button
              type="submit"
              disabled={!file || !title.trim() || uploading}
              className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed"
            >
              {uploading ? 'Staging...' : 'Stage Document'}
            </button>
          </form>
        </div>
      )}

      {activeSection === 'documents' && (
        <div className="rounded-lg border border-gray-200 bg-white">
          <div className="border-b border-gray-200 p-4">
            <h3 className="text-lg font-semibold text-gray-900">Ingested Documents</h3>
            <p className="text-sm text-gray-600">Manage document staging, commits, and rollbacks</p>
          </div>

          {docsLoading && documents.length === 0 ? (
            <div className="p-6 text-center text-sm text-gray-500">Loading documents...</div>
          ) : docsError ? (
            <div className="p-6">
              <div className="rounded-md bg-red-50 p-3 text-sm text-red-700">{docsError}</div>
              <button
                onClick={() => void loadDocuments()}
                className="mt-2 text-sm font-medium text-red-700 underline"
                type="button"
              >
                Retry
              </button>
            </div>
          ) : documents.length === 0 ? (
            <div className="p-8 text-center text-sm text-gray-500">No documents found</div>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="border-b border-gray-200 bg-gray-50">
                    <tr>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Title</th>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Filename</th>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Source</th>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Status</th>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Version</th>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Created</th>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {documents.map((doc) => (
                      <tr key={doc.id} className="hover:bg-gray-50">
                        <td className="px-4 py-3 text-gray-900 max-w-xs truncate" title={doc.title}>
                          {doc.title}
                        </td>
                        <td className="px-4 py-3 text-gray-600 max-w-xs truncate" title={doc.filename}>
                          {doc.filename}
                        </td>
                        <td className="px-4 py-3 text-gray-600">{doc.source_type.replace(/_/g, ' ')}</td>
                        <td className="px-4 py-3">
                          <span className={'rounded px-2 py-0.5 text-xs font-medium ' + statusColors[doc.status]}>
                            {doc.status}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-gray-600">v{doc.version_number}</td>
                        <td className="px-4 py-3 text-gray-600 text-xs">{formatDate(doc.created_at)}</td>
                        <td className="px-4 py-3">
                          <div className="flex flex-wrap gap-2">
                            {doc.status === 'STAGED' && (
                              <>
                                <button
                                  onClick={() => void handleCommit(doc.id, 'MERGE')}
                                  disabled={actionInProgress === doc.id}
                                  className="text-xs font-medium text-green-600 hover:text-green-800 disabled:opacity-50"
                                  type="button"
                                >
                                  Commit (Merge)
                                </button>
                                <button
                                  onClick={() => void handleCommit(doc.id, 'REPLACE')}
                                  disabled={actionInProgress === doc.id}
                                  className="text-xs font-medium text-orange-600 hover:text-orange-800 disabled:opacity-50"
                                  type="button"
                                >
                                  Commit (Replace)
                                </button>
                                <button
                                  onClick={() => void handleDelete(doc.id, doc.title)}
                                  disabled={actionInProgress === doc.id}
                                  className="text-xs font-medium text-red-600 hover:text-red-800 disabled:opacity-50"
                                  type="button"
                                >
                                  Delete
                                </button>
                              </>
                            )}
                            {doc.status === 'SUPERSEDED' && (
                              <button
                                onClick={() => void handleRollback(doc.id)}
                                disabled={actionInProgress === doc.id}
                                className="text-xs font-medium text-orange-600 hover:text-orange-800 disabled:opacity-50"
                                type="button"
                              >
                                Rollback
                              </button>
                            )}
                            {(doc.status === 'ACTIVE' || doc.status === 'ROLLED_BACK' || doc.status === 'FAILED') && (
                              <span className="text-xs text-gray-400">-</span>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {totalDocsPages > 1 && (
                <div className="flex items-center justify-between border-t border-gray-200 p-4">
                  <div className="text-sm text-gray-600">
                    Page {docsPage} of {totalDocsPages} ({docsTotal} total)
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={() => setDocsPage((p) => Math.max(1, p - 1))}
                      disabled={docsPage === 1}
                      className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
                      type="button"
                    >
                      Previous
                    </button>
                    <button
                      onClick={() => setDocsPage((p) => Math.min(totalDocsPages, p + 1))}
                      disabled={docsPage >= totalDocsPages}
                      className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
                      type="button"
                    >
                      Next
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {activeSection === 'logs' && (
        <div className="rounded-lg border border-gray-200 bg-white">
          <div className="border-b border-gray-200 p-4">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h3 className="text-lg font-semibold text-gray-900">Ingestion Audit Logs</h3>
                <p className="text-sm text-gray-600">History of ingestion actions</p>
              </div>
              <div className="flex items-center gap-2">
                <label htmlFor="filterDocId" className="text-sm text-gray-600">
                  Filter by Document ID:
                </label>
                <input
                  type="text"
                  id="filterDocId"
                  value={logsFilterDocId}
                  onChange={(e) => {
                    setLogsFilterDocId(e.target.value);
                    setLogsPage(1);
                  }}
                  placeholder="UUID..."
                  className="w-48 rounded-md border border-gray-300 px-2 py-1 text-sm focus:border-blue-500 focus:outline-none"
                />
                {logsFilterDocId && (
                  <button
                    onClick={() => {
                      setLogsFilterDocId('');
                      setLogsPage(1);
                    }}
                    className="text-xs text-gray-500 hover:text-gray-700"
                    type="button"
                  >
                    Clear
                  </button>
                )}
              </div>
            </div>
          </div>

          {logsLoading && logs.length === 0 ? (
            <div className="p-6 text-center text-sm text-gray-500">Loading logs...</div>
          ) : logsError ? (
            <div className="p-6">
              <div className="rounded-md bg-red-50 p-3 text-sm text-red-700">{logsError}</div>
              <button
                onClick={() => void loadLogs()}
                className="mt-2 text-sm font-medium text-red-700 underline"
                type="button"
              >
                Retry
              </button>
            </div>
          ) : logs.length === 0 ? (
            <div className="p-8 text-center text-sm text-gray-500">No logs found</div>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="border-b border-gray-200 bg-gray-50">
                    <tr>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Action</th>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Document</th>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Status</th>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Actor</th>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Timestamp</th>
                      <th className="px-4 py-3 text-left font-medium text-gray-700">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {logs.map((log) => (
                      <tr key={log.id} className="hover:bg-gray-50">
                        <td className="px-4 py-3">
                          <span className={'font-medium ' + (actionColors[log.action] || 'text-gray-600')}>
                            {log.action.replace(/_/g, ' ')}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-gray-600 font-mono text-xs">
                          {getLogIdentifier(log)}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={
                              'rounded px-2 py-0.5 text-xs font-medium ' +
                              (log.status === 'SUCCESS'
                                ? 'bg-green-100 text-green-800'
                                : 'bg-red-100 text-red-800')
                            }
                          >
                            {log.status}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-gray-600 font-mono text-xs">
                          {log.actor_user_id ? log.actor_user_id.slice(0, 8) + '...' : '-'}
                        </td>
                        <td className="px-4 py-3 text-gray-600 text-xs">{formatDate(log.created_at)}</td>
                        <td className="px-4 py-3 text-xs text-gray-500">
                          {log.error_message ? (
                            <span className="text-red-600" title={log.error_message}>
                              {log.error_message.slice(0, 50)}
                              {log.error_message.length > 50 ? '...' : ''}
                            </span>
                          ) : log.summary_json ? (
                            <span title={JSON.stringify(log.summary_json)}>
                              {JSON.stringify(log.summary_json).slice(0, 50)}...
                            </span>
                          ) : (
                            '-'
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {totalLogsPages > 1 && (
                <div className="flex items-center justify-between border-t border-gray-200 p-4">
                  <div className="text-sm text-gray-600">
                    Page {logsPage} of {totalLogsPages} ({logsTotal} total)
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={() => setLogsPage((p) => Math.max(1, p - 1))}
                      disabled={logsPage === 1}
                      className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
                      type="button"
                    >
                      Previous
                    </button>
                    <button
                      onClick={() => setLogsPage((p) => Math.min(totalLogsPages, p + 1))}
                      disabled={logsPage >= totalLogsPages}
                      className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
                      type="button"
                    >
                      Next
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}