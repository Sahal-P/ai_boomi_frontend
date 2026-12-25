import type { Page } from "@playwright/test";
import { PLAN_NOW } from "./support/fake-api.ts";
import { expect, test } from "./support/fixtures.ts";
import { interceptRazorpay, openedWith } from "./support/razorpay.ts";

// Paying for a Home Fund (docs/home-fund-round/contract.md), against the contract double on
// 25 Nov 2026. Razorpay's window is a stand-in and never reached.

const household = { authRequired: true, signedIn: true, selfServe: true, emptyLedger: true, connection: "none" } as const;
const PRICE = /₹\s?(?:99|299|2,999)|premium|autopay|trial/i;

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date(PLAN_NOW));
});

const checkoutBody = (requests: { path: string; body: unknown }[]) =>
  requests.find((item) => item.path.endsWith("/checkout"))?.body;

/** Everything a person can read on the page, and no sideways scrolling. */
async function readPage(page: Page) {
  const text = await page.locator("body").innerText();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  return text;
}

test.describe("the payer's link", () => {
  test.use({ scenario: { authRequired: true, signedIn: false, plan: "fund-offer" } });

  test("30 free days, the date the price starts, and yearly at one tap", async ({ page, api }) => {
    await interceptRazorpay(page);
    await page.goto("/pay#en-link");
    await expect(page.getByRole("heading", { name: "Your Home Fund, free for 30 days" })).toBeVisible();
    await expect(page.getByText("After 25 December 2026", { exact: true })).toBeInViewport();
    await expect(page.getByRole("radio", { name: "Monthly" })).toBeChecked();
    await expect(page.getByText("After that it's ₹299 a month.")).toBeVisible();
    await page.getByText("Yearly").click();
    await expect(page.getByRole("radio", { name: "Yearly" })).toBeChecked();
    await expect(page.getByText("After that it's ₹2,999 a year.")).toBeVisible();
    await readPage(page);
    api.receipt = "scheduled";
    await page.getByRole("button", { name: "Start 30 free days" }).click();
    await expect(page.getByRole("heading", { name: "Your 30 free days have started" })).toBeVisible();
    await expect(page.getByText("Your first payment is on 25 Dec.")).toBeVisible();
    expect(checkoutBody(api.requests)).toEqual({
      token: "en-link", provider: "razorpay", prefill_whatsapp: true, product: "fund_year", fund_offer: "synthetic-fund-offer",
    });
    expect(await openedWith(page)).toMatchObject({ contact: "+919000000071", description: "FinBoy Home Fund · ₹2,999/year" });
  });

  for (const [language, title, start] of [
    ["hi", "आपका होम फंड, 30 दिन मुफ़्त", "30 दिन मुफ़्त शुरू करें"],
    ["ml", "നിങ്ങളുടെ ഹോം ഫണ്ട്, 30 ദിവസം സൗജന്യം", "30 ദിവസം സൗജന്യം"],
  ] as const) {
    test(`speaks the chat's language (${language}) and fits the phone`, async ({ page }) => {
      await page.goto(`/pay#${language}-link`);
      await expect(page.locator("main")).toHaveAttribute("lang", language);
      await expect(page.getByRole("heading", { name: title })).toBeVisible();
      await expect(page.getByRole("button", { name: start, exact: true })).toBeInViewport();
      await readPage(page);
    });
  }

  test("closing Razorpay's window leaves the offer as it was", async ({ page, api }) => {
    await interceptRazorpay(page, true);
    api.receipt = "pending";
    await page.goto("/pay#en-link");
    await page.getByRole("button", { name: "Start 30 free days" }).click();
    await expect(page.getByText("Not finished yet. You can try again any time.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Start 30 free days" })).toBeEnabled();
  });
});

test.describe("after the free month", () => {
  test.use({ scenario: { authRequired: true, signedIn: false, plan: "fund-again" } });

  test("says what is charged now", async ({ page }) => {
    await page.goto("/pay#en-link");
    await expect(page.getByRole("heading", { name: "Continue your Home Fund" })).toBeVisible();
    await expect(page.getByText("Approve ₹299 for the first month.")).toBeVisible();
    await expect(page.getByText("30 days")).toHaveCount(0);
  });
});

test.describe("on ₹99 AutoPay", () => {
  test.use({ scenario: { ...household, plan: "fund-from-premium" } });

  test("the Plan page moves them over and says they never pay for both", async ({ page, api }) => {
    await interceptRazorpay(page);
    await page.goto("/plan");
    await expect(page.getByText("your ₹99 AutoPay ends by itself, so you never pay for both.", { exact: false })).toBeVisible();
    await page.getByRole("button", { name: "See the Home Fund's plans" }).click();
    const sheet = page.getByRole("dialog", { name: "30 days free" });
    await expect(sheet.getByText("Nothing is charged until 25 December 2026.", { exact: false })).toBeVisible();
    api.receipt = "scheduled";
    await sheet.getByRole("button", { name: "Start 30 free days" }).click();
    await expect(page).toHaveURL(/\/plan\?payment=/);
    await expect(page.getByRole("heading", { name: "Your 30 free days have started" })).toBeVisible();
    expect(checkoutBody(api.requests)).toEqual({ provider: "razorpay", product: "fund_month", fund_offer: "synthetic-fund-offer" });
  });
});

test.describe("on the Home Fund's AutoPay", () => {
  test.use({ scenario: { ...household, plan: "fund-year" } });

  test("the Plan page shows the yearly price, the next payment and how to stop", async ({ page }) => {
    await page.goto("/plan");
    await expect(page.locator("#plan-hero")).toHaveText("₹2,999 / year");
    await expect(page.getByText("Free until 25 Dec", { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Turn off AutoPay" }).click();
    await expect(page.getByRole("alertdialog")).toContainText("You'll see the Home Fund until 25 Dec.");
  });
});

for (const plan of ["at-home", "at-home-unpaid"] as const) {
  test.describe(`at home (${plan})`, () => {
    test.use({ scenario: { ...household, plan } });

    test("nothing on any page names a price, a plan to buy or a payment", async ({ page }) => {
      for (const path of ["/plan", "/dashboard", "/transactions?scope=all", "/reports", "/assistant"]) {
        await page.goto(path);
        await expect(page.getByRole("main")).toBeVisible();
        const text = await readPage(page);
        expect(text.match(PRICE), path).toBeNull();
      }
      await page.goto("/plan");
      await expect(page.getByRole("heading", { name: "FinBoy is free for you" })).toBeVisible();
    });

    test("an old pay link says there is nothing to pay", async ({ page }) => {
      await page.goto("/pay#ml-link");
      await expect(page.getByRole("heading", { name: "FinBoy നിങ്ങൾക്ക് സൗജന്യമാണ്" })).toBeVisible();
      expect((await readPage(page)).match(PRICE)).toBeNull();
    });
  });
}

test.describe("at home while nobody pays", () => {
  test.use({ scenario: { ...household, plan: "at-home-unpaid" } });

  test("the microphone asks them to type, with no price and no reason", async ({ page }) => {
    await page.goto("/transactions?scope=all");
    await page.getByRole("button", { name: "Add entry", exact: true }).click();
    const sheet = page.getByRole("dialog", { name: "Add money in or out" });
    await expect(sheet.getByText("Premium")).toHaveCount(0);
    await sheet.getByRole("button", { name: "Say it" }).click();
    const dialog = page.getByRole("alertdialog", { name: "Please type it for now" });
    await expect(dialog).toContainText("Type what you spent instead, like fish 500.");
    expect((await dialog.innerText()).match(PRICE)).toBeNull();
  });
});
