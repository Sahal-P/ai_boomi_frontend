import { readFileSync } from "node:fs";
import { expect, test } from "./support/fixtures.ts";

// /home-fund and /ml/home-fund (docs/home-fund-round/contract.md). They exist only in a build made
// with FINBOY_HOME_FUND_PAGE=on. playwright.config.ts makes that one unless the variable says otherwise
// (`FINBOY_HOME_FUND_PAGE=off`); a server started elsewhere says which build it is with the same variable.
const BUILT = (process.env.FINBOY_HOME_FUND_PAGE ?? (process.env.E2E_EXTERNAL_SERVER === "1" ? "" : "on")) === "on";

const chats = JSON.parse(readFileSync(new URL("../src/lib/fund-chat.json", import.meta.url), "utf8")) as Record<
  "en" | "ml",
  Record<"payer" | "home", { text: string; buttons: string[] }[]>
>;
const PAGES = [
  { path: "/home-fund", language: "en", title: "Know what's left at home, without asking.", start: "Start on WhatsApp", greeting: "Hi FinBoy, Home Fund", other: "/ml/home-fund", locale: "en_IN" },
  {
    path: "/ml/home-fund", language: "ml", title: "വീട്ടിൽ പണം എത്ര ബാക്കിയുണ്ടെന്ന് ചോദിക്കാതെ അറിയാം.", start: "WhatsApp-ൽ തുടങ്ങാം",
    greeting: "നമസ്കാരം FinBoy, ഹോം ഫണ്ട്", other: "/home-fund", locale: "ml_IN",
  },
] as const;

test.describe("a build without them", () => {
  test.skip(BUILT, "this build has the pages");
  test.use({ scenario: { authRequired: true, signedIn: false, whatsapp: true } });

  test("neither page exists, and nothing public names or links to them", async ({ page, request }) => {
    for (const { path } of PAGES) {
      const answer = await request.get(path);
      expect(answer.status()).toBe(404);
      expect(await answer.text()).not.toMatch(/Home Fund|ഹോം ഫണ്ട്/);
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expect(page).toHaveTitle("Page not found · FinBoy");
    }
    for (const path of ["/", "/ml", "/pricing"]) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expect(page.locator('a[href*="home-fund"]')).toHaveCount(0);
      await expect(page.locator("main")).not.toContainText(/Home Fund|ഹോം ഫണ്ട്/);
    }
    expect(await (await request.get("/sitemap.xml")).text()).not.toContain("home-fund");
  });
});

test.describe("a visitor", () => {
  test.skip(!BUILT, "this build has no Home Fund pages");
  test.use({ scenario: { authRequired: true, signedIn: false, whatsapp: true } });

  for (const item of PAGES) {
    test(`${item.path} shows both chats, who sees what and the price, and fits`, async ({ page }) => {
      await page.goto(item.path);
      await expect(page.getByRole("heading", { level: 1, name: item.title })).toBeVisible();
      await expect(page.locator("main")).toHaveAttribute("lang", item.language);
      await expect(page).toHaveTitle(/^[^|]+ · FinBoy$/); // the brand once
      const phones = page.locator("figure");
      await expect(phones).toHaveCount(2);
      for (const [index, side] of (["payer", "home"] as const).entries()) {
        const seen = (await phones.nth(index).innerText()).replace(/\s+/g, " ");
        for (const message of chats[item.language][side]) {
          for (const line of message.text.replaceAll("*", "").split("\n")) expect(seen).toContain(line.replace(/\s+/g, " "));
          for (const button of message.buttons) expect(seen).toContain(button);
        }
      }
      // Drawn phones have nothing to press.
      await expect(phones.getByRole("button")).toHaveCount(0);
      await expect(page.locator("#price")).toContainText("₹299");
      await expect(page.locator("#price")).toContainText("₹2,999");
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
      await expect(page.locator('link[rel="canonical"]')).toHaveAttribute("href", `https://finboy.io${item.path}`);
      await expect(page.locator('meta[property="og:locale"]')).toHaveAttribute("content", item.locale);
      await expect(page.locator('link[rel="alternate"][hreflang="ml-IN"]')).toHaveAttribute("href", "https://finboy.io/ml/home-fund");
      await page.locator("header").getByRole("link").last().click();
      await expect(page).toHaveURL(new RegExp(`${item.other}$`));
    });

    test(`${item.path} counts the visit and the tap, and greets FinBoy about the Home Fund`, async ({ page, api }) => {
      await page.goto(`${item.path}?utm_source=ig&utm_medium=paid_social&utm_campaign=home-fund-1&fbclid=secret`);
      const start = page.getByRole("link", { name: item.start }).first();
      await expect(start).toHaveAttribute("href", /wa\.me/);
      const text = new URL((await start.getAttribute("href")) ?? "").searchParams.get("text") ?? "";
      const ref = / \(ref ([2-9A-HJ-NP-Z]{6})\)$/.exec(text)?.[1];
      expect(text).toBe(`${item.greeting} (ref ${ref})`);
      await expect.poll(() => api.requests.find((request) => request.path === "/api/v1/visits")?.body).toEqual({
        ref, landing: item.path, language: item.language, source: "ig", medium: "paid_social", campaign: "home-fund-1", content: null, meta_click: true,
      });
      await page.evaluate(() => document.addEventListener("click", (event) => event.preventDefault(), true));
      await start.click();
      await expect.poll(() => api.requests.find((request) => request.path === "/api/v1/visits/tap")?.body).toEqual({ ref });
    });
  }

  test("every question opens", async ({ page }) => {
    await page.goto("/home-fund");
    const questions = page.getByRole("region", { name: "Before you start" }).locator("details");
    await expect(questions).toHaveCount(7);
    await questions.filter({ hasText: "Can they keep something to themselves?" }).locator("summary").click();
    await expect(page.getByText("It doesn't come out of the Home Fund, and you can't see it.", { exact: false })).toBeVisible();
  });

  test("the home page, /ml and Pricing lead to it", async ({ page, request }) => {
    for (const [path, name, to] of [
      ["/", "See the Home Fund", "/home-fund"],
      ["/ml", "ഹോം ഫണ്ട് കാണാം", "/ml/home-fund"],
      ["/pricing", "How the Home Fund works", "/home-fund"],
    ] as const) {
      await page.goto(path);
      await page.getByRole("link", { name }).click();
      await expect(page).toHaveURL(new RegExp(`${to}$`));
    }
    const sitemap = await (await request.get("/sitemap.xml")).text();
    for (const { path } of PAGES) expect(sitemap).toContain(`<loc>https://finboy.io${path}</loc>`);
  });
});

test.describe("someone signed in", () => {
  test.skip(!BUILT, "this build has no Home Fund pages");
  test.use({ scenario: { authRequired: true, signedIn: true, selfServe: true, fund: "payer", plan: "fund-on", emptyLedger: true, connection: "none" } });
  test("goes straight to their own Home Fund", async ({ page }) => {
    await page.goto("/home-fund");
    await page.getByRole("link", { name: "Open your Home Fund" }).first().click();
    await expect(page).toHaveURL(/\/fund$/);
    await expect(page.getByRole("region", { name: "Left in the Home Fund" })).toBeVisible();
  });
});
