'use client';

export const dynamic = 'force-dynamic';


import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { RouteGuard } from "@/components/auth";
import { MessageBubble, SuggestedPrompts } from "@/components/chat";
import { useAuth } from "@/contexts/AuthContext";
import { ApiError } from "@/lib/api-client";
import { createSession, postMessage } from "@/lib/api";
import type { MessageResponse } from "@/types/api";

export default function ChatPage() {
  const router = useRouter();
  const { user, signOut } = useAuth();

  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<MessageResponse[]>([]);
  const [inputValue, setInputValue] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [rateLimitMessage, setRateLimitMessage] = useState<string | null>(null);
  const [serviceUnavailableMessage, setServiceUnavailableMessage] = useState<string | null>(
    null
  );

  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const initializeSession = useCallback(async () => {
    try {
      const session = await createSession({ title: null });
      setSessionId(session.session_id);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.body.error.code === "PROFILE_REQUIRED") {
          router.replace("/onboarding");
          return;
        }
      }
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to initialize chat session"
      );
    }
  }, [router]);

  useEffect(() => {
    void initializeSession();
  }, [initializeSession]);

  const handleSendMessage = useCallback(
    async (query: string) => {
      if (!sessionId || !query.trim() || isLoading) return;

      setIsLoading(true);
      setErrorMessage(null);
      setRateLimitMessage(null);
      setServiceUnavailableMessage(null);

      const userMessage: MessageResponse = {
        message_id: `temp-${Date.now()}-${Math.random()}`,

        sender: "USER",
        content: query,
        cited_sources: [],
        guard_flags: [],
        llm_model: null,
        latency_ms: null,
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, userMessage]);
      setInputValue("");

      try {
        const response = await postMessage({
          session_id: sessionId,
          query: query,
          asset_filter: null,
        });

        const assistantMessage: MessageResponse = {
          message_id: response.message_id,
          sender: "ASSISTANT",
          content: response.response,
          cited_sources: response.cited_sources,
          guard_flags: response.guard_flags,
          llm_model: response.llm_model,
          latency_ms: response.latency_ms,
          created_at: new Date().toISOString(),
        };

        setMessages((prev) => [...prev, assistantMessage]);
      } catch (err) {
        if (err instanceof ApiError) {
          if (err.body.error.code === "PROFILE_REQUIRED") {
            router.replace("/onboarding");
            return;
          }

          if (err.isRateLimited) {
            const waitText = err.retryAfter
              ? ` Please retry in ${err.retryAfter} seconds.`
              : " Please retry shortly.";
            setRateLimitMessage(`Rate limit reached.${waitText}`);
          } else if (err.isServiceUnavailable) {
            const waitText = err.retryAfter
              ? ` Service will be back in approximately ${err.retryAfter} seconds.`
              : " Service is temporarily unavailable.";
            setServiceUnavailableMessage(waitText);
          } else {
            setErrorMessage(err.body.error.message);
          }
        } else {
          setErrorMessage(
            err instanceof Error ? err.message : "Failed to send message"
          );
        }

        setMessages((prev) => prev.slice(0, -1));
      } finally {
        setIsLoading(false);
      }
    },
    [sessionId, isLoading, router]
  );

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void handleSendMessage(inputValue);
  };

  const handlePromptSelect = (prompt: string) => {
    setInputValue(prompt);
  };

  const handleSignOut = async () => {
    await signOut();
  };

  return (
    <RouteGuard requireAuth requireProfile>
      <div className="flex h-screen flex-col bg-gray-50">
        <header className="border-b border-gray-200 bg-white px-6 py-4">
          <div className="mx-auto flex max-w-5xl items-center justify-between">
            <div>
              <h1 className="text-xl font-bold text-gray-900">Shariah Finance Advisor</h1>
              <p className="text-xs text-gray-500">
                Ask questions about Islamic finance principles
              </p>
            </div>
            <div className="flex items-center gap-4">
              <Link
                href="/dashboard"
                className="text-sm text-blue-600 hover:underline"
              >
                Back to Dashboard
              </Link>
              <span className="text-sm text-gray-600">{user?.email ?? "User"}</span>
              <button
                onClick={handleSignOut}
                className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-100"
                type="button"
              >
                Sign out
              </button>
            </div>
          </div>
        </header>

        <div className="flex-1 overflow-y-auto px-6 py-6">
          <div className="mx-auto max-w-4xl space-y-6">
            {rateLimitMessage && (
              <div
                role="alert"
                className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900"
              >
                <p className="font-medium">Rate Limit Reached</p>
                <p>{rateLimitMessage}</p>
              </div>
            )}

            {serviceUnavailableMessage && (
              <div
                role="alert"
                className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-900"
              >
                <p className="font-medium">Service Unavailable</p>
                <p>{serviceUnavailableMessage}</p>
              </div>
            )}

            {errorMessage && (
              <div
                role="alert"
                className="flex items-center justify-between rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-900"
              >
                <span>{errorMessage}</span>
                <button
                  type="button"
                  onClick={() => setErrorMessage(null)}
                  className="text-xs font-medium underline"
                >
                  Dismiss
                </button>
              </div>
            )}

            {messages.length === 0 && !isLoading && (
              <SuggestedPrompts onSelectPrompt={handlePromptSelect} />
            )}

            {messages.map((message) => (
              <MessageBubble key={message.message_id} message={message} />
            ))}

            {isLoading && (
              <div className="flex justify-start">
                <div className="max-w-2xl rounded-lg border border-gray-200 bg-white px-4 py-3">
                  <div className="flex items-center gap-2 text-sm text-gray-600">
                    <div className="h-2 w-2 animate-bounce rounded-full bg-gray-400" />
                    <div className="h-2 w-2 animate-bounce rounded-full bg-gray-400 delay-75" />
                    <div className="h-2 w-2 animate-bounce rounded-full bg-gray-400 delay-150" />
                    <span>Analyzing sources...</span>
                  </div>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        </div>

        <div className="border-t border-gray-200 bg-white px-6 py-4">
          <form onSubmit={handleSubmit} className="mx-auto max-w-4xl">
            <div className="flex gap-3">
              <input
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                placeholder="Ask a question about Shariah finance..."
                disabled={isLoading || !sessionId}
                className="flex-1 rounded-lg border border-gray-300 px-4 py-3 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
              />
              <button
                type="submit"
                disabled={isLoading || !sessionId || !inputValue.trim()}
                className="rounded-lg bg-blue-600 px-6 py-3 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isLoading ? "Sending..." : "Send"}
              </button>
            </div>
          </form>
        </div>
      </div>
    </RouteGuard>
  );
}