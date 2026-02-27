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
    const fetchSpy = vi.spyOn(global, "fetch").mockImplementation((input) => {
      if (input === "/api/ai/status") {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            chat_ready: true,
            status: "chat ready",
            checks: [],
            alternative_methods: [],
          }),
        } as Response);
      }
      if (input === "/api/ai/chat") {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            model: "openai/gpt-oss-120b:free",
            assistant_message: "Done.",
            board_updated: false,
            board,
          }),
        } as Response);
      }
      return Promise.reject(new Error("unexpected fetch path"));
    });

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
    expect(await screen.findByText("chat ready")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("Done.")).toBeInTheDocument();
    expect(screen.getByText("Provider in use: OpenRouter")).toBeInTheDocument();
    expect(onBoardUpdate).toHaveBeenCalledTimes(1);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/ai/chat",
      expect.objectContaining({
        method: "POST",
        body: expect.stringContaining('"board_id":"board_user_1"'),
      })
    );
  });

  it("shows an error on failed request", async () => {
    vi.spyOn(global, "fetch").mockImplementation((input) => {
      if (input === "/api/ai/status") {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            chat_ready: true,
            status: "chat ready",
            checks: [],
            alternative_methods: [],
          }),
        } as Response);
      }
      if (input === "/api/ai/chat") {
        return Promise.reject(new Error("network"));
      }
      return Promise.reject(new Error("unexpected fetch path"));
    });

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

    expect(await screen.findByRole("alert")).toHaveTextContent("network");
  });

  it("submits on Enter key", async () => {
    const onBoardUpdate = vi.fn();
    const fetchSpy = vi.spyOn(global, "fetch").mockImplementation((input) => {
      if (input === "/api/ai/status") {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            chat_ready: true,
            status: "chat ready",
            checks: [],
            alternative_methods: [],
          }),
        } as Response);
      }
      if (input === "/api/ai/chat") {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            model: "openai/gpt-oss-120b:free",
            assistant_message: "Created board.",
            board_updated: false,
            board,
          }),
        } as Response);
      }
      return Promise.reject(new Error("unexpected fetch path"));
    });

    render(
      <AIChatSidebar
        apiEnabled
        boardId="board_user_1"
        onBoardUpdate={onBoardUpdate}
      />
    );

    const textarea = screen.getByPlaceholderText("Ask AI to update your board...");
    await userEvent.type(textarea, "Create a board");
    expect(await screen.findByText("chat ready")).toBeInTheDocument();
    await userEvent.keyboard("{Enter}");

    expect(fetchSpy).toHaveBeenCalledTimes(2);
    expect(await screen.findByText("Created board.")).toBeInTheDocument();
  });

  it("shows readiness failure and disables send button", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        chat_ready: false,
        status: "chat not ready",
        checks: [],
        alternative_methods: [],
      }),
    } as Response);

    render(
      <AIChatSidebar
        apiEnabled
        boardId="board_user_1"
        onBoardUpdate={() => undefined}
      />
    );

    expect(await screen.findByRole("alert")).toHaveTextContent("chat not ready");
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  });

  it("shows Claude Haiku provider when anthropic fallback responds", async () => {
    vi.spyOn(global, "fetch").mockImplementation((input) => {
      if (input === "/api/ai/status") {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            chat_ready: true,
            status: "chat ready",
            checks: [],
            alternative_methods: [],
          }),
        } as Response);
      }
      if (input === "/api/ai/chat") {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            model: "anthropic/claude-3-5-haiku-latest",
            assistant_message: "Fallback worked.",
            board_updated: false,
            board,
          }),
        } as Response);
      }
      return Promise.reject(new Error("unexpected fetch path"));
    });

    render(
      <AIChatSidebar
        apiEnabled
        boardId="board_user_1"
        onBoardUpdate={() => undefined}
      />
    );

    await userEvent.type(
      screen.getByPlaceholderText("Ask AI to update your board..."),
      "Try fallback"
    );
    await userEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("Fallback worked.")).toBeInTheDocument();
    expect(screen.getByText("Provider in use: Claude Haiku")).toBeInTheDocument();
  });
});
