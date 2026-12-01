import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useRouter } from 'next/navigation';
import AdminPage from './page';
import { useAuth } from '@/contexts/AuthContext';
import * as adminApi from '@/lib/api/admin';
import type { AuthUser } from '@/contexts/AuthContext';
import type {
  SystemHealthResponse,
  KnowledgeBaseListResponse,
  AuditMessagesListResponse,
} from '@/types/api';

jest.mock("next/navigation", () => ({
  useRouter: jest.fn(),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => '/',
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: jest.fn(),
}));

jest.mock('@/lib/api/admin', () => ({
  getSystemHealth: jest.fn(),
  getKnowledgeBaseSources: jest.fn(),
  updateKnowledgeBaseReviewStatus: jest.fn(),
  deleteKnowledgeBaseSource: jest.fn(),
  getAuditMessages: jest.fn(),
  updateAuditMessageStatus: jest.fn(),
}));

const mockReplace = jest.fn();
const mockSignOut = jest.fn();

const mockAdminUser: AuthUser = {
  id: 'admin-123',
  email: 'admin@example.com',
  role: 'ADMIN',
  hasProfile: true,
  firebaseUser: {} as AuthUser['firebaseUser'],
};

const mockRegularUser: AuthUser = {
  id: 'user-123',
  email: 'user@example.com',
  role: 'USER',
  hasProfile: true,
  firebaseUser: {} as AuthUser['firebaseUser'],
};

const mockSystemHealth: SystemHealthResponse = {
  overall_status: 'ok',
  components: [
    { name: 'database', status: 'ok', last_checked: '2024-01-01T00:00:00Z' },
    { name: 'vector_store', status: 'ok', last_checked: '2024-01-01T00:00:00Z' },
  ],
  metrics: {
    total_users: 100,
    active_sessions: 10,
    total_messages: 500,
    pending_audits: 5,
    knowledge_sources: 20,
    draft_sources: 3,
  },
};

const mockKnowledgeBaseSources: KnowledgeBaseListResponse = {
  items: [
    {
      id: 'kb-1',
      title: 'AAOIFI Standard 57',
      source_type: 'standard',
      standard_reference: 'AAOIFI-57',
      review_status: 'DRAFT',
      shariah_certified: false,
      chunk_count: 50,
      created_at: '2024-01-01T00:00:00Z',
      updated_at: '2024-01-01T00:00:00Z',
    },
    {
      id: 'kb-2',
      title: 'Gold Trading Guidelines',
      source_type: 'guideline',
      standard_reference: null,
      review_status: 'APPROVED',
      shariah_certified: true,
      chunk_count: 30,
      created_at: '2024-01-01T00:00:00Z',
      updated_at: '2024-01-02T00:00:00Z',
    },
  ],
  total: 2,
  limit: 20,
  offset: 0,
};

const mockAuditMessages: AuditMessagesListResponse = {
  items: [
    {
      message_id: 'msg-1',
      session_id: 'sess-1',
      sender: 'ASSISTANT',
      content: 'Gold investment is permissible under specific conditions...',
      audit_status: 'PENDING',
      reviewer_notes: null,
      cited_sources: [],
      guard_flags: [],
      created_at: '2024-01-01T00:00:00Z',
      user_email: 'user@example.com',
    },
  ],
  total: 1,
  limit: 20,
  offset: 0,
};

beforeEach(() => {
  jest.clearAllMocks();
  (useRouter as jest.Mock).mockReturnValue({ replace: mockReplace });
  (useAuth as jest.Mock).mockReturnValue({
    user: mockAdminUser,
    loading: false,
    error: null,
    signOut: mockSignOut,
    signInWithGoogle: jest.fn(),
    signInWithEmail: jest.fn(),
    signUpWithEmail: jest.fn(),
    refreshUser: jest.fn(),
  });

  (adminApi.getSystemHealth as jest.Mock).mockResolvedValue(mockSystemHealth);
  (adminApi.getKnowledgeBaseSources as jest.Mock).mockResolvedValue(mockKnowledgeBaseSources);
  (adminApi.getAuditMessages as jest.Mock).mockResolvedValue(mockAuditMessages);
});

