"use client";

import { FormEvent, KeyboardEvent, useMemo, useState } from "react";
import type { ApiAIChatResponse } from "@/lib/kanban";

type ChatRole = "user" | "assistant";

type ChatMessage = {
  role: ChatRole;
  content: string;
};

type AIChatSidebarProps = {
  apiEnabled: boolean;
  boardId: string | null;
  onBoardUpdate: (response: ApiAIChatResponse) => void;
};

export const AIChatSidebar = ({ apiEnabled, boardId, onBoardUpdate }: AIChatSidebarProps) => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  const canSend = apiEnabled && !isLoading && input.trim().length > 0;

  const history = useMemo(
    () =>
      messages.map((message) => ({
        role: message.role,
        content: message.content,
      })),
    [messages]
  );

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const prompt = input.trim();
    if (!prompt || isLoading) {
      return;
    }

    const nextMessages = [...messages, { role: "user" as const, content: prompt }];
    setMessages(nextMessages);
    setInput("");
    setIsLoading(true);
    setError("");

    try {
      const response = await fetch("/api/ai/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ message: prompt, history, board_id: boardId }),
      });
      if (!response.ok) {
        throw new Error(`Unexpected status ${response.status}`);
      }
      const payload = (await response.json()) as ApiAIChatResponse;
      setMessages((current) => [
        ...current,
        { role: "assistant", content: payload.assistant_message },
      ]);
      onBoardUpdate(payload);
    } catch {
      setError("AI request failed. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleTextareaKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key !== "Enter" || event.shiftKey) {
      return;
    }
    if (!canSend) {
      return;
    }
    event.preventDefault();
    const form = event.currentTarget.form;
    form?.requestSubmit();
  };

  return (
    <aside className="rounded-3xl border border-[var(--stroke)] bg-white/85 p-5 shadow-[var(--shadow)] backdrop-blur">
      <p className="text-xs font-semibold uppercase tracking-[0.25em] text-[var(--gray-text)]">
        AI Assistant
      </p>
      <h2 className="mt-2 font-display text-2xl font-semibold text-[var(--navy-dark)]">
        Chat
      </h2>
      <p className="mt-2 text-sm text-[var(--gray-text)]">
        Ask to create, edit, or move cards.
      </p>
      {!apiEnabled ? (
        <p className="mt-3 text-xs font-semibold text-[var(--secondary-purple)]" role="alert">
          Backend API is unavailable for AI chat.
        </p>
      ) : null}
      {error ? (
        <p className="mt-3 text-xs font-semibold text-[var(--secondary-purple)]" role="alert">
          {error}
        </p>
      ) : null}

      <div className="mt-5 max-h-[420px] space-y-3 overflow-y-auto pr-1" data-testid="ai-chat-messages">
        {messages.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-[var(--stroke)] px-3 py-4 text-xs font-semibold uppercase tracking-[0.15em] text-[var(--gray-text)]">
            No messages yet.
          </div>
        ) : null}
        {messages.map((message, index) => (
          <article
            key={`${message.role}-${index}`}
            className={
              message.role === "user"
                ? "ml-6 rounded-2xl bg-[var(--primary-blue)] px-4 py-3 text-sm text-white"
                : "mr-6 rounded-2xl bg-[var(--surface)] px-4 py-3 text-sm text-[var(--navy-dark)]"
            }
            data-testid={`ai-msg-${message.role}`}
          >
            {message.content}
          </article>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="mt-4 space-y-3">
        <textarea
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={handleTextareaKeyDown}
          rows={4}
          placeholder="Ask AI to update your board..."
          className="w-full resize-none rounded-2xl border border-[var(--stroke)] bg-white px-3 py-2 text-sm text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
        />
        <button
          type="submit"
          disabled={!canSend}
          className="w-full rounded-full bg-[var(--secondary-purple)] px-4 py-3 text-xs font-semibold uppercase tracking-wide text-white transition enabled:hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isLoading ? "Sending..." : "Send"}
        </button>
      </form>
    </aside>
  );
};
