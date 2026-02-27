export type Card = {
  id: string;
  title: string;
  details: string;
};

export type Column = {
  id: string;
  title: string;
  cardIds: string[];
};

export type BoardData = {
  columns: Column[];
  cards: Record<string, Card>;
};

export type ApiUser = {
  id: string;
  username: string;
};

export type ApiColumn = {
  id: string;
  title: string;
  position: number;
};

export type ApiCard = {
  id: string;
  column_id: string;
  title: string;
  details: string;
  position: number;
};

export type ApiBoardPayload = {
  schema_version: string;
  user: ApiUser;
  board: {
    id: string;
    title: string;
    columns: ApiColumn[];
    cards: ApiCard[];
  };
};

export type ApiBoardSummary = {
  id: string;
  title: string;
};

export type ApiBoardsResponse = {
  boards: ApiBoardSummary[];
};

export type ApiAIChatResponse = {
  model: string;
  assistant_message: string;
  board_updated: boolean;
  board: ApiBoardPayload["board"];
};

export type ApiAIReadinessCheck = {
  name: string;
  ok: boolean;
  detail: string;
  resolved_ips: string[];
};

export type ApiAIStatusResponse = {
  chat_ready: boolean;
  status: string;
  checks: ApiAIReadinessCheck[];
  alternative_methods: string[];
};

export type BoardContext = {
  schemaVersion: string;
  user: ApiUser;
  board: {
    id: string;
    title: string;
  };
};

export const initialData: BoardData = {
  columns: [
    { id: "col-backlog", title: "Backlog", cardIds: ["card-1", "card-2"] },
    { id: "col-discovery", title: "Discovery", cardIds: ["card-3"] },
    {
      id: "col-progress",
      title: "In Progress",
      cardIds: ["card-4", "card-5"],
    },
    { id: "col-review", title: "Review", cardIds: ["card-6"] },
    { id: "col-done", title: "Done", cardIds: ["card-7", "card-8"] },
  ],
  cards: {
    "card-1": {
      id: "card-1",
      title: "Align roadmap themes",
      details: "Draft quarterly themes with impact statements and metrics.",
    },
    "card-2": {
      id: "card-2",
      title: "Gather customer signals",
      details: "Review support tags, sales notes, and churn feedback.",
    },
    "card-3": {
      id: "card-3",
      title: "Prototype analytics view",
      details: "Sketch initial dashboard layout and key drill-downs.",
    },
    "card-4": {
      id: "card-4",
      title: "Refine status language",
      details: "Standardize column labels and tone across the board.",
    },
    "card-5": {
      id: "card-5",
      title: "Design card layout",
      details: "Add hierarchy and spacing for scanning dense lists.",
    },
    "card-6": {
      id: "card-6",
      title: "QA micro-interactions",
      details: "Verify hover, focus, and loading states.",
    },
    "card-7": {
      id: "card-7",
      title: "Ship marketing page",
      details: "Final copy approved and asset pack delivered.",
    },
    "card-8": {
      id: "card-8",
      title: "Close onboarding sprint",
      details: "Document release notes and share internally.",
    },
  },
};

export const boardContextFromPayload = (payload: ApiBoardPayload): BoardContext => ({
  schemaVersion: payload.schema_version,
  user: payload.user,
  board: {
    id: payload.board.id,
    title: payload.board.title,
  },
});

export const boardDataFromPayload = (payload: ApiBoardPayload): BoardData => {
  const cards: Record<string, Card> = {};
  for (const card of payload.board.cards) {
    cards[card.id] = {
      id: card.id,
      title: card.title,
      details: card.details,
    };
  }

  const cardsByColumn = new Map<string, ApiCard[]>();
  for (const card of payload.board.cards) {
    const items = cardsByColumn.get(card.column_id) ?? [];
    items.push(card);
    cardsByColumn.set(card.column_id, items);
  }

  const columns = [...payload.board.columns]
    .sort((a, b) => a.position - b.position)
    .map((column) => ({
      id: column.id,
      title: column.title,
      cardIds: (cardsByColumn.get(column.id) ?? [])
        .sort((a, b) => a.position - b.position)
        .map((card) => card.id),
    }));

  return { columns, cards };
};

