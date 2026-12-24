import type { Page, TestInfo } from "@playwright/test";
import { type FakeFinBoyApi, PLAN_NOW } from "./support/fake-api.ts";
import { expect, intersects, test } from "./support/fixtures.ts";

// Subscription round (docs/subscription-round/contract.md). Plans, payments and links are the
// double's synthetic ones, on 25 Nov 2026; Razorpay's checkout page is intercepted and never reached.

const household = { authRequired: true, signedIn: true, selfServe: true, emptyLedger: true, connection: "none" } as const;

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date(PLAN_NOW));
});

/** Razorpay's window: pays at once, is closed, or refuses the payment and is then closed. */
async function interceptRazorpay(page: Page, dismiss = false, refuses = false) {
  await page.route("https://checkout.razorpay.com/v1/checkout.js", async (route) => {
    await route.fulfill({ contentType: "text/javascript", body: `
      window.Razorpay = class {
        constructor(options) { this.options = options; }
        on(event, heard) { if (event === "payment.failed") this.failed = heard; }
        open() {
          // Kept in the tab: the page may reload itself with the result before a test looks.
          sessionStorage.setItem("razorpay-test", JSON.stringify({
            language: this.options.config?.display.language ?? "none",
            contact: this.options.prefill?.contact ?? null,
          }));
          if (${refuses}) {
            this.failed?.({ error: { reason: "payment_declined", description: "someone@bank refused" } });
          }
          if (${dismiss}) {
            this.options.modal.ondismiss();
            return;
          }
          this.options.handler({
            razorpay_payment_id: "pay_synthetic",
            razorpay_subscription_id: this.options.subscription_id,
            razorpay_signature: "a".repeat(64)
          });
        }
      };
    ` });
  });
}

/** The language and phone number Razorpay's window was last opened with. */
const openedWith = (page: Page) =>
  page.evaluate(() => JSON.parse(sessionStorage.getItem("razorpay-test") ?? "null") as unknown);

const upgradeSheet = (page: Page) => page.getByRole("dialog", { name: "₹99 / month" });

async function openAccountMenu(page: Page, testInfo: TestInfo) {
  const account =
    testInfo.project.name === "desktop"
      ? page.getByRole("complementary").getByRole("button", { name: /^Your household/ })
      : page.getByRole("button", { name: "Account and settings" });
  await account.click();
}

