import type { Page } from "@playwright/test";
import type { Scenario } from "./support/fake-api.ts";
import type { FundScenario } from "./support/fake-fund.ts";
import { expect, test } from "./support/fixtures.ts";

// The Home Fund's page, Home's card, quick add and Transactions (docs/home-fund-round/contract.md)
// against the contract double on 25 Nov 2026. Everything here is invented.

const NOW = "2026-11-25T10:00:00+05:30";
const PRICE = /₹\s?(?:99|299|2,999)\b|premium|autopay|free month|30 days/i;
const as = (fund: FundScenario, plan: Scenario["plan"], more: Scenario = {}): Scenario => ({
  authRequired: true, signedIn: true, selfServe: true, emptyLedger: true, connection: "none", fund, ...(plan ? { plan } : {}), ...more,
});

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date(NOW));
});

const left = (page: Page, label = "Left in the Home Fund") => page.getByRole("region", { name: label });
const fits = async (page: Page) =>
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);

test.describe("the payer", () => {
  test.use({ scenario: as("payer", "fund-on") });

  test("sees what's left, how long it may last, and where it went, but never a payee", async ({ page }) => {
    await page.goto("/fund");
    await expect(left(page)).toContainText("₹14,200");
    await expect(left(page)).toContainText("May last about 4 days.");
    await expect(left(page)).toContainText("+ ₹46,000");
    await expect(page.getByText("You and Amma, since 28 Sept 2026")).toBeVisible();
    const where = page.getByRole("region", { name: "Where it went" });
    await expect(where.getByRole("row", { name: /Rent ₹18,000 39%/ })).toBeVisible();
    await expect(where.getByRole("link")).toHaveCount(0);
    await page.getByRole("button", { name: "Show as table" }).click();
    await expect(page.getByRole("row", { name: "October 2026 ₹55,000 ₹78,400" })).toBeVisible();
    await expect(page.getByText("Lulu Hypermarket")).toHaveCount(0);
    await expect(page.getByText("You never see private entries, messages, voice notes or photos.", { exact: false })).toBeVisible();
    await fits(page);
  });

  test("another month changes the month's figures and never what's left now", async ({ page }) => {
    await page.goto("/fund");
    await page.getByLabel("Month", { exact: true }).selectOption({ label: "October 2026" });
    await expect(left(page)).toContainText("Spent in October");
    await expect(left(page)).toContainText("− ₹78,400");
    await expect(left(page)).toContainText("₹14,200");
    await expect(page).toHaveURL(/year=2026&month=10/);
  });

  test("adds a transfer with its foreign amount, fixes it, takes it out and puts it back", async ({ page, api }) => {
    await page.goto("/fund");
    await page.getByRole("button", { name: "Money sent" }).click();
    const card = page.getByRole("region", { name: "Money added" });
    await card.getByLabel("Rupees they got").fill("23000");
    await card.getByLabel("Sent as").fill("1000");
    await card.getByRole("button", { name: "Add", exact: true }).click();
    await expect(card.getByText("Added by you · 1,000 AED")).toBeVisible();
    await expect(left(page)).toContainText("₹37,200");
    expect(api.requests.find((item) => item.path === "/api/v1/fund/topups")?.body).toEqual({
      amount_minor: 2300000, day: "2026-11-25", foreign_amount: "1000.00", foreign_currency: "AED",
    });
    await card.getByRole("button", { name: "Fix the amount added on 25 Nov 2026" }).click();
    await card.getByLabel("Right amount").fill("22000");
    await card.getByRole("button", { name: "Save" }).click();
    await expect(left(page)).toContainText("₹36,200");
    await card.getByRole("button", { name: "Take out ₹22,000 added on 25 Nov 2026" }).click();
    await expect(left(page)).toContainText("₹14,200");
    await card.getByRole("button", { name: "Put it back" }).click();
    await expect(left(page)).toContainText("₹36,200");
    // What the family added is theirs to fix.
    await expect(card.getByRole("button", { name: /19 Oct 2026/ })).toHaveCount(0);
  });

  test("chooses when FinBoy writes to them", async ({ page, api }) => {
    await page.goto("/fund");
    const settings = page.getByRole("region", { name: "Settings" });
    await expect(settings.getByText("Under ₹9,200, a fifth of the last money added")).toBeVisible();
    await settings.getByRole("button", { name: "Change the limit" }).click();
    await settings.getByLabel("Tell me when less than this is left").fill("20000");
    await settings.getByRole("button", { name: "Save" }).click();
    await expect(settings.getByText("Under ₹20,000", { exact: true })).toBeVisible();
    await expect(left(page)).toContainText("Running low");
    await settings.getByRole("button", { name: "Change the limit" }).click();
    await settings.getByRole("button", { name: "Let FinBoy choose" }).click();
    await expect(settings.getByText("Under ₹9,200, a fifth of the last money added")).toBeVisible();
    await settings.getByRole("switch", { name: "One summary a week" }).click();
    await expect(settings.getByRole("switch", { name: "One summary a week" })).not.toBeChecked();
    expect(api.fund?.messages).toEqual({ low: true, weekly: false });
  });

  test("downloads the month and closes the fund, which stops its AutoPay", async ({ page }) => {
    await page.goto("/fund");
    const file = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download the month as an Excel file" }).click();
    expect((await file).suggestedFilename()).toBe("finboy-home-fund-2026-11.xlsx");
    await page.getByRole("button", { name: "Close the Home Fund" }).click();
    const ask = page.getByRole("alertdialog", { name: "Close the Home Fund?" });
    await expect(ask).toContainText("Amma keeps their own diary, and nothing is deleted.");
    await ask.getByRole("button", { name: "Close it" }).click();
    await expect(page.getByText("The Home Fund is closed. Its AutoPay is off, and nothing more will be charged.")).toBeVisible();
    await expect(page.getByRole("radio", { name: "I send money" })).toBeVisible();
  });
});

