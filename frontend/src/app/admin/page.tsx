'use client';

export const dynamic = 'force-dynamic';


import { useState } from 'react';
import Link from 'next/link';
import { RouteGuard } from '@/components/auth';
import { SystemHealthCard, KnowledgeBaseTable, AuditMessagesTable, IngestionManagement } from '@/components/admin';
import { useAuth } from '@/contexts/AuthContext';

type Tab = 'health' | 'knowledge' | 'audit' | 'ingestion';

export default function AdminPage() {
  const { user, signOut } = useAuth();
  const [activeTab, setActiveTab] = useState<Tab>('health');

  const handleSignOut = async () => {
    await signOut();
  };

  return (
    <RouteGuard requireAuth requireAdmin>
      <main className="min-h-screen bg-gray-50 p-6">
        <div className="mx-auto max-w-7xl space-y-6">
          <header className="flex flex-wrap items-center justify-between gap-4 border-b border-gray-200 pb-4">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Admin Console</h1>
              <p className="text-xs text-gray-500">
                Shariah Knowledge Base, System Health & AI Response Audit
              </p>
            </div>
            <div className="flex items-center gap-4">
              <Link
                href="/dashboard"
                className="rounded-md border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-100"
              >
                Back to Dashboard
              </Link>
              <span className="text-sm text-gray-600">{user?.email ?? 'Admin'}</span>
              <button
                onClick={handleSignOut}
                className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-100"
                type="button"
              >
                Sign out
              </button>
            </div>
          </header>

          <div className="border-b border-gray-200">
            <nav className="flex gap-1">
              <button
                onClick={() => setActiveTab('health')}
                className={`border-b-2 px-4 py-2 text-sm font-medium ${
                  activeTab === 'health'
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-gray-600 hover:border-gray-300 hover:text-gray-900'
                }`}
                type="button"
              >
                System Health & Metrics
              </button>
              <button
                onClick={() => setActiveTab('knowledge')}
                className={`border-b-2 px-4 py-2 text-sm font-medium ${
                  activeTab === 'knowledge'
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-gray-600 hover:border-gray-300 hover:text-gray-900'
                }`}
                type="button"
              >
                Knowledge Base Management
              </button>
              <button
                onClick={() => setActiveTab('ingestion')}
                className={`border-b-2 px-4 py-2 text-sm font-medium ${
                  activeTab === 'ingestion'
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-gray-600 hover:border-gray-300 hover:text-gray-900'
                }`}
                type="button"
              >
                Document Ingestion
              </button>
              <button
                onClick={() => setActiveTab('audit')}
                className={`border-b-2 px-4 py-2 text-sm font-medium ${
                  activeTab === 'audit'
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-gray-600 hover:border-gray-300 hover:text-gray-900'
                }`}
                type="button"
              >
                AI Response Audit
              </button>
            </nav>
          </div>

          {activeTab === 'health' && <SystemHealthCard />}
          {activeTab === 'knowledge' && <KnowledgeBaseTable />}
          {activeTab === 'ingestion' && <IngestionManagement />}
          {activeTab === 'audit' && <AuditMessagesTable />}
        </div>
      </main>
    </RouteGuard>
  );
}