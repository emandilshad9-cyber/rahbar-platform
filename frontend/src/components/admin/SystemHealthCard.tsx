'use client';

import { useCallback, useEffect, useState } from 'react';
import { getSystemHealth } from '@/lib/api';
import type { SystemHealthResponse } from '@/types/api';

export function SystemHealthCard() {
  const [health, setHealth] = useState<SystemHealthResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHealth = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await getSystemHealth();
      setHealth(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load system health');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadHealth();
    const interval = setInterval(() => {
      void loadHealth();
    }, 30000);
    return () => clearInterval(interval);
  }, [loadHealth]);

  if (isLoading && !health) {
    return (
      <div className="rounded-lg border border-gray-200 bg-white p-6">
        <div className="text-center text-sm text-gray-500">Loading system health...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-6">
        <div className="text-sm text-red-900">Error: {error}</div>
        <button
          onClick={loadHealth}
          className="mt-2 text-sm font-medium text-red-700 underline"
          type="button"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!health) return null;

  const statusColor =
    health.overall_status === 'ok'
      ? 'bg-green-100 text-green-800'
      : health.overall_status === 'degraded'
        ? 'bg-amber-100 text-amber-800'
        : 'bg-red-100 text-red-800';

  return (
    <div className="rounded-lg border border-gray-200 bg-white p-6">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-lg font-semibold text-gray-900">System Health</h2>
        <span className={`rounded-full px-3 py-1 text-xs font-medium ${statusColor}`}>
          {health.overall_status.toUpperCase()}
        </span>
      </div>

      <div className="mb-6 grid grid-cols-2 gap-4 sm:grid-cols-3">
        <div className="rounded-md bg-gray-50 p-3">
          <div className="text-xs text-gray-600">Total Users</div>
          <div className="text-xl font-bold text-gray-900">{health.metrics.total_users}</div>
        </div>
        <div className="rounded-md bg-gray-50 p-3">
          <div className="text-xs text-gray-600">Active Sessions</div>
          <div className="text-xl font-bold text-gray-900">{health.metrics.active_sessions}</div>
        </div>
        <div className="rounded-md bg-gray-50 p-3">
          <div className="text-xs text-gray-600">Total Messages</div>
          <div className="text-xl font-bold text-gray-900">{health.metrics.total_messages}</div>
        </div>
        <div className="rounded-md bg-gray-50 p-3">
          <div className="text-xs text-gray-600">Pending Audits</div>
          <div className="text-xl font-bold text-amber-600">{health.metrics.pending_audits}</div>
        </div>
        <div className="rounded-md bg-gray-50 p-3">
          <div className="text-xs text-gray-600">Knowledge Sources</div>
          <div className="text-xl font-bold text-gray-900">{health.metrics.knowledge_sources}</div>
        </div>
        <div className="rounded-md bg-gray-50 p-3">
          <div className="text-xs text-gray-600">Draft Sources</div>
          <div className="text-xl font-bold text-amber-600">{health.metrics.draft_sources}</div>
        </div>
      </div>

      <div className="border-t border-gray-200 pt-4">
        <h3 className="mb-3 text-sm font-medium text-gray-700">Components</h3>
        <div className="space-y-2">
          {health.components.map((component) => (
            <div key={component.name} className="flex items-center justify-between">
              <span className="text-sm text-gray-700">{component.name}</span>
              <span
                className={`rounded px-2 py-0.5 text-xs font-medium ${
                  component.status === 'ok'
                    ? 'bg-green-100 text-green-800'
                    : 'bg-red-100 text-red-800'
                }`}
              >
                {component.status}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
