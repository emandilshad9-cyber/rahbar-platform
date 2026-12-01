/**
 * Tests for RouteGuard component.
 */

import { render, screen } from '@testing-library/react';
import { RouteGuard } from './RouteGuard';

// Mock next/navigation
const mockReplace = jest.fn();
jest.mock('next/navigation', () => ({
  useRouter: () => ({
    replace: mockReplace,
    push: jest.fn(),
  }),
}));

// Mock useAuth hook
const mockUseAuth = jest.fn();
jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
}));

describe('RouteGuard', () => {
  beforeEach(() => {
    jest.clearAllMocks();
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
});
