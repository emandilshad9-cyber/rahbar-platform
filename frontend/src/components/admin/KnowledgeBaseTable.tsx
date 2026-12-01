'use client';

import { useCallback, useEffect, useState } from 'react';
import { getKnowledgeBaseSources, updateKnowledgeBaseReviewStatus, deleteKnowledgeBaseSource } from '@/lib/api';
import type { KnowledgeBaseSource, ReviewStatus } from '@/types/api';

export function KnowledgeBaseTable() {
  const [sources, setSources] = useState<KnowledgeBaseSource[]>([]);
  const [total, setTotal] = useState(0);
  const [limit] = useState(20);
  const [offset, setOffset] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  const loadSources = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await getKnowledgeBaseSources(limit, offset);
      setSources(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load knowledge base sources');
    } finally {
      setIsLoading(false);
    }
  }, [limit, offset]);

  useEffect(() => {
    void loadSources();
  }, [loadSources]);

  const handleUpdateStatus = async (id: string, review_status: ReviewStatus, shariah_certified: boolean) => {
    setUpdatingId(id);
    try {
      await updateKnowledgeBaseReviewStatus(id, { review_status, shariah_certified });
      await loadSources();
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to update review status');
    } finally {
      setUpdatingId(null);
    }
  };

  const handleDelete = async (id: string, title: string) => {
    if (!confirm(`Delete source "${title}"? This cannot be undone.`)) {
      return;
    }
    setUpdatingId(id);
    try {
      await deleteKnowledgeBaseSource(id);
      await loadSources();
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to delete source');
    } finally {
      setUpdatingId(null);
    }
  };

  const handlePrevious = () => {
    if (offset >= limit) {
      setOffset(offset - limit);
    }
  };

  const handleNext = () => {
    if (offset + limit < total) {
      setOffset(offset + limit);
    }
  };

  if (isLoading && sources.length === 0) {
    return (
      <div className="rounded-lg border border-gray-200 bg-white p-6">
        <div className="text-center text-sm text-gray-500">Loading knowledge base sources...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-6">
        <div className="text-sm text-red-900">Error: {error}</div>
        <button
          onClick={loadSources}
          className="mt-2 text-sm font-medium text-red-700 underline"
          type="button"
        >
          Retry
        </button>
      </div>
    );
  }

  const reviewStatusColors: Record<ReviewStatus, string> = {
    DRAFT: 'bg-gray-100 text-gray-800',
    REVIEWED: 'bg-blue-100 text-blue-800',
    APPROVED: 'bg-green-100 text-green-800',
  };

  return (
    <div className="rounded-lg border border-gray-200 bg-white">
      <div className="border-b border-gray-200 p-4">
        <h2 className="text-lg font-semibold text-gray-900">Shariah Knowledge Base Sources</h2>
        <p className="text-sm text-gray-600">
          Manage source ingestion, review status, and Shariah certification
        </p>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b border-gray-200 bg-gray-50">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-gray-700">Title</th>
              <th className="px-4 py-3 text-left font-medium text-gray-700">Type</th>
              <th className="px-4 py-3 text-left font-medium text-gray-700">Reference</th>
              <th className="px-4 py-3 text-left font-medium text-gray-700">Review Status</th>
              <th className="px-4 py-3 text-left font-medium text-gray-700">Certified</th>
              <th className="px-4 py-3 text-left font-medium text-gray-700">Chunks</th>
              <th className="px-4 py-3 text-left font-medium text-gray-700">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {sources.map((source) => (
              <tr key={source.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 text-gray-900">{source.title}</td>
                <td className="px-4 py-3 text-gray-600">{source.source_type}</td>
                <td className="px-4 py-3 text-gray-600">{source.standard_reference || '-'}</td>
                <td className="px-4 py-3">
                  <span className={`rounded px-2 py-0.5 text-xs font-medium ${reviewStatusColors[source.review_status]}`}>
                    {source.review_status}
                  </span>
                </td>
                <td className="px-4 py-3">
                  {source.shariah_certified ? (
                    <span className="text-green-600">Yes</span>
                  ) : (
                    <span className="text-gray-400">No</span>
                  )}
                </td>
                <td className="px-4 py-3 text-gray-600">{source.chunk_count}</td>
                <td className="px-4 py-3">
                  <div className="flex gap-2">
                    {source.review_status === 'DRAFT' && (
                      <button
                        onClick={() => handleUpdateStatus(source.id, 'REVIEWED', false)}
                        disabled={updatingId === source.id}
                        className="text-xs font-medium text-blue-600 hover:text-blue-800 disabled:opacity-50"
                        type="button"
                      >
                        Mark Reviewed
                      </button>
                    )}
                    {source.review_status === 'REVIEWED' && (
                      <button
                        onClick={() => handleUpdateStatus(source.id, 'APPROVED', true)}
                        disabled={updatingId === source.id}
                        className="text-xs font-medium text-green-600 hover:text-green-800 disabled:opacity-50"
                        type="button"
                      >
                        Approve & Certify
                      </button>
                    )}
                    <button
                      onClick={() => handleDelete(source.id, source.title)}
                      disabled={updatingId === source.id}
                      className="text-xs font-medium text-red-600 hover:text-red-800 disabled:opacity-50"
                      type="button"
                    >
                      Delete
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {sources.length === 0 && (
        <div className="p-8 text-center text-sm text-gray-500">No knowledge base sources found</div>
      )}

      {total > limit && (
        <div className="flex items-center justify-between border-t border-gray-200 p-4">
          <div className="text-sm text-gray-600">
            Showing {offset + 1}-{Math.min(offset + limit, total)} of {total}
          </div>
          <div className="flex gap-2">
            <button
              onClick={handlePrevious}
              disabled={offset === 0}
              className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
              type="button"
            >
              Previous
            </button>
            <button
              onClick={handleNext}
              disabled={offset + limit >= total}
              className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
              type="button"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