test.describe("on the Free plan", () => {
  test.use({ scenario: { ...household, plan: "free" } });

  test("manual entry saves directly and keeps the draft on failure", async ({ page, api }) => {
    api.failNext(/^\/api\/v1\/entries$/, 503, "entry_unavailable", 1, "POST");
    await page.goto("/transactions?scope=all");
    await page.getByRole("button", { name: "Add entry", exact: true }).click();
    const sheet = page.getByRole("dialog", { name: "Add money in or out" });
    const manual = sheet.getByRole("button", { name: "Enter manually" });
    const sentence = sheet.getByLabel("What happened?");
    await sentence.fill("Something to finish later");
    await manual.click();
    await sheet.getByRole("button", { name: "Back" }).click();
    await expect(sentence).toHaveValue("Something to finish later");
    await manual.click();

    const amount = sheet.getByLabel("Amount (₹)");
    const day = sheet.getByLabel("Date", { exact: true });
    const save = sheet.getByRole("button", { name: "Save", exact: true });
    await expect(amount).toHaveValue("");
    await expect(day).toHaveValue("2026-11-25");
    await expect(sheet.getByRole("radio", { name: "Money out" })).toBeChecked();
    await expect(sheet.getByLabel("Category")).toHaveValue("other");
    await expect(save).toBeDisabled();
    await amount.fill("10000000.01");
    await expect(save).toBeDisabled();
    await amount.fill("12.50");
    await day.fill("2026-11-26");
    await expect(save).toBeDisabled();
    await day.fill("2026-11-24");
    await sheet.getByLabel("To or for").fill("Refund Club");
    await sheet.getByLabel("Category").selectOption("work");
    await save.click();
    await expect(sheet.getByText("This entry wasn't saved")).toBeVisible();
    await expect(amount).toHaveValue("12.50");
    await expect(day).toHaveValue("2026-11-24");
    await save.click();
    await expect(sheet.getByText("Added: ₹12.50 · Refund Club")).toBeVisible();
    await expect(page.locator("main").getByText("Refund Club", { exact: true })).toBeVisible();
    expect(api.requests.some(({ path }) => path === "/api/v1/entries/preview")).toBe(false);
    expect(api.transactions).toHaveLength(1);
    expect(api.transactions[0]).toMatchObject({
      amount_minor: 1250,
      category: "work",
      direction: "out",
      source_modes: ["manual_entry"],
      status: "confirmed",
    });

    await sheet.getByRole("button", { name: "Undo" }).click();
    await expect(sheet.getByText("Undone: ₹12.50 · Refund Club")).toBeVisible();
    expect(api.transactions[0]?.status).toBe("rejected");
    await sheet.getByRole("button", { name: "Done" }).click();
    await expect(sheet).toBeHidden();
    await page.getByRole("button", { name: "Add entry", exact: true }).click();
    await expect(manual).toBeVisible();
  });

  test("a Premium control explains itself, and opens Razorpay using a server-created subscription", async ({ page, api }, testInfo) => {
    await interceptRazorpay(page);
    await page.goto("/dashboard");
    await expect(page.getByText("You're on the free plan")).toBeVisible();
    await openAccountMenu(page, testInfo);
    await expect(page.getByRole("menuitem", { name: /^Plan\s*Free plan$/ })).toBeVisible();
    await page.keyboard.press("Escape");

    await page.getByRole("button", { name: "Add entry", exact: true }).click();
    const quickAdd = page.getByRole("dialog", { name: "Add money in or out" });
    await quickAdd.getByRole("button", { name: /^Say it/ }).click();
    await expect(quickAdd).toBeHidden();
    const sheet = upgradeSheet(page);
    await expect(sheet.getByText("Voice notes are part of Premium. Cancel any time.")).toBeVisible();
    await expect(sheet.getByLabel("Email for receipts")).toHaveCount(0);
    await sheet.getByRole("button", { name: "Set up AutoPay · ₹99/month" }).click();
    await expect(page).toHaveURL(/\/plan\?payment=/);
    expect(api.requests.find((item) => item.path === "/api/v1/billing/checkout")?.body).toEqual({ provider: "razorpay" });
    expect(api.requests.find((item) => item.path === "/api/v1/billing/checkout/confirm")?.body)
      .toMatchObject({ razorpay_subscription_id: "sub_synthetic" });
  });

  test("closing Razorpay leaves checkout available for retry", async ({ page, api }) => {
    await interceptRazorpay(page, true);
    await page.goto("/plan");
    await page.getByRole("button", { name: "Set up AutoPay", exact: true }).click();
    const button = upgradeSheet(page).getByRole("button", { name: "Set up AutoPay · ₹99/month" });
    await button.click();
    await expect(button).toBeEnabled();
    expect(api.requests.some((item) => item.path.endsWith("/checkout/confirm"))).toBe(false);
  });

  test("Ask keeps the question while it explains Premium, and never sends it", async ({ page, api }) => {
    await page.goto("/assistant");
    await expect(page.getByText("Asking FinBoy is part of Premium.").first()).toBeVisible();
    await page.getByLabel("Your question").fill("How much did I spend this month?");
    await page.getByRole("button", { name: "Ask", exact: true }).click();
    await expect(upgradeSheet(page).getByText("Asking FinBoy is part of Premium. Cancel any time.")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(upgradeSheet(page)).toBeHidden();
    await expect(page.getByLabel("Your question")).toHaveValue("How much did I spend this month?");
    expect(api.requests.some((item) => item.path === "/api/v1/assistant/ask")).toBe(false);
  });

  test("back from Razorpay, a paid month switches Premium on at once", async ({ page, api }) => {
    const payment = api.newPayment();
    await page.goto(`/plan?payment=${payment}`);
    const paid = page.getByRole("status").filter({ hasText: "You're on Premium" });
    await expect(paid.getByRole("heading", { name: "You're on Premium" })).toBeVisible();
    await expect(paid).toContainText("Paid through 25 Dec.");
    await expect(page.getByText("Premium until 25 Dec").first()).toBeVisible();
    await expect(page.getByRole("region", { name: "Payments" }).getByText(/UPI/)).toBeVisible();
    await paid.getByRole("button", { name: "Done" }).click();
    await expect(page).toHaveURL(/\/plan$/);
  });

  test("a payment the bank is still confirming says so, then switches on by itself", async ({ page, api }) => {
    const payment = api.newPayment();
    api.receipt = "pending";
    await page.goto(`/plan?payment=${payment}`);
    await expect(page.getByRole("heading", { name: "Confirming with your bank…" })).toBeVisible();
    await expect(page.getByText("You can leave this page — Premium switches on by itself.", { exact: false })).toBeVisible();
    api.receipt = "paid";
    await expect(page.getByRole("heading", { name: "You're on Premium" })).toBeVisible({ timeout: 10_000 });
  });

  test("a failed payment says no charge was made and offers to try again", async ({ page, api }) => {
    const payment = api.newPayment();
    api.receipt = "failed";
    await page.goto(`/plan?payment=${payment}`);
    const failed = page.getByRole("alert").filter({ hasText: "Payment didn't go through" });
    await expect(failed).toContainText("Check your payment method");
    await failed.getByRole("button", { name: "Try again" }).click();
    await expect(upgradeSheet(page)).toBeVisible();
    await expect(page).toHaveURL(/\/plan$/);
  });
});

test.describe("on the Free plan with statement import on", () => {
  test.use({ scenario: { ...household, plan: "free", statementImport: true } });

  test("Reports explains Premium where the import starts, with no detour to Sources", async ({ page }) => {
    await page.goto("/reports");
    await page.getByRole("button", { name: "Import a Google Pay statement" }).click();
    await expect(upgradeSheet(page).getByText("Importing statements is part of Premium. Cancel any time.")).toBeVisible();
    await expect(page).toHaveURL(/\/reports$/);
  });
});

test.describe("in the last week of the trial", () => {
  test.use({ scenario: { ...household, plan: "trial-ending" } });

  test("Home offers to keep Premium, and paying now never wastes trial days", async ({ page }, testInfo) => {
    await page.goto("/dashboard");
    await expect(page.getByText("Premium trial · 3 days left")).toBeVisible();
    await openAccountMenu(page, testInfo);
    await expect(page.getByRole("menuitem", { name: /^Plan\s*Trial · 3 days left$/ })).toBeVisible();
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Keep Premium" }).click();
    await expect(
      upgradeSheet(page).getByText("Your free trial continues until 28 Nov. Your first ₹99 debit is due then."),
    ).toBeVisible();
  });
});

test.describe("early in the trial", () => {
  test.use({ scenario: { ...household, plan: "trial" } });

  test("Home stays quiet and every Premium control simply works", async ({ page }) => {
    await page.goto("/dashboard");
    await expect(page.getByRole("heading", { name: "Add what you spent today" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Keep Premium" })).toHaveCount(0);
    await page.goto("/assistant");
    await expect(page.getByText("Asking FinBoy is part of Premium.")).toHaveCount(0);
    await page.getByLabel("Your question").fill("How much did I spend this month?");
    await page.getByRole("button", { name: "Ask", exact: true }).click();
    await expect(page.getByLabel("Your question")).toHaveValue("");
    await expect(upgradeSheet(page)).toBeHidden();
  });
});

test.describe("when a renewal fails", () => {
  test.use({ scenario: { ...household, plan: "grace" } });

  test("Home shows one amber chip that opens the payment sheet", async ({ page }) => {
    await page.goto("/dashboard");
    await page.getByRole("button", { name: "Payment didn't go through · Fix" }).click();
    await expect(upgradeSheet(page).getByRole("link", { name: "See your plan" })).toBeVisible();
  });
});

test.describe("with AutoPay on", () => {
  test.use({ scenario: { ...household, plan: "autopay" } });

  test("AutoPay can be turned off, and Premium lasts to the end of the paid month", async ({ page, api }) => {
    await page.goto("/plan");
    await expect(page.getByText("Premium · AutoPay on")).toBeVisible();
    await expect(page.getByText(/₹99 renews monthly.*24 Dec/)).toBeVisible();
    await expect(page.getByRole("button", { name: "Set up AutoPay" })).toHaveCount(0);
    await page.getByRole("button", { name: "Turn off AutoPay" }).click();
    const confirm = page.getByRole("alertdialog", { name: "Turn off AutoPay?" });
    await expect(confirm).toContainText("Premium stays until 24 Dec");
    await confirm.getByRole("button", { name: "Turn off AutoPay" }).click();
    await expect(page.getByText("AutoPay is off. Premium lasts until 24 Dec; pay again any time.", { exact: false })).toBeVisible();
    await expect(page.getByRole("button", { name: "Set up AutoPay" })).toBeVisible();
    expect(api.requests.filter((item) => item.path === "/api/v1/billing/autopay/cancel")).toHaveLength(1);
  });
});

test.describe("a WhatsApp pay link", () => {
  test.use({ scenario: { authRequired: true, signedIn: false, plan: "trial" } });

  test("opens without sign-in in Hindi, keeps the token out of the address bar, and goes to Razorpay", async ({ page, api }) => {
    await interceptRazorpay(page);
    await page.goto("/pay#hi-link");
    await expect(page.locator("main")).toHaveAttribute("lang", "hi");
    await expect(page).toHaveURL(/\/pay$/);
    await expect(page.getByText("/ महीना")).toBeVisible();
    await expect(page.getByRole("checkbox")).toHaveCount(0);
    await expect(page.getByText("आपका WhatsApp नंबर Razorpay को दिया जाएगा, ताकि आपको लिखना न पड़े।")).toBeVisible();
    api.receipt = "scheduled";
    await page.getByRole("button", { name: "भुगतान कर आगे बढ़ें" }).click();
    await expect(page).toHaveURL(/\/pay\?payment=/);
    await expect(page.getByRole("heading", { name: "सदस्यता तय है" })).toBeVisible();
    expect(api.requests.find((item) => item.path === "/api/v1/billing/link/checkout")?.body)
      .toEqual({ token: "hi-link", provider: "razorpay", prefill_whatsapp: true });
    expect(await openedWith(page)).toEqual({ language: "hi", contact: "+919000000071" });
  });

  test("speaks Malayalam, and says plainly when a link has expired", async ({ page }) => {
    await page.goto("/pay#ml-link");
    await expect(page.locator("main")).toHaveAttribute("lang", "ml");
    await expect(page.getByRole("button", { name: "പണമടച്ച് തുടരൂ" })).toBeVisible();
    // A second link in the same tab changes only the fragment: the page starts again for it.
    await page.goto("/pay#old-link");
    // The language is unknown once a link has expired, so the message comes in all three.
    const expired = page.getByRole("main").getByRole("alert");
    await expect(expired).toContainText("This link has expired. Send any message to FinBoy on WhatsApp for a new one.");
    await expect(expired.locator('[lang="hi"]')).toContainText("यह लिंक पुराना हो गया है।");
    await expect(expired.locator('[lang="ml"]')).toContainText("ഈ ലിങ്കിന്റെ കാലാവധി കഴിഞ്ഞു.");
  });

  test("returns from Razorpay to the result in the chat's language", async ({ page, api }) => {
    const payment = api.newPayment();
    await page.goto("/pay#hi-link");
    await expect(page.getByText("/ महीना")).toBeVisible();
    await page.goto(`/pay?payment=${payment}`);
    await expect(page.getByRole("link", { name: "WhatsApp पर वापस जाएँ" }).first()).toHaveAttribute(
      "href",
      "https://wa.me/919000000099",
    );
  });
});

test.describe("billing off", () => {
  test.use({ scenario: { ...household } });

  test("no plan, no pills: everything is included", async ({ page }, testInfo) => {
    await page.goto("/plan");
    await expect(page.getByRole("heading", { name: "Everything is included" })).toBeVisible();
    await openAccountMenu(page, testInfo);
    await expect(page.getByRole("menuitem", { name: /^Plan/ })).toHaveCount(0);
  });
});

test("the pages Razorpay checks are public, linked from each other and fit a phone", async ({ page }) => {
  for (const [path, heading] of [
    ["/pricing", "Pricing"],
    ["/refund-policy", "Cancellation and refund policy"],
    ["/contact", "Contact"],
    ["/terms", "Terms"],
    ["/privacy-policy", "Privacy Policy"],
  ] as const) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    const pages = page.getByRole("navigation", { name: "FinBoy pages" });
    for (const name of ["Pricing", "Terms", "Privacy Policy", "Refunds", "Contact"]) {
      await expect(pages.getByRole("link", { name, exact: true })).toBeVisible();
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  }
  await page.goto("/pricing");
  await expect(page.getByRole("region", { name: "Premium" })).toContainText("₹99 a month");
  await expect(page.getByRole("region", { name: "Free" })).toContainText("₹0");
});

test.describe("the WhatsApp signup trial", () => {
  test.use({ scenario: { authRequired: true, signedIn: false, plan: "awaiting-trial" } });

  const steps = (api: FakeFinBoyApi) =>
    api.requests.filter((item) => item.path === "/api/v1/billing/link/step").map(({ body }) => body);

  for (const [language, label, started, number] of [
    ["en", "Start My Free Trial", "Trial started", "Razorpay gets your WhatsApp number, so you needn't type it."],
    ["hi", "मेरा मुफ़्त ट्रायल शुरू करें", "मुफ़्त ट्रायल शुरू हो गया", "आपका WhatsApp नंबर Razorpay को दिया जाएगा"],
    ["ml", "സൗജന്യ ട്രയൽ തുടങ്ങൂ", "ട്രയൽ തുടങ്ങി", "നിങ്ങളുടെ WhatsApp നമ്പർ Razorpay-ക്ക് നൽകും"],
  ] as const) {
    test(`shows the ${language} trial terms and verifies setup`, async ({ page, api }) => {
      await interceptRazorpay(page);
      api.receipt = "scheduled";
      await page.goto(`/pay#${language}-link`);
      const main = page.locator("main");
      await expect(main).toHaveAttribute("lang", language);
      await expect(main.getByRole("listitem")).toHaveCount(6); // three benefits, three steps
      const date = new Intl.DateTimeFormat(`${language}-IN`, { dateStyle: "long", timeZone: "Asia/Kolkata" })
        .format(new Date(api.trialOffer.first_charge_at));
      const button = main.getByRole("button", { name: label });
      await expect(button).toHaveAccessibleDescription(new RegExp(date.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
      await expect(main.getByRole("listitem").filter({ hasText: "₹5" })).toHaveCount(1);
      await expect(main.getByRole("listitem").filter({ hasText: date })).toContainText("₹99");
      await expect(main).toContainText(number);
      expect(await main.evaluate((node) => node.scrollWidth <= node.clientWidth)).toBe(true);
      await button.click();
      await expect(page.getByRole("heading", { name: started })).toBeVisible();
      await expect(page.locator('a[href="https://wa.me/919000000099"]')).toBeVisible();
      expect(api.requests.find((item) => item.path === "/api/v1/billing/link/checkout")?.body)
        .toEqual({ token: `${language}-link`, provider: "razorpay", prefill_whatsapp: true, trial_offer: api.trialOffer.token });
      // Razorpay has Hindi but no Malayalam.
      expect(await openedWith(page)).toEqual({ language: language === "hi" ? "hi" : "none", contact: "+919000000071" });
    });
  }

  for (const [language, start, question, answer, reason, thanks] of [
    ["en", "Start My Free Trial", "Not finished yet. What stopped you?", "I don't want AutoPay", "autopay", "Thanks. You can try again any time."],
    ["hi", "मेरा मुफ़्त ट्रायल शुरू करें", "अभी पूरा नहीं हुआ। क्या रुकावट आई?", "₹5 नहीं देने हैं", "amount", "धन्यवाद। आप कभी भी फिर कोशिश कर सकते हैं।"],
    ["ml", "സൗജന്യ ട്രയൽ തുടങ്ങൂ", "ഇത് പൂർത്തിയായില്ല. എന്തായിരുന്നു തടസ്സം?", "പേയ്മെന്റ് ആപ്പ് തുറന്നില്ല", "app", "നന്ദി. എപ്പോൾ വേണമെങ്കിലും വീണ്ടും ശ്രമിക്കാം."],
  ] as const) {
    test(`asks once in ${language} what stopped them, and lets them try again`, async ({ page, api }) => {
      await interceptRazorpay(page, true);
      api.receipt = "started";
      await page.goto(`/pay#${language}-link`);
      const status = page.getByRole("status");
      await expect(status).toHaveCount(0);
      await page.getByRole("button", { name: start }).click();
      await expect(status).toContainText(question);
      await expect(status.getByRole("button")).toHaveCount(4);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
      await status.getByRole("button", { name: answer }).click();
      await expect(status).toHaveText(thanks);
      await expect.poll(() => steps(api)).toEqual([
        { token: `${language}-link`, step: "closed" },
        { token: `${language}-link`, step: "stopped", reason },
      ]);
      // The second try starts clean.
      await interceptRazorpay(page);
      await page.reload();
      await page.getByRole("button", { name: start }).click();
      await expect(page).toHaveURL(/\/pay\?payment=/);
    });
  }

  test("looks like the rest of FinBoy, with the button in reach in WhatsApp's own browser", async ({ page, api }) => {
    await interceptRazorpay(page, true);
    api.receipt = "started";
    // What WhatsApp's browser leaves of a phone's screen.
    const width = page.viewportSize()?.width ?? 390;
    if (width < 1000) await page.setViewportSize({ width, height: 655 });
    await page.goto("/pay#en-link");
    const start = page.getByRole("button", { name: "Start My Free Trial" });
    await expect(page.getByRole("heading", { level: 1, name: "Unlock FinBoy Premium for FREE" })).toBeVisible();
    await expect(page.locator("main.moment-page")).toHaveCSS("background-color", "rgb(254, 210, 52)");
    await expect(page.getByRole("link", { name: "FinBoy home" })).toBeInViewport({ ratio: 1 });
    await expect(start).toBeInViewport({ ratio: 1 });
    await start.click();
    // The question comes into view, clear of the docked button.
    const question = page.getByRole("status");
    await expect(question).toBeInViewport({ ratio: 1 });
    const [asked, docked] = [await question.boundingBox(), await start.boundingBox()];
    if (!asked || !docked) throw new Error("nothing on the screen");
    expect(intersects(asked, docked)).toBe(false);
  });

  test("a refused payment is told as a code, never with the bank's words", async ({ page, api }) => {
    await interceptRazorpay(page, true, true);
    api.receipt = "started";
    await page.goto("/pay#en-link");
    await page.getByRole("button", { name: "Start My Free Trial" }).click();
    await expect(page.getByRole("status")).toContainText("What stopped you?");
    await expect.poll(() => steps(api)).toEqual([
      { token: "en-link", step: "failed", failure: "declined" },
      { token: "en-link", step: "closed" },
    ]);
    expect(JSON.stringify(api.requests)).not.toContain("someone@bank");
  });

  test("closing the window after approving in the payment app shows the result, not the question", async ({ page, api }) => {
    await interceptRazorpay(page, true);
    api.receipt = "scheduled";
    await page.goto("/pay#en-link");
    await page.getByRole("button", { name: "Start My Free Trial" }).click();
    await expect(page.getByRole("heading", { name: "Trial started" })).toBeVisible();
    expect(steps(api)).toEqual([]);
  });

  test("a confirmation that comes after the window is closed still shows the result", async ({ page, api }) => {
    await interceptRazorpay(page, true);
    api.receipt = "started";
    await page.goto("/pay#en-link");
    await page.getByRole("button", { name: "Start My Free Trial" }).click();
    await expect(page.getByRole("status")).toContainText("What stopped you?");
    api.receipt = "scheduled";
    await expect(page.getByRole("heading", { name: "Trial started" })).toBeVisible();
  });

  test.describe("in an app's own browser", () => {
    test.use({
      userAgent:
        "Mozilla/5.0 (Linux; Android 15; SM-A155F; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/143.0.0.0 Mobile Safari/537.36",
    });

    test("the link stays in the address, so Open in Chrome works, and the page says to use it", async ({ page, api }) => {
      await interceptRazorpay(page, true);
      api.receipt = "started";
      await page.goto("/pay#en-link");
      await page.getByRole("button", { name: "Start My Free Trial" }).click();
      await page.getByRole("status").getByRole("button", { name: "My payment app didn't open" }).click();
      await expect(page.getByRole("status")).toHaveText("Tap ⋮ at the top, choose Open in Chrome, then try again.");
      await expect(page).toHaveURL(/\/pay#en-link$/);
    });
  });

  test("shows a verified trial when Razorpay stays on its processing screen", async ({ page, api }) => {
    await page.route("https://checkout.razorpay.com/v1/checkout.js", async (route) => {
      await route.fulfill({
        contentType: "text/javascript",
        body: `
          window.Razorpay = class {
            open() {
              const modal = document.createElement("dialog");
              modal.textContent = "Processing your payment";
              document.body.append(modal);
              modal.showModal();
            }
          };
        `,
      });
    });
    api.receipt = "pending";
    await page.goto("/pay#en-link");
    await page.getByRole("button", { name: "Start My Free Trial" }).click();
    await expect(page.getByRole("dialog")).toContainText("Processing your payment");
    await expect.poll(() => api.requests.some(({ path }) => path === "/api/v1/billing/receipt")).toBe(true);

    // FinBoy sees the verified mandate through its webhook while the SDK sends no callback.
    api.receipt = "scheduled";
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "Trial started" })).toBeVisible();
    expect(api.requests.filter(({ path }) => path.endsWith("/link/checkout"))).toHaveLength(1);
    expect(api.requests.some(({ path }) => path.endsWith("/checkout/confirm"))).toBe(false);
  });

  test("shows a refreshed payment date and waits for a new tap", async ({ page, api }) => {
    await interceptRazorpay(page, true);
    api.receipt = "started"; // the window is closed without a payment
    await page.goto("/pay#en-link");
    const button = page.getByRole("button", { name: "Start My Free Trial" });
    await expect(button).toHaveAccessibleDescription(/25 December 2026/);
    api.trialOffer = {
      token: "refreshed-trial-offer",
      expires_at: "2026-11-26T10:00:00+05:30",
      first_charge_at: "2026-12-26T10:00:00+05:30",
    };
    await button.click();
    await expect(page.getByRole("status")).toContainText("Review the new payment date");
    await expect(button).toHaveAccessibleDescription(/26 December 2026/);
    const checkouts = () => api.requests.filter((item) => item.path === "/api/v1/billing/link/checkout");
    expect(checkouts()).toHaveLength(1);
    await button.click();
    await expect(page.getByRole("status")).toContainText("What stopped you?");
    await expect(button).toBeEnabled();
    expect(checkouts()).toHaveLength(2);
    expect(checkouts()[1]?.body).toMatchObject({ trial_offer: "refreshed-trial-offer" });
    expect(api.requests.some((item) => item.path.endsWith("/checkout/confirm"))).toBe(false);
  });
});