export const boardPayloadFromData = (
  board: BoardData,
  context: BoardContext
): ApiBoardPayload => {
  const columns: ApiColumn[] = board.columns.map((column, position) => ({
    id: column.id,
    title: column.title,
    position,
  }));

  const cards: ApiCard[] = [];
  board.columns.forEach((column) => {
    column.cardIds.forEach((cardId, position) => {
      const card = board.cards[cardId];
      if (!card) {
        return;
      }
      cards.push({
        id: card.id,
        column_id: column.id,
        title: card.title,
        details: card.details,
        position,
      });
    });
  });

  return {
    schema_version: context.schemaVersion,
    user: context.user,
    board: {
      id: context.board.id,
      title: context.board.title,
      columns,
      cards,
    },
  };
};

const isColumnId = (columns: Column[], id: string) =>
  columns.some((column) => column.id === id);

const findColumnId = (columns: Column[], id: string) => {
  if (isColumnId(columns, id)) {
    return id;
  }
  return columns.find((column) => column.cardIds.includes(id))?.id;
};

export const moveCard = (
  columns: Column[],
  activeId: string,
  overId: string
): Column[] => {
  const activeColumnId = findColumnId(columns, activeId);
  const overColumnId = findColumnId(columns, overId);

  if (!activeColumnId || !overColumnId) {
    return columns;
  }

  const activeColumn = columns.find((column) => column.id === activeColumnId);
  const overColumn = columns.find((column) => column.id === overColumnId);

  if (!activeColumn || !overColumn) {
    return columns;
  }

  const isOverColumn = isColumnId(columns, overId);

  if (activeColumnId === overColumnId) {
    if (isOverColumn) {
      const nextCardIds = activeColumn.cardIds.filter(
        (cardId) => cardId !== activeId
      );
      nextCardIds.push(activeId);
      return columns.map((column) =>
        column.id === activeColumnId
          ? { ...column, cardIds: nextCardIds }
          : column
      );
    }

    const oldIndex = activeColumn.cardIds.indexOf(activeId);
    const newIndex = activeColumn.cardIds.indexOf(overId);

    if (oldIndex === -1 || newIndex === -1 || oldIndex === newIndex) {
      return columns;
    }

    const nextCardIds = [...activeColumn.cardIds];
    nextCardIds.splice(oldIndex, 1);
    nextCardIds.splice(newIndex, 0, activeId);

    return columns.map((column) =>
      column.id === activeColumnId
        ? { ...column, cardIds: nextCardIds }
        : column
    );
  }

  const activeIndex = activeColumn.cardIds.indexOf(activeId);
  if (activeIndex === -1) {
    return columns;
  }

  const nextActiveCardIds = [...activeColumn.cardIds];
  nextActiveCardIds.splice(activeIndex, 1);

  const nextOverCardIds = [...overColumn.cardIds];
  if (isOverColumn) {
    nextOverCardIds.push(activeId);
  } else {
    const overIndex = overColumn.cardIds.indexOf(overId);
    const insertIndex = overIndex === -1 ? nextOverCardIds.length : overIndex;
    nextOverCardIds.splice(insertIndex, 0, activeId);
  }

  return columns.map((column) => {
    if (column.id === activeColumnId) {
      return { ...column, cardIds: nextActiveCardIds };
    }
    if (column.id === overColumnId) {
      return { ...column, cardIds: nextOverCardIds };
    }
    return column;
  });
};

export const createId = (prefix: string) => {
  const randomPart = Math.random().toString(36).slice(2, 8);
  const timePart = Date.now().toString(36);
  return `${prefix}-${randomPart}${timePart}`;
};
