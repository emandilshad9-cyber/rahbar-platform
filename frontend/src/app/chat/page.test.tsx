import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ChatPage from "./page";
import * as chatApi from "@/lib/api/chat";
import { ApiError } from "@/lib/api-client";

const mockReplace = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({
    replace: mockReplace,
    push: jest.fn(),
  }),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => '/',
}));

const mockSignOut = jest.fn();
const mockUseAuth = jest.fn();

jest.mock("@/contexts/AuthContext", () => ({
  useAuth: () => mockUseAuth(),
}));

jest.mock("@/lib/api/chat");

describe("ChatPage", () => {
  beforeEach(() => {
    jest.clearAllMocks();

    Element.prototype.scrollIntoView = jest.fn();

    mockUseAuth.mockReturnValue({
      user: {
        id: "user-123",
        email: "test@example.com",
        role: "USER",
        hasProfile: true,
        firebaseUser: {},
      },
      loading: false,
      error: null,
      signOut: mockSignOut,
    });

    (chatApi.createSession as jest.Mock).mockResolvedValue({
      session_id: "session-123",
      title: null,
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-01T00:00:00Z",
    });
  });

  it("renders chat interface", async () => {
    render(<ChatPage />);

    await waitFor(() => {
      expect(screen.getByText("Shariah Finance Advisor")).toBeInTheDocument();
    });

    expect(screen.getByPlaceholderText(/Ask a question about Shariah finance/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /send/i })).toBeInTheDocument();
  });

  it("displays suggested prompts when chat is empty", async () => {
    render(<ChatPage />);

    await waitFor(() => {
      expect(screen.getByText("Shariah Finance Questions")).toBeInTheDocument();
    });

    expect(screen.getByText(/Is investing in gold permissible in Islam/i)).toBeInTheDocument();
  });

  it("sends message and displays response", async () => {
    const user = userEvent.setup();

    (chatApi.postMessage as jest.Mock).mockResolvedValue({
      message_id: "msg-123",
      session_id: "session-123",
      response: "Gold investment is permissible in Islam.",
      cited_sources: [],
      guard_flags: [],
      llm_model: "gpt-4",
      latency_ms: 1500,
      grounded: true,
      refused: false,
      degraded: false,
      disclaimer: "This is general guidance.",
    });

    render(<ChatPage />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText(/Ask a question about Shariah finance/i)).toBeEnabled();
    });

    const input = screen.getByPlaceholderText(/Ask a question about Shariah finance/i);
    await user.type(input, "Is gold investment halal?");
    await user.click(screen.getByRole("button", { name: /send/i }));

    await waitFor(() => {
      expect(screen.getByText("Gold investment is permissible in Islam.")).toBeInTheDocument();
    });

    expect(chatApi.postMessage).toHaveBeenCalledWith({
      session_id: "session-123",
      query: "Is gold investment halal?",
      asset_filter: null,
    });
  });

  it("displays rate limit message", async () => {
    const user = userEvent.setup();

    const rateLimitError = new ApiError(
      429,
      {
        error: {
          code: "RATE_LIMITED",
          message: "Rate limit exceeded",
          request_id: "req-123",
          details: [],
        },
      },
      60
    );

    (chatApi.postMessage as jest.Mock).mockRejectedValue(rateLimitError);

    render(<ChatPage />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText(/Ask a question about Shariah finance/i)).toBeEnabled();
    });

    const input = screen.getByPlaceholderText(/Ask a question about Shariah finance/i);
    await user.type(input, "Test question");
    await user.click(screen.getByRole("button", { name: /send/i }));

    await waitFor(() => {
      expect(screen.getByText("Rate Limit Reached")).toBeInTheDocument();
      expect(screen.getByText(/Please retry in 60 seconds/i)).toBeInTheDocument();
    });
  });

  it("displays service unavailable message", async () => {
    const user = userEvent.setup();

    const serviceError = new ApiError(
      503,
      {
        error: {
          code: "SERVICE_UNAVAILABLE",
          message: "Service temporarily unavailable",
          request_id: "req-123",
          details: [],
        },
      },
      30
    );

    (chatApi.postMessage as jest.Mock).mockRejectedValue(serviceError);

    render(<ChatPage />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText(/Ask a question about Shariah finance/i)).toBeEnabled();
    });

    const input = screen.getByPlaceholderText(/Ask a question about Shariah finance/i);
    await user.type(input, "Test question");
    await user.click(screen.getByRole("button", { name: /send/i }));

    await waitFor(() => {
      expect(screen.getByText(/Service Unavailable/i)).toBeInTheDocument();
    });
  });

  it("displays citations when available", async () => {
    const user = userEvent.setup();

    (chatApi.postMessage as jest.Mock).mockResolvedValue({
      message_id: "msg-123",
      session_id: "session-123",
      response: "According to Islamic scholars...",
      cited_sources: [
        {
          chunk_id: "chunk-1",
          source_title: "AAOIFI Standard",
          standard_reference: "AAOIFI-21",
          section: "Gold Investment",
          snippet: "Gold is a permissible investment...",
          similarity: "0.95",
          review_status: "VERIFIED",
          shariah_certified: true,
        },
      ],
      guard_flags: [],
      llm_model: "gpt-4",
      latency_ms: 1500,
      grounded: true,
      refused: false,
      degraded: false,
      disclaimer: "General guidance",
    });

    render(<ChatPage />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText(/Ask a question about Shariah finance/i)).toBeEnabled();
    });

    const input = screen.getByPlaceholderText(/Ask a question about Shariah finance/i);
    await user.type(input, "Is gold halal?");
    await user.click(screen.getByRole("button", { name: /send/i }));

    await waitFor(() => {
      expect(screen.getByText("According to Islamic scholars...")).toBeInTheDocument();
    });

    const showCitationsButton = screen.getByRole("button", { name: /show 1 citation/i });
    await user.click(showCitationsButton);

    expect(screen.getByText("AAOIFI Standard")).toBeInTheDocument();
    expect(screen.getByText(/Gold is a permissible investment/i)).toBeInTheDocument();
  });
});