for (const [state, says] of [
  ["low", ["Running low", "₹8,400"]],
  ["below", ["More spent than was sent", "₹1,200", "The next money added covers it first."]],
  ["payer-empty", ["Nothing added yet", "Add the money you send, and you both see what's left."]],
] as const) {
  test.describe(`the ${state} state`, () => {
    test.use({ scenario: as(state, "fund-on") });
    test("is said in words", async ({ page }) => {
      await page.goto("/fund");
      for (const text of says) await expect(page.locator("main")).toContainText(text);
      await expect(page.locator("main")).not.toContainText("-₹");
      await fits(page);
    });
  });
}

test.describe("both added the same money", () => {
  test.use({ scenario: as("same", "fund-on") });
  test("counts once when they say it's the same", async ({ page }) => {
    await page.goto("/fund");
    await expect(left(page)).toContainText("₹14,200");
    await expect(page.getByText("Amma already added ₹10,000 around that day.")).toBeVisible();
    await page.getByRole("button", { name: "Same money" }).click();
    await expect(page.getByText("Amma already added ₹10,000 around that day.")).toHaveCount(0);
    await expect(left(page)).toContainText("₹14,200");
  });
  test("counts twice when it was other money", async ({ page }) => {
    await page.goto("/fund");
    await page.getByRole("button", { name: "No, add it too" }).click();
    await expect(left(page)).toContainText("₹24,200");
  });
});

test.describe("what the family shares", () => {
  test.describe("each entry", () => {
    test.use({ scenario: as("shared", "fund-on") });
    test("is listed for the payer", async ({ page }) => {
      await page.goto("/fund");
      const entries = page.getByRole("region", { name: "Each entry" });
      await expect(entries).toContainText("Shared by Amma. Private entries stay hidden.");
      await expect(entries).toContainText("Lulu Hypermarket");
    });
  });
  test.describe("no categories", () => {
    test.use({ scenario: as("hidden", "fund-on") });
    test("is respected", async ({ page }) => {
      await page.goto("/fund");
      await expect(page.getByText("Amma keeps the category totals private.")).toBeVisible();
      await expect(page.getByText("Groceries")).toHaveCount(0);
    });
  });
});

test.describe("starting", () => {
  test.use({ scenario: as("none", "free", { name: "Arjun" }) });
  test("a payer starts, invites in Malayalam and can cancel", async ({ page, api }) => {
    await page.goto("/fund");
    await expect(page.getByRole("heading", { name: "Know what's left at home, without asking" })).toBeVisible();
    await expect(page.locator("main")).not.toContainText(PRICE);
    await page.getByText("I'm at home").click();
    await expect(page.locator("main")).not.toContainText(PRICE);
    await page.getByText("I send money").click();
    await expect(page.getByText("Later it's ₹299 a month or ₹2,999 a year for you", { exact: false })).toBeVisible();
    await expect(page.getByLabel("The name your family sees")).toHaveValue("Arjun");
    await page.getByRole("button", { name: "Start the Home Fund" }).click();
    await expect(page.getByRole("heading", { name: "Invite your family" })).toBeVisible();
    await page.getByText("മലയാളം").click();
    await page.getByRole("button", { name: "Make the invitation" }).click();
    const send = page.getByRole("link", { name: "Send on WhatsApp" });
    expect(new URL((await send.getAttribute("href")) ?? "").searchParams.get("text")).toContain("ഹോം ഫണ്ട് തുടങ്ങി");
    expect(api.requests.find((item) => item.path === "/api/v1/fund/invite")?.body).toEqual({ language: "ml" });
    await expect(page.getByText("It works once, until 2 Dec 2026.")).toBeVisible();
    await page.getByRole("button", { name: "Cancel it" }).click();
    await expect(page.getByRole("button", { name: "Make the invitation" })).toBeVisible();
    await fits(page);
  });
});

