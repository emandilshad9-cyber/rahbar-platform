"use client";

import { useState } from "react";
import type { MessageResponse } from "@/types/api";
import { CitationCard } from "./CitationCard";

interface MessageBubbleProps {
  message: MessageResponse;
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const [showCitations, setShowCitations] = useState(false);

  const isUser = message.sender === "USER";

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div className="max-w-2xl rounded-lg bg-blue-600 px-4 py-3 text-white">
          <p className="whitespace-pre-wrap text-sm">{message.content}</p>
        </div>
      </div>
    );
  }

  const hasGuardFlags = message.guard_flags.length > 0;
  const refused = message.guard_flags.includes("REFUSED");
  const outOfScope = message.guard_flags.includes("OUT_OF_SCOPE");

  return (
    <div className="flex justify-start">
      <div className="max-w-3xl space-y-3">
        {hasGuardFlags && (
          <div
            className={`rounded-lg border px-4 py-2 text-sm ${
              refused || outOfScope
                ? "border-amber-300 bg-amber-50 text-amber-900"
                : "border-blue-300 bg-blue-50 text-blue-900"
            }`}
            role="alert"
          >
            {refused && (
              <p className="font-medium">
                This question cannot be answered within Shariah guidelines.
              </p>
            )}
            {outOfScope && (
              <p className="font-medium">
                This question is outside the scope of Islamic finance advisory.
              </p>
            )}
            {message.guard_flags
              .filter((f) => f !== "REFUSED" && f !== "OUT_OF_SCOPE")
              .map((flag) => (
                <p key={flag} className="text-xs">
                  {flag}
                </p>
              ))}
          </div>
        )}

        <div className="rounded-lg border border-gray-200 bg-white px-4 py-3">
          <p className="whitespace-pre-wrap text-sm text-gray-900">{message.content}</p>
        </div>

        {message.cited_sources.length > 0 && (
          <div>
            <button
              onClick={() => setShowCitations(!showCitations)}
              className="text-xs font-medium text-blue-600 hover:underline"
              type="button"
            >
              {showCitations ? "Hide" : "Show"} {message.cited_sources.length} citation
              {message.cited_sources.length !== 1 ? "s" : ""}
            </button>

            {showCitations && (
              <div className="mt-2 space-y-2">
                {message.cited_sources.map((source, index) => (
                  <CitationCard key={source.chunk_id} source={source} index={index} />
                ))}
              </div>
            )}
          </div>
        )}

        <div className="flex items-center gap-3 text-xs text-gray-500">
          {message.llm_model && <span>Model: {message.llm_model}</span>}
          {message.latency_ms !== null && <span>{message.latency_ms}ms</span>}
        </div>
      </div>
    </div>
  );
}