import {
  boardContextFromPayload,
  boardDataFromPayload,
  boardPayloadFromData,
  moveCard,
  type ApiBoardPayload,
  type Column,
} from "@/lib/kanban";

describe("moveCard", () => {
  const baseColumns: Column[] = [
    { id: "col-a", title: "A", cardIds: ["card-1", "card-2"] },
    { id: "col-b", title: "B", cardIds: ["card-3"] },
  ];

  it("reorders cards in the same column", () => {
    const result = moveCard(baseColumns, "card-2", "card-1");
    expect(result[0].cardIds).toEqual(["card-2", "card-1"]);
  });

  it("moves cards to another column", () => {
    const result = moveCard(baseColumns, "card-2", "card-3");
    expect(result[0].cardIds).toEqual(["card-1"]);
    expect(result[1].cardIds).toEqual(["card-2", "card-3"]);
  });

  it("drops cards to the end of a column", () => {
    const result = moveCard(baseColumns, "card-1", "col-b");
    expect(result[0].cardIds).toEqual(["card-2"]);
    expect(result[1].cardIds).toEqual(["card-3", "card-1"]);
  });
});

describe("board payload mapping", () => {
  const payload: ApiBoardPayload = {
    schema_version: "1.0",
    user: {
      id: "user_1",
      username: "user",
    },
    board: {
      id: "board_user_1",
      title: "My Project Board",
      columns: [
        { id: "col_b", title: "B", position: 1 },
        { id: "col_a", title: "A", position: 0 },
        { id: "col_c", title: "C", position: 2 },
        { id: "col_d", title: "D", position: 3 },
        { id: "col_e", title: "E", position: 4 },
      ],
      cards: [
        { id: "card_2", column_id: "col_a", title: "Two", details: "", position: 1 },
        { id: "card_1", column_id: "col_a", title: "One", details: "", position: 0 },
      ],
    },
  };

  it("maps api payload into ordered board data", () => {
    const board = boardDataFromPayload(payload);
    expect(board.columns[0].id).toBe("col_a");
    expect(board.columns[0].cardIds).toEqual(["card_1", "card_2"]);
  });

  it("maps board data back to payload using context", () => {
    const board = boardDataFromPayload(payload);
    const mapped = boardPayloadFromData(board, boardContextFromPayload(payload));
    expect(mapped.schema_version).toBe("1.0");
    expect(mapped.board.id).toBe("board_user_1");
    expect(mapped.board.cards[0].position).toBe(0);
    expect(mapped.board.cards[1].position).toBe(1);
  });
});
