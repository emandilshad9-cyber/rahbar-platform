/**
 * Tests for Login page.
 */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import LoginPage from './page';

// Mock next/navigation
const mockReplace = jest.fn();
jest.mock('next/navigation', () => ({
  useRouter: () => ({
    replace: mockReplace,
    push: jest.fn(),
  }),
}));

// Mock useAuth hook
const mockSignInWithGoogle = jest.fn();
const mockSignInWithEmail = jest.fn();
const mockUseAuth = jest.fn();

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
}));

describe('LoginPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockUseAuth.mockReturnValue({
      user: null,
      loading: false,
      error: null,
      signInWithGoogle: mockSignInWithGoogle,
      signInWithEmail: mockSignInWithEmail,
    });
  });

  it('renders sign in form when not authenticated', () => {
    render(<LoginPage />);

    expect(screen.getByRole('heading', { name: /welcome to rahbar/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^sign in$/i })).toBeInTheDocument();
  });

  it('shows loading state', () => {
    mockUseAuth.mockReturnValue({
      user: null,
      loading: true,
      error: null,
      signInWithGoogle: mockSignInWithGoogle,
      signInWithEmail: mockSignInWithEmail,
    });

    render(<LoginPage />);

    expect(screen.getByText('Loading...')).toBeInTheDocument();
  });

  it('displays error message when auth fails', () => {
    mockUseAuth.mockReturnValue({
      user: null,
      loading: false,
      error: new Error('Invalid credentials'),
      signInWithGoogle: mockSignInWithGoogle,
      signInWithEmail: mockSignInWithEmail,
    });

    render(<LoginPage />);

    expect(screen.getByRole('alert')).toHaveTextContent('Invalid credentials');
  });

  it('redirects to dashboard when authenticated with profile', () => {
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
      signInWithGoogle: mockSignInWithGoogle,
      signInWithEmail: mockSignInWithEmail,
    });

    render(<LoginPage />);

    expect(mockReplace).toHaveBeenCalledWith('/dashboard');
  });

  it('redirects to onboarding when authenticated without profile', () => {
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
      signInWithGoogle: mockSignInWithGoogle,
      signInWithEmail: mockSignInWithEmail,
    });

    render(<LoginPage />);

    expect(mockReplace).toHaveBeenCalledWith('/onboarding');
  });

  it('calls signInWithEmail on form submit', async () => {
    mockSignInWithEmail.mockResolvedValue(undefined);
    const user = userEvent.setup();

    render(<LoginPage />);

    await user.type(screen.getByLabelText(/email address/i), 'test@example.com');
    await user.type(screen.getByLabelText(/password/i), 'password123');
    await user.click(screen.getByRole('button', { name: /^sign in$/i }));

    await waitFor(() => {
      expect(mockSignInWithEmail).toHaveBeenCalledWith('test@example.com', 'password123');
    });
  });

  it('shows validation error when email is empty', async () => {
    const user = userEvent.setup();

    render(<LoginPage />);

    await user.type(screen.getByLabelText(/password/i), 'password123');
    await user.click(screen.getByRole('button', { name: /^sign in$/i }));

    expect(screen.getByRole('alert')).toHaveTextContent('Email is required');
  });
});