describe('AdminPage', () => {
  describe('Access Control', () => {
    it('redirects non-admin users to dashboard', async () => {
      (useAuth as jest.Mock).mockReturnValue({
        user: mockRegularUser,
        loading: false,
        error: null,
        signOut: mockSignOut,
        signInWithGoogle: jest.fn(),
        signInWithEmail: jest.fn(),
        signUpWithEmail: jest.fn(),
        refreshUser: jest.fn(),
      });

      render(<AdminPage />);

      await waitFor(() => {
        expect(mockReplace).toHaveBeenCalledWith('/dashboard');
      });
    });

    it('redirects unauthenticated users to login', async () => {
      (useAuth as jest.Mock).mockReturnValue({
        user: null,
        loading: false,
        error: null,
        signOut: mockSignOut,
        signInWithGoogle: jest.fn(),
        signInWithEmail: jest.fn(),
        signUpWithEmail: jest.fn(),
        refreshUser: jest.fn(),
      });

      render(<AdminPage />);

      await waitFor(() => {
        expect(mockReplace).toHaveBeenCalledWith('/login');
      });
    });

    it('renders admin console for admin users', async () => {
      render(<AdminPage />);

      await waitFor(() => {
        expect(screen.getByText('Admin Console')).toBeInTheDocument();
      });

      await screen.findByText('Total Users');
    });
  });

  describe('System Health Tab', () => {
    it('displays system health metrics and components', async () => {
      render(<AdminPage />);

      await waitFor(() => {
        expect(screen.getByText('System Health')).toBeInTheDocument();
      });

      expect(screen.getByText('100')).toBeInTheDocument();
      expect(screen.getByText('10')).toBeInTheDocument();
      expect(screen.getByText('500')).toBeInTheDocument();
      expect(screen.getByText('5')).toBeInTheDocument();
      expect(screen.getByText('20')).toBeInTheDocument();
      expect(screen.getByText('3')).toBeInTheDocument();

      expect(screen.getByText('database')).toBeInTheDocument();
      expect(screen.getByText('vector_store')).toBeInTheDocument();
    });

    it('handles system health API errors', async () => {
      const error = new Error('Failed to fetch health');
      (adminApi.getSystemHealth as jest.Mock).mockRejectedValue(error);

      render(<AdminPage />);

      await waitFor(() => {
        const errorText = screen.getByText((content, element) => {
          return element?.textContent === 'Error: Failed to fetch health';
        });
        expect(errorText).toBeInTheDocument();
      });
    });

    it('allows retry on health fetch failure', async () => {
      const error = new Error('Failed to fetch health');
      (adminApi.getSystemHealth as jest.Mock).mockRejectedValueOnce(error).mockResolvedValue(mockSystemHealth);

      render(<AdminPage />);

      await waitFor(() => {
        const errorText = screen.getByText((content, element) => {
          return element?.textContent === 'Error: Failed to fetch health';
        });
        expect(errorText).toBeInTheDocument();
      });

      const retryButton = screen.getByRole('button', { name: /Retry/i });
      await userEvent.click(retryButton);

      await waitFor(() => {
        expect(screen.getByText('System Health')).toBeInTheDocument();
      });
    });
  });

  describe('Knowledge Base Tab', () => {
    it('displays knowledge base sources', async () => {
      render(<AdminPage />);

      const knowledgeTab = screen.getByRole('button', { name: /Knowledge Base Management/i });
      await userEvent.click(knowledgeTab);

      await waitFor(() => {
        expect(screen.getByText('AAOIFI Standard 57')).toBeInTheDocument();
      });

      expect(screen.getByText('Gold Trading Guidelines')).toBeInTheDocument();
      expect(screen.getByText('DRAFT')).toBeInTheDocument();
      expect(screen.getByText('APPROVED')).toBeInTheDocument();
    });

    it('allows updating review status to REVIEWED', async () => {
      (adminApi.updateKnowledgeBaseReviewStatus as jest.Mock).mockResolvedValue({});

      render(<AdminPage />);

      const knowledgeTab = screen.getByRole('button', { name: /Knowledge Base Management/i });
      await userEvent.click(knowledgeTab);

      await waitFor(() => {
        expect(screen.getByText('AAOIFI Standard 57')).toBeInTheDocument();
      });

      const markReviewedButton = screen.getByRole('button', { name: /Mark Reviewed/i });
      await userEvent.click(markReviewedButton);

      await waitFor(() => {
        expect(adminApi.updateKnowledgeBaseReviewStatus).toHaveBeenCalledWith('kb-1', {
          review_status: 'REVIEWED',
          shariah_certified: false,
        });
      });
    });

    it('allows deleting knowledge base sources with confirmation', async () => {
      window.confirm = jest.fn(() => true);
      (adminApi.deleteKnowledgeBaseSource as jest.Mock).mockResolvedValue(undefined);

      render(<AdminPage />);

      const knowledgeTab = screen.getByRole('button', { name: /Knowledge Base Management/i });
      await userEvent.click(knowledgeTab);

      await waitFor(() => {
        expect(screen.getByText('AAOIFI Standard 57')).toBeInTheDocument();
      });

      const deleteButtons = screen.getAllByRole('button', { name: /Delete/i });
      expect(deleteButtons[0]).toBeDefined();
      await userEvent.click(deleteButtons[0]!);

      expect(window.confirm).toHaveBeenCalledWith(expect.stringContaining('AAOIFI Standard 57'));
      await waitFor(() => {
        expect(adminApi.deleteKnowledgeBaseSource).toHaveBeenCalledWith('kb-1');
      });
    });

    it('handles knowledge base API errors', async () => {
      const error = new Error('Failed to fetch sources');
      (adminApi.getKnowledgeBaseSources as jest.Mock).mockRejectedValue(error);

      render(<AdminPage />);

      const knowledgeTab = screen.getByRole('button', { name: /Knowledge Base Management/i });
      await userEvent.click(knowledgeTab);

      await waitFor(() => {
        const errorText = screen.getByText((content, element) => {
          return element?.textContent === 'Error: Failed to fetch sources';
        });
        expect(errorText).toBeInTheDocument();
      });
    });
  });

  describe('AI Response Audit Tab', () => {
    it('displays audit messages', async () => {
      render(<AdminPage />);

      const auditTab = screen.getByRole('button', { name: /AI Response Audit/i });
      await userEvent.click(auditTab);

      await waitFor(() => {
        expect(screen.getByText('PENDING')).toBeInTheDocument();
      });

      expect(screen.getByText('user@example.com')).toBeInTheDocument();

      const expandButton = screen.getByRole('button', { name: /Expand/i });
      await userEvent.click(expandButton);

      await waitFor(() => {
        expect(screen.getByText(/Gold investment is permissible/)).toBeInTheDocument();
      });
    });

    it('allows verifying messages as compliant', async () => {
      (adminApi.updateAuditMessageStatus as jest.Mock).mockResolvedValue(undefined);

      render(<AdminPage />);

      const auditTab = screen.getByRole('button', { name: /AI Response Audit/i });
      await userEvent.click(auditTab);

      await waitFor(() => {
        expect(screen.getByText('user@example.com')).toBeInTheDocument();
      });

      const verifyButton = screen.getByRole('button', { name: /Verify Compliant/i });
      await userEvent.click(verifyButton);

      await waitFor(() => {
        expect(adminApi.updateAuditMessageStatus).toHaveBeenCalledWith('msg-1', {
          audit_status: 'VERIFIED_COMPLIANT',
          reviewer_notes: null,
        });
      });
    });

    it('allows marking messages as needing refinement with notes', async () => {
      window.prompt = jest.fn(() => 'Please clarify the ruling');
      (adminApi.updateAuditMessageStatus as jest.Mock).mockResolvedValue(undefined);

      render(<AdminPage />);

      const auditTab = screen.getByRole('button', { name: /AI Response Audit/i });
      await userEvent.click(auditTab);

      await waitFor(() => {
        expect(screen.getByText('user@example.com')).toBeInTheDocument();
      });

      const refinementButton = screen.getByRole('button', { name: /Needs Refinement/i });
      await userEvent.click(refinementButton);

      expect(window.prompt).toHaveBeenCalledWith('Enter refinement notes:');
      await waitFor(() => {
        expect(adminApi.updateAuditMessageStatus).toHaveBeenCalledWith('msg-1', {
          audit_status: 'NEEDS_REFINEMENT',
          reviewer_notes: 'Please clarify the ruling',
        });
      });
    });

    it('filters audit messages by status', async () => {
      render(<AdminPage />);

      const auditTab = screen.getByRole('button', { name: /AI Response Audit/i });
      await userEvent.click(auditTab);

      await waitFor(() => {
        expect(screen.getByText('user@example.com')).toBeInTheDocument();
      });

      const filterSelect = screen.getByRole('combobox');
      await userEvent.selectOptions(filterSelect, 'PENDING');

      await waitFor(() => {
        expect(adminApi.getAuditMessages).toHaveBeenCalledWith(20, 0, 'PENDING');
      });
    });

    it('handles audit messages API errors', async () => {
      const error = new Error('Failed to fetch messages');
      (adminApi.getAuditMessages as jest.Mock).mockRejectedValue(error);

      render(<AdminPage />);

      const auditTab = screen.getByRole('button', { name: /AI Response Audit/i });
      await userEvent.click(auditTab);

      await waitFor(() => {
        const errorText = screen.getByText((content, element) => {
          return element?.textContent === 'Error: Failed to fetch messages';
        });
        expect(errorText).toBeInTheDocument();
      });
    });
  });

  describe('Navigation', () => {
    it('provides link back to dashboard', async () => {
      render(<AdminPage />);

      const dashboardLink = screen.getByRole('link', { name: /Back to Dashboard/i });
      expect(dashboardLink).toHaveAttribute('href', '/dashboard');

      await screen.findByText('Total Users');
    });

    it('allows signing out', async () => {
      render(<AdminPage />);

      const signOutButton = screen.getByRole('button', { name: /Sign out/i });
      await userEvent.click(signOutButton);

      expect(mockSignOut).toHaveBeenCalled();

      await screen.findByText('Total Users');
    });

    it('switches between tabs', async () => {
      render(<AdminPage />);

      await waitFor(() => {
        expect(screen.getByText('System Health')).toBeInTheDocument();
      });

      const knowledgeTab = screen.getByRole('button', { name: /Knowledge Base Management/i });
      await userEvent.click(knowledgeTab);

      await waitFor(() => {
        expect(screen.getByText('Shariah Knowledge Base Sources')).toBeInTheDocument();
      });

      const auditTab = screen.getByRole('button', { name: /AI Response Audit/i });
      await userEvent.click(auditTab);

      await waitFor(() => {
        expect(screen.getByRole('heading', { name: /AI Response Audit/i })).toBeInTheDocument();
      });
    });
  });
});
