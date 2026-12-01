'use client';

import { useCallback, useEffect, useState } from 'react';
import { getAuditMessages, updateAuditMessageStatus } from '@/lib/api';
import type { AuditMessageRecord, AuditStatus } from '@/types/api';

export function AuditMessagesTable() {
  const [messages, setMessages] = useState<AuditMessageRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [limit] = useState(20);
  const [offset, setOffset] = useState(0);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const loadMessages = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await getAuditMessages(limit, offset, statusFilter);
      setMessages(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load audit messages');
    } finally {
      setIsLoading(false);
    }
  }, [limit, offset, statusFilter]);

  useEffect(() => {
    void loadMessages();
  }, [loadMessages]);

  const handleUpdateStatus = async (messageId: string, audit_status: AuditStatus, reviewer_notes?: string) => {
    setUpdatingId(messageId);
    try {
      await updateAuditMessageStatus(messageId, { audit_status, reviewer_notes: reviewer_notes || null });
      await loadMessages();
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to update audit status');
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

  const handleFilterChange = (newFilter: string) => {
    setStatusFilter(newFilter);
    setOffset(0);
  };

  if (isLoading && messages.length === 0) {
    return (
      <div className="rounded-lg border border-gray-200 bg-white p-6">
        <div className="text-center text-sm text-gray-500">Loading audit messages...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-6">
        <div className="text-sm text-red-900">Error: {error}</div>
        <button
          onClick={loadMessages}
          className="mt-2 text-sm font-medium text-red-700 underline"
          type="button"
        >
          Retry
        </button>
      </div>
    );
  }

  const statusColors: Record<AuditStatus, string> = {
    PENDING: 'bg-amber-100 text-amber-800',
    VERIFIED_COMPLIANT: 'bg-green-100 text-green-800',
    NEEDS_REFINEMENT: 'bg-red-100 text-red-800',
  };

  return (
    <div className="rounded-lg border border-gray-200 bg-white">
      <div className="border-b border-gray-200 p-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">AI Response Audit</h2>
            <p className="text-sm text-gray-600">Review and verify Shariah advisor responses</p>
          </div>
          <select
            value={statusFilter}
            onChange={(e) => handleFilterChange(e.target.value)}
            className="rounded-md border border-gray-300 px-3 py-2 text-sm"
          >
            <option value="">All Statuses</option>
            <option value="PENDING">Pending</option>
            <option value="VERIFIED_COMPLIANT">Verified Compliant</option>
            <option value="NEEDS_REFINEMENT">Needs Refinement</option>
          </select>
        </div>
      </div>

      <div className="divide-y divide-gray-200">
        {messages.map((message) => (
          <div key={message.message_id} className="p-4">
            <div className="mb-2 flex items-start justify-between">
              <div className="flex-1">
                <div className="mb-1 flex items-center gap-2">
                  <span className={`rounded px-2 py-0.5 text-xs font-medium ${statusColors[message.audit_status]}`}>
                    {message.audit_status.replace('_', ' ')}
                  </span>
                  <span className="text-xs text-gray-500">{message.user_email || 'Unknown user'}</span>
                  <span className="text-xs text-gray-400">{new Date(message.created_at).toLocaleString()}</span>
                </div>
                {message.guard_flags.length > 0 && (
                  <div className="mb-1 flex flex-wrap gap-1">
                    {message.guard_flags.map((flag) => (
                      <span key={flag} className="rounded bg-purple-100 px-1.5 py-0.5 text-xs text-purple-700">
                        {flag}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              <button
                onClick={() => setExpandedId(expandedId === message.message_id ? null : message.message_id)}
                className="text-xs font-medium text-blue-600 hover:text-blue-800"
                type="button"
              >
                {expandedId === message.message_id ? 'Collapse' : 'Expand'}
              </button>
            </div>

            {expandedId === message.message_id && (
              <div className="mb-3 space-y-2 rounded-md bg-gray-50 p-3 text-sm">
                <div>
                  <span className="font-medium text-gray-700">Content:</span>
                  <div className="mt-1 whitespace-pre-wrap text-gray-600">{message.content}</div>
                </div>
                {message.cited_sources.length > 0 && (
                  <div>
                    <span className="font-medium text-gray-700">Citations: {message.cited_sources.length}</span>
                  </div>
                )}
                {message.reviewer_notes && (
                  <div>
                    <span className="font-medium text-gray-700">Reviewer Notes:</span>
                    <div className="mt-1 text-gray-600">{message.reviewer_notes}</div>
                  </div>
                )}
              </div>
            )}

            {message.audit_status === 'PENDING' && (
              <div className="flex gap-2">
                <button
                  onClick={() => handleUpdateStatus(message.message_id, 'VERIFIED_COMPLIANT')}
                  disabled={updatingId === message.message_id}
                  className="rounded-md bg-green-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-green-700 disabled:opacity-50"
                  type="button"
                >
                  Verify Compliant
                </button>
                <button
                  onClick={() => {
                    const notes = prompt('Enter refinement notes:');
                    if (notes) {
                      void handleUpdateStatus(message.message_id, 'NEEDS_REFINEMENT', notes);
                    }
                  }}
                  disabled={updatingId === message.message_id}
                  className="rounded-md bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-50"
                  type="button"
                >
                  Needs Refinement
                </button>
              </div>
            )}
          </div>
        ))}
      </div>

      {messages.length === 0 && (
        <div className="p-8 text-center text-sm text-gray-500">No audit messages found</div>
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
