import { expect, test, type Page } from "@playwright/test";

const login = async (page: Page) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("user");
  await page.getByLabel("Password").fill("password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
};

test("loads the kanban board", async ({ page }) => {
  await login(page);
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(5);
});

test("adds a card to a column", async ({ page }) => {
  await login(page);
  const firstColumn = page.locator('[data-testid^="column-"]').first();
  await firstColumn.getByRole("button", { name: /add a card/i }).click();
  await firstColumn.getByPlaceholder("Card title").fill("Playwright card");
  await firstColumn.getByPlaceholder("Details").fill("Added via e2e.");
  await firstColumn.getByRole("button", { name: /add card/i }).click();
  await expect(firstColumn.getByText("Playwright card")).toBeVisible();
});

test("edits a card", async ({ page }) => {
  await login(page);
  const card = page.getByTestId("card-card-1");
  await card.getByRole("button", { name: /edit align roadmap themes/i }).click();
  await card.getByLabel(/edit title for align roadmap themes/i).fill("Playwright edited title");
  await card.getByLabel(/edit details for align roadmap themes/i).fill("Playwright edited details");
  await card.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Playwright edited title")).toBeVisible();
  await expect(page.getByText("Playwright edited details")).toBeVisible();
});

test("moves a card between columns", async ({ page }) => {
  await login(page);
  const card = page.getByTestId("card-card-1");
  const targetColumn = page.getByTestId("column-col-review");
  const cardBox = await card.boundingBox();
  const columnBox = await targetColumn.boundingBox();
  if (!cardBox || !columnBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }

  await page.mouse.move(
    cardBox.x + cardBox.width / 2,
    cardBox.y + cardBox.height / 2
  );
  await page.mouse.down();
  await page.mouse.move(
    columnBox.x + columnBox.width / 2,
    columnBox.y + 120,
    { steps: 12 }
  );
  await page.mouse.up();
  await expect(targetColumn.getByTestId("card-card-1")).toBeVisible();
});

test("rejects invalid credentials", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("bad");
  await page.getByLabel("Password").fill("creds");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Invalid username or password." })).toBeVisible();
});

test("logs out to the sign-in screen", async ({ page }) => {
  await login(page);
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("chat applies AI board update", async ({ page }) => {
  await page.route("**/api/board", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        schema_version: "1.0",
        user: { id: "user_1", username: "user" },
        board: {
          id: "board_user_1",
          title: "My Project Board",
          columns: [
            { id: "col-backlog", title: "Backlog", position: 0 },
            { id: "col-discovery", title: "Discovery", position: 1 },
            { id: "col-progress", title: "In Progress", position: 2 },
            { id: "col-review", title: "Review", position: 3 },
            { id: "col-done", title: "Done", position: 4 },
          ],
          cards: [],
        },
      }),
    });
  });

  await page.route("**/api/boards", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        boards: [{ id: "board_user_1", title: "My Project Board" }],
      }),
    });
  });

  await page.route("**/api/ai/chat", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        model: "openai/gpt-oss-120b:free",
        assistant_message: "Renamed Backlog to Ideas.",
        board_updated: true,
        board: {
          id: "board_user_1",
          title: "My Project Board",
          columns: [
            { id: "col-backlog", title: "Ideas", position: 0 },
            { id: "col-discovery", title: "Discovery", position: 1 },
            { id: "col-progress", title: "In Progress", position: 2 },
            { id: "col-review", title: "Review", position: 3 },
            { id: "col-done", title: "Done", position: 4 },
          ],
          cards: [],
        },
      }),
    });
  });

  await page.route("**/api/ai/status", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        chat_ready: true,
        status: "chat ready",
        checks: [],
        alternative_methods: [],
      }),
    });
  });

  await login(page);
  await page.getByPlaceholder("Ask AI to update your board...").fill("Rename Backlog to Ideas.");
  await page.getByRole("button", { name: "Send" }).click();

  await expect(page.getByText("Renamed Backlog to Ideas.")).toBeVisible();
  await expect(page.getByLabel("Column title").first()).toHaveValue("Ideas");
});
