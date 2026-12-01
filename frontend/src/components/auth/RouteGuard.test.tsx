/**
 * Tests for RouteGuard component.
 */

import { render, screen } from '@testing-library/react';
import { RouteGuard } from './RouteGuard';

const mockReplace = jest.fn();
const mockSearchParams = new URLSearchParams();

jest.mock('next/navigation', () => ({
  useRouter: () => ({
    replace: mockReplace,
    push: jest.fn(),
  }),
  useSearchParams: () => mockSearchParams,
  usePathname: () => '/onboarding',
}));

const mockUseAuth = jest.fn();
jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
}));

describe('RouteGuard', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockSearchParams.delete('mode');
  });

  it('shows loading state while auth is loading', () => {
    mockUseAuth.mockReturnValue({
      user: null,
      loading: true,
      error: null,
    });

    render(
      <RouteGuard>
        <div>Protected Content</div>
      </RouteGuard>
    );

    expect(screen.getByText('Loading...')).toBeInTheDocument();
    expect(screen.queryByText('Protected Content')).not.toBeInTheDocument();
  });

  it('renders children when no auth required and not loading', () => {
    mockUseAuth.mockReturnValue({
      user: null,
      loading: false,
      error: null,
    });

    render(
      <RouteGuard>
        <div>Public Content</div>
      </RouteGuard>
    );

    expect(screen.getByText('Public Content')).toBeInTheDocument();
  });

  it('redirects to /login when requireAuth is true and user is null', () => {
    mockUseAuth.mockReturnValue({
      user: null,
      loading: false,
      error: null,
    });

    render(
      <RouteGuard requireAuth>
        <div>Protected Content</div>
      </RouteGuard>
    );

    expect(mockReplace).toHaveBeenCalledWith('/login');
  });

  it('renders children when user is authenticated', () => {
    mockUseAuth.mockReturnValue({
      user: {
        id: '123',
        email: 'test@example.com',
        role: 'USER',
        hasProfile: true,
        firebaseUser: {},
      },
      loading: false,
      error: null,
    });

    render(
      <RouteGuard requireAuth>
        <div>Protected Content</div>
      </RouteGuard>
    );

    expect(screen.getByText('Protected Content')).toBeInTheDocument();
  });

  it('redirects to /onboarding when requireProfile is true and hasProfile is false', () => {
    mockUseAuth.mockReturnValue({
      user: {
        id: '123',
        email: 'test@example.com',
        role: 'USER',
        hasProfile: false,
        firebaseUser: {},
      },
      loading: false,
      error: null,
    });

    render(
      <RouteGuard requireAuth requireProfile>
        <div>Dashboard Content</div>
      </RouteGuard>
    );

    expect(mockReplace).toHaveBeenCalledWith('/onboarding');
  });

  it('allows user with hasProfile to access onboarding in edit mode', () => {
    mockSearchParams.set('mode', 'edit');
    
    mockUseAuth.mockReturnValue({
      user: {
        id: '123',
        email: 'test@example.com',
        role: 'USER',
        hasProfile: true,
        firebaseUser: {},
      },
      loading: false,
      error: null,
    });

    

    render(
      <RouteGuard requireAuth>
        <div>Onboarding Edit Content</div>
      </RouteGuard>
    );

    expect(screen.getByText('Onboarding Edit Content')).toBeInTheDocument();
    expect(mockReplace).not.toHaveBeenCalled();
  });

  it('redirects user with hasProfile from onboarding to dashboard when not in edit mode', () => {
    mockUseAuth.mockReturnValue({
      user: {
        id: '123',
        email: 'test@example.com',
        role: 'USER',
        hasProfile: true,
        firebaseUser: {},
      },
      loading: false,
      error: null,
    });

    

    render(
      <RouteGuard requireAuth>
        <div>Onboarding Content</div>
      </RouteGuard>
    );

    expect(mockReplace).toHaveBeenCalledWith('/dashboard');
  });
});