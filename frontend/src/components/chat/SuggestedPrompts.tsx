"use client";

interface SuggestedPromptsProps {
  onSelectPrompt: (prompt: string) => void;
}

const STARTER_PROMPTS = [
  "Is investing in gold permissible in Islam?",
  "What are the conditions for Shariah-compliant investment?",
  "Can I charge interest on loans to family members?",
  "How does Zakat apply to gold holdings?",
];

export function SuggestedPrompts({ onSelectPrompt }: SuggestedPromptsProps) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-6">
      <h2 className="mb-4 text-lg font-semibold text-gray-900">
        Shariah Finance Questions
      </h2>
      <p className="mb-4 text-sm text-gray-600">
        Get guidance on Islamic finance principles backed by authentic sources
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        {STARTER_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            onClick={() => onSelectPrompt(prompt)}
            className="rounded-lg border border-gray-200 bg-gray-50 px-4 py-3 text-left text-sm text-gray-700 transition hover:border-blue-300 hover:bg-blue-50"
            type="button"
          >
            {prompt}
          </button>
        ))}
      </div>
    </div>
  );
}