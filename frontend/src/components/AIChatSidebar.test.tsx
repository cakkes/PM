import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { AIChatSidebar } from "@/components/AIChatSidebar";

const board = {
  id: "board_user_1",
  title: "My Project Board",
  columns: [],
  cards: [],
};

describe("AIChatSidebar", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("shows unavailable state when API is disabled", () => {
    render(
      <AIChatSidebar
        apiEnabled={false}
        boardId={null}
        onBoardUpdate={() => undefined}
      />
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Backend API is unavailable");
  });

  it("submits chat and renders assistant response", async () => {
    const onBoardUpdate = vi.fn();
    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        model: "openai/gpt-oss-120b:free",
        assistant_message: "Done.",
        board_updated: false,
        board,
      }),
    } as Response);

    render(
      <AIChatSidebar
        apiEnabled
        boardId="board_user_1"
        onBoardUpdate={onBoardUpdate}
      />
    );
    await userEvent.type(
      screen.getByPlaceholderText("Ask AI to update your board..."),
      "Move a card"
    );
    await userEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("Done.")).toBeInTheDocument();
    expect(onBoardUpdate).toHaveBeenCalledTimes(1);
    expect(global.fetch).toHaveBeenCalledWith(
      "/api/ai/chat",
      expect.objectContaining({
        method: "POST",
        body: expect.stringContaining('"board_id":"board_user_1"'),
      })
    );
  });

  it("shows an error on failed request", async () => {
    vi.spyOn(global, "fetch").mockRejectedValue(new Error("network"));

    render(
      <AIChatSidebar
        apiEnabled
        boardId="board_user_1"
        onBoardUpdate={() => undefined}
      />
    );
    await userEvent.type(
      screen.getByPlaceholderText("Ask AI to update your board..."),
      "Help"
    );
    await userEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("AI request failed");
  });

  it("submits on Enter key", async () => {
    const onBoardUpdate = vi.fn();
    const fetchSpy = vi.spyOn(global, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        model: "openai/gpt-oss-120b:free",
        assistant_message: "Created board.",
        board_updated: false,
        board,
      }),
    } as Response);

    render(
      <AIChatSidebar
        apiEnabled
        boardId="board_user_1"
        onBoardUpdate={onBoardUpdate}
      />
    );

    const textarea = screen.getByPlaceholderText("Ask AI to update your board...");
    await userEvent.type(textarea, "Create a board");
    await userEvent.keyboard("{Enter}");

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    expect(await screen.findByText("Created board.")).toBeInTheDocument();
  });
});
