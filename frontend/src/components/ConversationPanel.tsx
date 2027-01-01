"use client";

import { useState } from "react";
import type { ChatMessage } from "@/lib/types";

export default function ConversationPanel({
  messages,
  pendingQuestions,
  busy,
  onSend,
  extraControls,
}: {
  messages: ChatMessage[];
  pendingQuestions: string[];
  busy: boolean;
  onSend: (text: string) => void;
  extraControls?: React.ReactNode;
}) {
  const [input, setInput] = useState("");

  const submit = () => {
    const t = input.trim();
    if (!t || busy) return;
    setInput("");
    onSend(t);
  };

  return (
    <div className="flex w-96 shrink-0 flex-col border-r border-zinc-800">
      <div className="flex-1 space-y-3 overflow-y-auto p-3">
        {messages.map((m, i) => (
          <div
            key={i}
            className={`rounded-lg px-3 py-2 text-sm ${
              m.role === "user"
                ? "ml-8 bg-blue-900/40 text-blue-100"
                : m.role === "system"
                  ? "bg-amber-900/30 text-amber-200"
                  : "mr-8 bg-zinc-800/60 text-zinc-200"
            }`}
          >
            {m.content}
          </div>
        ))}
        {pendingQuestions.length > 0 && (
          <div className="rounded-lg border border-amber-800/50 bg-amber-950/30 p-3 text-sm text-amber-200">
            <p className="mb-1 font-medium">Clarification needed:</p>
            <ul className="list-inside list-disc space-y-1">
              {pendingQuestions.map((q, i) => <li key={i}>{q}</li>)}
            </ul>
            <p className="mt-2 text-xs text-amber-300/70">Answer in the input below.</p>
          </div>
        )}
      </div>

      <div className="border-t border-zinc-800 p-3">
        <div className="flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && submit()}
            placeholder={busy ? "Working…" : "Describe a system or change the model…"}
            disabled={busy}
            className="min-w-0 flex-1 rounded-md border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm outline-none focus:border-blue-600"
          />
          <button
            onClick={submit}
            disabled={busy || !input.trim()}
            className="rounded-md bg-blue-600 px-3 py-2 text-sm font-medium hover:bg-blue-500 disabled:opacity-40"
          >
            Send
          </button>
        </div>
        <div className="mt-2 flex items-center gap-2">{extraControls}</div>
      </div>
    </div>
  );
}
