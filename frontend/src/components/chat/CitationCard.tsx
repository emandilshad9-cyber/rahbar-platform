"use client";

import type { CitedSource } from "@/types/api";

interface CitationCardProps {
  source: CitedSource;
  index: number;
}

export function CitationCard({ source, index }: CitationCardProps) {
  return (
    <div className="rounded border border-gray-200 bg-white p-3 text-xs">
      <div className="mb-2 flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-blue-100 text-blue-700 font-medium">
            {index + 1}
          </span>
          <span className="font-medium text-gray-900">{source.source_title}</span>
        </div>
        {source.shariah_certified && (
          <span className="rounded bg-green-100 px-2 py-0.5 text-green-800 font-medium">
            Certified
          </span>
        )}
      </div>
      <div className="mb-2 space-y-1 text-gray-600">
        <div>
          <span className="font-medium">Reference:</span> {source.standard_reference}
        </div>
        <div>
          <span className="font-medium">Section:</span> {source.section}
        </div>
      </div>
      <div className="mb-2 rounded bg-gray-50 p-2 text-gray-700 italic">
        {source.snippet}
      </div>
      <div className="flex items-center justify-between text-gray-500">
        <span>Similarity: {source.similarity}</span>
        <span>Status: {source.review_status}</span>
      </div>
    </div>
  );
}