test.describe("a paused side", () => {
  test.use({ scenario: as("paused", "fund-offer") });
  test("shows nothing of the family's, keeps the payer's own money, and opens the price", async ({ page }) => {
    await page.goto("/fund");
    await expect(page.getByRole("heading", { name: "Your side of the Home Fund is paused" })).toBeVisible();
    await expect(page.locator("main")).toContainText("Nothing is deleted");
    await expect(page.locator("main")).not.toContainText("Added by Amma");
    await expect(page.getByRole("region", { name: "Money added" })).toContainText("₹46,000");
    await page.getByRole("button", { name: "Start 30 free days" }).click();
    await expect(page.getByRole("dialog", { name: "30 days free" })).toBeVisible();
  });
});

test.describe("the family", () => {
  test.use({ scenario: as("home", "at-home", { emptyLedger: false }) });

  test("sees the fund on Home in place of the month's sum, and no price anywhere", async ({ page }) => {
    await page.goto("/dashboard");
    await expect(left(page)).toContainText("₹14,200");
    await expect(page.getByRole("heading", { name: "Left this month" })).toHaveCount(0);
    for (const [path, loaded] of [
      ["/dashboard", "Budgets"],
      ["/fund", "What Arjun sees"],
      ["/plan", "FinBoy is free for you"],
      ["/transactions?scope=all", "Sample Cafe"],
    ] as const) {
      await page.goto(path);
      await expect(page.getByText(loaded).first()).toBeVisible();
      expect(await page.locator("main").innerText()).not.toMatch(PRICE);
    }
  });

  test("decides what's shared, and is asked before sharing each entry", async ({ page, api }) => {
    await page.goto("/fund");
    const shares = page.getByRole("region", { name: "What Arjun sees" });
    await shares.getByRole("switch", { name: "Each entry" }).click();
    const ask = page.getByRole("alertdialog", { name: "Share each entry with Arjun?" });
    await ask.getByRole("button", { name: "Leave as it is" }).click();
    await expect(shares.getByRole("switch", { name: "Each entry" })).not.toBeChecked();
    await shares.getByRole("switch", { name: "Each entry" }).click();
    await ask.getByRole("button", { name: "Share" }).click();
    await expect(shares.getByRole("switch", { name: "Each entry" })).toBeChecked();
    await shares.getByRole("switch", { name: "Totals like groceries or bills" }).click();
    await expect(shares.getByRole("switch", { name: "Totals like groceries or bills" })).not.toBeChecked();
    expect(api.fund?.shares).toEqual({ categories: false, entries: true });
  });

  test("keeps an entry private from Transactions, and brings it back", async ({ page, api }) => {
    await page.goto("/transactions?scope=all");
    const cafe = page.locator('[data-record-id]', { hasText: "Sample Cafe" });
    await expect(cafe).toContainText("Private");
    await cafe.click();
    const dialog = page.getByRole("dialog", { name: "Record details" });
    const keep = dialog.getByRole("switch", { name: "Keep private" });
    await expect(keep).toBeChecked();
    await keep.click();
    await expect(keep).not.toBeChecked();
    await expect(dialog).toContainText("Paid from the Home Fund, and counted in what's left.");
    await dialog.getByRole("button", { name: "Close record" }).click();
    await expect(cafe).not.toContainText("Private");
    expect(api.requests.filter((item) => item.path.startsWith("/api/v1/fund/entries/")).map((item) => item.body)).toEqual([{ private: false }]);
  });

  test("quick add keeps “personal” private and knows cash isn't spending", async ({ page, api }) => {
    await page.goto("/dashboard");
    await page.getByRole("button", { name: "Add entry" }).first().click();
    const sheet = page.getByRole("dialog", { name: "Add money in or out" });
    await sheet.getByLabel("What happened?").fill("atm withdrawal 10000");
    await sheet.getByRole("button", { name: "Next" }).click();
    await expect(sheet.getByText("Taking out cash isn't spending", { exact: false })).toBeVisible();
    await sheet.getByLabel("What happened?").fill("Paid shoes 900 personal");
    await sheet.getByRole("button", { name: "Next" }).click();
    await expect(sheet.getByRole("switch", { name: "Keep private" })).toBeChecked();
    await sheet.getByRole("button", { name: "Save" }).click();
    await expect(sheet.getByText("Added: ₹900")).toBeVisible();
    expect(api.requests.find((item) => item.path === "/api/v1/entries")?.body).toMatchObject({ kind: "spent", private: true });
    await sheet.getByRole("button", { name: "Done" }).click();
    await expect(left(page)).toContainText("₹14,200");
  });

  test("leaves, and the sender sees nothing from then on", async ({ page }) => {
    await page.goto("/fund");
    await page.getByRole("button", { name: "Leave the Home Fund" }).click();
    await page.getByRole("alertdialog").getByRole("button", { name: "Leave" }).click();
    await expect(page.getByText("You've left the Home Fund. Arjun can't see anything any more. Your diary goes on as before.")).toBeVisible();
    expect(await page.locator("main").innerText()).not.toMatch(PRICE);
  });
});

