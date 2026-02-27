"use client";

import { ChangeEvent, useEffect, useMemo, useRef, useState } from "react";
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  useSensor,
  useSensors,
  closestCorners,
  type DragEndEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { KanbanColumn } from "@/components/KanbanColumn";
import { KanbanCardPreview } from "@/components/KanbanCardPreview";
import {
  type ApiAIChatResponse,
  type ApiBoardSummary,
  type ApiBoardsResponse,
  boardContextFromPayload,
  boardDataFromPayload,
  boardPayloadFromData,
  createId,
  initialData,
  moveCard,
  type ApiBoardPayload,
  type BoardContext,
  type BoardData,
} from "@/lib/kanban";
import { AIChatSidebar } from "@/components/AIChatSidebar";

type KanbanBoardProps = {
  onLogout?: () => void;
};

export const KanbanBoard = ({ onLogout }: KanbanBoardProps) => {
  const [board, setBoard] = useState<BoardData>(() => initialData);
  const [activeCardId, setActiveCardId] = useState<string | null>(null);
  const [boardContext, setBoardContext] = useState<BoardContext | null>(null);
  const [boardSummaries, setBoardSummaries] = useState<ApiBoardSummary[]>([]);
  const [selectedBoardId, setSelectedBoardId] = useState<string | null>(null);
  const [isApiConnected, setIsApiConnected] = useState(false);
  const [syncError, setSyncError] = useState("");

  const saveAbortControllerRef = useRef<AbortController | null>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: 6 },
    })
  );

  const cardsById = useMemo(() => board.cards, [board.cards]);

  const upsertBoardSummary = (id: string, title: string) => {
    setBoardSummaries((current) => {
      const existingIndex = current.findIndex((item) => item.id === id);
      if (existingIndex === -1) {
        return [{ id, title }, ...current];
      }
      const next = [...current];
      next[existingIndex] = { id, title };
      return next;
    });
  };

  useEffect(() => {
    let canceled = false;

    const loadBoard = async () => {
      try {
        const response = await fetch("/api/board");
        if (!response.ok) {
          throw new Error(`Unexpected status ${response.status}`);
        }
        const payload = (await response.json()) as ApiBoardPayload;
        const boardsResponse = await fetch("/api/boards");
        if (!boardsResponse.ok) {
          throw new Error(`Unexpected status ${boardsResponse.status}`);
        }
        const boardsPayload = (await boardsResponse.json()) as ApiBoardsResponse;
        if (canceled) {
          return;
        }
        setBoard(boardDataFromPayload(payload));
        setBoardContext(boardContextFromPayload(payload));
        setBoardSummaries(boardsPayload.boards);
        setSelectedBoardId(payload.board.id);
        setIsApiConnected(true);
        setSyncError("");
      } catch {
        if (canceled) {
          return;
        }
        setIsApiConnected(false);
        setBoardSummaries([]);
        setSelectedBoardId(null);
        setSyncError("API unavailable. Running with local demo data.");
      }
    };

    void loadBoard();
    return () => {
      canceled = true;
    };
  }, []);

  const persistBoard = async (next: BoardData, previous: BoardData) => {
    if (!isApiConnected || !boardContext) {
      return;
    }

    saveAbortControllerRef.current?.abort();
    const controller = new AbortController();
    saveAbortControllerRef.current = controller;

    try {
      const payload = boardPayloadFromData(next, boardContext);
      const response = await fetch("/api/board", {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      if (!response.ok) {
        throw new Error(`Unexpected status ${response.status}`);
      }
      const saved = (await response.json()) as ApiBoardPayload;
      if (controller.signal.aborted) return;
      setBoard(boardDataFromPayload(saved));
      setBoardContext(boardContextFromPayload(saved));
      setSelectedBoardId(saved.board.id);
      upsertBoardSummary(saved.board.id, saved.board.title);
      setSyncError("");
    } catch {
      if (controller.signal.aborted) return;
      setBoard(previous);
      setSyncError("Unable to save board changes. Restored previous state.");
    }
  };

  const handleSelectBoard = async (event: ChangeEvent<HTMLSelectElement>) => {
    const nextBoardId = event.target.value;
    if (!nextBoardId || !isApiConnected) {
      return;
    }
    const previousBoardId = selectedBoardId;
    setSelectedBoardId(nextBoardId);
    try {
      const response = await fetch(
        `/api/board?board_id=${encodeURIComponent(nextBoardId)}`
      );
      if (!response.ok) {
        throw new Error(`Unexpected status ${response.status}`);
      }
      const payload = (await response.json()) as ApiBoardPayload;
      setBoard(boardDataFromPayload(payload));
      setBoardContext(boardContextFromPayload(payload));
      setSyncError("");
    } catch {
      setSelectedBoardId(previousBoardId);
      setSyncError("Unable to load selected board.");
    }
  };

  const applyOptimisticUpdate = (update: (current: BoardData) => BoardData) => {
    const previous = board;
    const next = update(previous);
    setBoard(next);
    void persistBoard(next, previous);
  };

  const handleDragStart = (event: DragStartEvent) => {
    setActiveCardId(event.active.id as string);
  };

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    setActiveCardId(null);

    if (!over || active.id === over.id) {
      return;
    }

    applyOptimisticUpdate((current) => ({
      ...current,
      columns: moveCard(current.columns, active.id as string, over.id as string),
    }));
  };

  const handleRenameColumn = (columnId: string, title: string) => {
    applyOptimisticUpdate((current) => ({
      ...current,
      columns: current.columns.map((column) =>
        column.id === columnId ? { ...column, title } : column
      ),
    }));
  };

  const handleAddCard = (columnId: string, title: string, details: string) => {
    const id = createId("card");
    applyOptimisticUpdate((current) => ({
      ...current,
      cards: {
        ...current.cards,
        [id]: { id, title, details: details || "No details yet." },
      },
      columns: current.columns.map((column) =>
        column.id === columnId
          ? { ...column, cardIds: [...column.cardIds, id] }
          : column
      ),
    }));
  };

  const handleDeleteCard = (columnId: string, cardId: string) => {
    applyOptimisticUpdate((current) => {
      return {
        ...current,
        cards: Object.fromEntries(
          Object.entries(current.cards).filter(([id]) => id !== cardId)
        ),
        columns: current.columns.map((column) =>
          column.id === columnId
            ? {
                ...column,
                cardIds: column.cardIds.filter((id) => id !== cardId),
              }
            : column
        ),
      };
    });
  };

  const handleUpdateCard = (cardId: string, title: string, details: string) => {
    applyOptimisticUpdate((current) => {
      const existing = current.cards[cardId];
      if (!existing) {
        return current;
      }
      return {
        ...current,
        cards: {
          ...current.cards,
          [cardId]: {
            ...existing,
            title,
            details: details || "No details yet.",
          },
        },
      };
    });
  };

  const activeCard = activeCardId ? cardsById[activeCardId] : null;

  const handleAIResponse = (response: ApiAIChatResponse) => {
    if (!response.board_updated || !boardContext) {
      return;
    }
    const nextPayload: ApiBoardPayload = {
      schema_version: boardContext.schemaVersion,
      user: boardContext.user,
      board: response.board,
    };
    setBoard(boardDataFromPayload(nextPayload));
    setBoardContext(boardContextFromPayload(nextPayload));
    setSelectedBoardId(nextPayload.board.id);
    upsertBoardSummary(nextPayload.board.id, nextPayload.board.title);
    setSyncError("");
  };

  return (
    <div className="relative overflow-hidden">
      <div className="pointer-events-none absolute left-0 top-0 h-[420px] w-[420px] -translate-x-1/3 -translate-y-1/3 rounded-full bg-[radial-gradient(circle,_rgba(32,157,215,0.25)_0%,_rgba(32,157,215,0.05)_55%,_transparent_70%)]" />
      <div className="pointer-events-none absolute bottom-0 right-0 h-[520px] w-[520px] translate-x-1/4 translate-y-1/4 rounded-full bg-[radial-gradient(circle,_rgba(117,57,145,0.18)_0%,_rgba(117,57,145,0.05)_55%,_transparent_75%)]" />

      <main className="relative mx-auto flex min-h-screen max-w-[1500px] flex-col gap-10 px-6 pb-16 pt-12">
        <header className="flex flex-col gap-6 rounded-[32px] border border-[var(--stroke)] bg-white/80 p-8 shadow-[var(--shadow)] backdrop-blur">
          <div className="flex flex-wrap items-start justify-between gap-6">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.35em] text-[var(--gray-text)]">
                Multi Board Kanban
              </p>
              <h1 className="mt-3 font-display text-4xl font-semibold text-[var(--navy-dark)]">
                Kanban Studio
              </h1>
              <p className="mt-3 max-w-xl text-sm leading-6 text-[var(--gray-text)]">
                Keep momentum visible. Rename columns, drag cards between stages,
                and capture quick notes without getting buried in settings.
              </p>
            </div>
            <div className="rounded-2xl border border-[var(--stroke)] bg-[var(--surface)] px-5 py-4">
              <p className="text-xs font-semibold uppercase tracking-[0.25em] text-[var(--gray-text)]">
                Focus
              </p>
              <p className="mt-2 text-lg font-semibold text-[var(--primary-blue)]">
                Multiple boards. Five columns each.
              </p>
              {isApiConnected && boardSummaries.length > 0 ? (
                <label className="mt-4 block">
                  <span className="text-xs font-semibold uppercase tracking-[0.2em] text-[var(--gray-text)]">
                    Board
                  </span>
                  <select
                    aria-label="Board selector"
                    className="mt-2 w-full rounded-xl border border-[var(--stroke)] bg-white px-3 py-2 text-sm text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
                    value={selectedBoardId ?? ""}
                    onChange={handleSelectBoard}
                  >
                    {boardSummaries.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.title}
                      </option>
                    ))}
                  </select>
                </label>
              ) : null}
              {syncError ? (
                <p className="mt-2 text-xs font-semibold text-[var(--secondary-purple)]" role="alert">
                  {syncError}
                </p>
              ) : null}
              {onLogout ? (
                <button
                  type="button"
                  onClick={onLogout}
                  className="mt-4 rounded-full bg-[var(--secondary-purple)] px-4 py-2 text-xs font-semibold uppercase tracking-wide text-white transition hover:brightness-110"
                >
                  Log out
                </button>
              ) : null}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            {board.columns.map((column) => (
              <div
                key={column.id}
                className="flex items-center gap-2 rounded-full border border-[var(--stroke)] px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-[var(--navy-dark)]"
              >
                <span className="h-2 w-2 rounded-full bg-[var(--accent-yellow)]" />
                {column.title}
              </div>
            ))}
          </div>
        </header>

        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
          <DndContext
            sensors={sensors}
            collisionDetection={closestCorners}
            onDragStart={handleDragStart}
            onDragEnd={handleDragEnd}
          >
            <section className="grid gap-6 lg:grid-cols-5">
              {board.columns.map((column) => (
                <KanbanColumn
                  key={column.id}
                  column={column}
                  cards={column.cardIds.map((cardId) => board.cards[cardId])}
                  onRename={handleRenameColumn}
                  onAddCard={handleAddCard}
                  onUpdateCard={handleUpdateCard}
                  onDeleteCard={handleDeleteCard}
                />
              ))}
            </section>
            <DragOverlay>
              {activeCard ? (
                <div className="w-[260px]">
                  <KanbanCardPreview card={activeCard} />
                </div>
              ) : null}
            </DragOverlay>
          </DndContext>

          <AIChatSidebar
            apiEnabled={isApiConnected}
            boardId={selectedBoardId}
            onBoardUpdate={handleAIResponse}
          />
        </div>
      </main>
    </div>
  );
};