test.describe("money sent home in quick add", () => {
  test.use({ scenario: as("payer", "fund-on") });
  test("goes to the fund, never to spending, and can be undone", async ({ page, api }) => {
    await page.goto("/fund");
    await page.getByRole("button", { name: "Add entry" }).first().click();
    const sheet = page.getByRole("dialog", { name: "Add money in or out" });
    await sheet.getByLabel("What happened?").fill("sent 2000 AED home, 46000");
    await sheet.getByRole("button", { name: "Next" }).click();
    await expect(sheet.getByText("That's money for the Home Fund: ₹46,000 (2,000 AED).")).toBeVisible();
    await sheet.getByRole("button", { name: "Add it to the Home Fund" }).click();
    await expect(sheet.getByText("Added to the Home Fund: ₹46,000")).toBeVisible();
    expect(api.requests.some((item) => item.path === "/api/v1/entries")).toBe(false);
    await sheet.getByRole("button", { name: "Undo" }).click();
    await expect(sheet.getByText("Taken out of the Home Fund: ₹46,000")).toBeVisible();
    await sheet.getByRole("button", { name: "Done" }).click();
    await expect(left(page)).toContainText("₹14,200");
  });
});

test.describe("ended by the other person", () => {
  test.describe("the family left", () => {
    test.use({ scenario: as("payer-ended", "free") });
    test("the sender is told, and can start again", async ({ page }) => {
      await page.goto("/fund");
      await expect(page.getByText("Your family left the Home Fund on 20 Nov 2026, so it has ended.", { exact: false })).toBeVisible();
      await expect(page.getByRole("radio", { name: "I send money" })).toBeVisible();
    });
  });
  test.describe("the sender closed it", () => {
    test.use({ scenario: as("home-ended", "free") });
    test("the family is told, without a word about paying", async ({ page }) => {
      await page.goto("/fund");
      await expect(page.getByText("The person who sends money closed the Home Fund on 20 Nov 2026.", { exact: false })).toBeVisible();
      expect(await page.locator("main").innerText()).not.toMatch(PRICE);
    });
  });
});

test.describe("who is told about it", () => {
  const menu = (page: Page) => page.getByRole("button", { name: /Account and settings|Your household|Account/ }).last();
  for (const [name, fund, shown] of [
    ["while FinBoy may mention it, the menu has it", "none", 1],
    ["while FinBoy may not, the menu doesn't", "quiet", 0],
  ] as const) {
    test.describe(name, () => {
      test.use({ scenario: as(fund, "free") });
      test("in the account menu", async ({ page }) => {
        await page.goto("/dashboard");
        await menu(page).click();
        await expect(page.getByRole("menuitem", { name: "Sources" })).toBeVisible();
        await expect(page.getByRole("menuitem", { name: "Home Fund" })).toHaveCount(shown);
      });
    });
  }
  test.describe("before the release", () => {
    test.use({ scenario: { authRequired: true, signedIn: true, selfServe: true, emptyLedger: true, connection: "none" } });
    test("nothing asks the API for a fund", async ({ page, api }) => {
      await page.goto("/fund");
      await expect(page.getByText("The Home Fund isn't available yet.")).toBeVisible();
      await page.goto("/dashboard");
      await expect(page.getByRole("heading", { name: "Add what you spent today" })).toBeVisible();
      expect(api.requests.some((item) => item.path.startsWith("/api/v1/fund"))).toBe(false);
    });
  });
});
