import { ADMIN_EMAIL, ADMIN_PASSWORD, adminIds, TEMPORARY_PASSWORD } from "./support/fake-admin-api.ts";
import { expect, test } from "./support/fixtures.ts";

/**
 * The admin panel (docs/admin-round/contract.md) against the TEST-ONLY admin double: sign-in,
 * the temporary-password detour, every page, each household action's confirmation, and the
 * headers that keep /admin out of frames, caches and search engines.
 */

test.describe("signed out", () => {
  test.use({ scenario: { admin: { signedIn: false } } });

  test("an admin page sends the browser to sign in, then back to it", async ({ page }) => {
    await page.goto("/admin/households?q=a1b2");
    await expect(page).toHaveURL(/\/admin\/login\?next=%2Fadmin%2Fhouseholds%3Fq%3Da1b2$/);
    await expect(page.getByRole("heading", { level: 1, name: "Sign in to the admin panel" })).toBeVisible();
    await page.getByLabel("Email").fill(ADMIN_EMAIL);
    await page.getByLabel("Password").fill("not-the-synthetic-password");
    await page.getByRole("button", { name: "Sign in" }).click();
    // Scoped: Next's route announcer is an alert too.
    const form = page.getByRole("region", { name: "Sign in to the admin panel" });
    await expect(form.getByRole("alert")).toContainText("That email and password didn't work");
    // The typed password is never kept after a submit.
    await expect(page.getByLabel("Password")).toHaveValue("");
    await page.getByLabel("Password").fill(ADMIN_PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL(/\/admin\/households\?q=a1b2$/);
    await expect(page.getByRole("heading", { level: 1, name: "Households" })).toBeVisible();
  });

  test("sign-in never returns to a page outside the admin panel", async ({ page }) => {
    await page.goto("/admin/login?next=%2F%2Fevil.example%2Fadmin");
    await page.getByLabel("Email").fill(ADMIN_EMAIL);
    await page.getByLabel("Password").fill(ADMIN_PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL(/\/admin$/);
  });
});

test.describe("temporary password", () => {
  test.use({ scenario: { admin: { signedIn: false, mustChange: true } } });

  test("a new admin chooses their own password before anything else opens", async ({ page }) => {
    await page.goto("/admin/login");
    await page.getByLabel("Email").fill(ADMIN_EMAIL);
    await page.getByLabel("Password").fill(TEMPORARY_PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL(/\/admin\/password$/);
    await expect(page.getByRole("heading", { level: 1, name: "Choose your own password" })).toBeVisible();
    await expect(page.getByRole("navigation", { name: "Admin navigation" })).toHaveCount(0);
    await page.goto("/admin/households");
    await expect(page).toHaveURL(/\/admin\/password$/);
    await page.getByLabel("Temporary password").fill(TEMPORARY_PASSWORD);
    await page.getByLabel("New password", { exact: true }).fill("too-short");
    await page.getByLabel("Repeat the new password").fill("too-short");
    await expect(page.getByRole("button", { name: "Save new password" })).toBeDisabled();
    await page.getByLabel("New password", { exact: true }).fill("a-new-synthetic-password");
    await page.getByLabel("Repeat the new password").fill("a-new-synthetic-password");
    await page.getByRole("button", { name: "Save new password" }).click();
    await expect(page).toHaveURL(/\/admin$/);
    await expect(page.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible();
  });
});

test("the overview shows counts, never a household's records", async ({ page }) => {
  await page.goto("/admin");
  await expect(page.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible();
  await expect(page.getByText("Self-serve households")).toBeVisible();
  await expect(page.getByText("₹99", { exact: true })).toBeVisible();
  await expect(page.getByRole("table", { name: "Households by kind" })).toContainText("Village pilot");
  await expect(page.getByRole("region", { name: "Sign-ups" })).toContainText("84");
});

test("find a household by its exact number, see who it is, then suspend and restore it", async ({ page }) => {
  await page.goto("/admin/households");
  const rows = page.getByRole("list", { name: "Households" }).getByRole("link");
  await expect(rows).toHaveCount(5);
  await page.getByLabel("Name, phone number or household ID").fill("+91 98123 45670");
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText("Asha Menon");
  await expect(rows.first()).toContainText("+91 98123 45670");
  await rows.first().click();
  await expect(page.getByRole("heading", { name: "Asha Menon" })).toBeVisible();
  const contact = page.getByRole("region", { name: "Contact" });
  await expect(contact.getByRole("link", { name: "+91 98123 45670" })).toHaveAttribute("href", "tel:+919812345670");
  await expect(contact).toContainText("asha.menon@example.test");
  await page.getByRole("button", { name: "Suspend", exact: true }).click();
  const suspend = page.getByRole("alertdialog", { name: "Suspend this household?" });
  const confirm = suspend.getByRole("button", { name: "Suspend", exact: true });
  await expect(confirm).toBeDisabled();
  await suspend.getByLabel("Type a1b2c3d4 to confirm").fill("a1b2c3d4");
  await confirm.click();
  await expect(suspend).toBeHidden();
  await expect(page.getByText("Household suspended.")).toBeVisible();
  await page.getByRole("button", { name: "Restore", exact: true }).click();
  await page.getByRole("alertdialog", { name: "Restore this household?" }).getByRole("button", { name: "Restore" }).click();
  await expect(page.getByText("Household restored.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Suspend", exact: true })).toBeVisible();
});

test("a household's kept messages read like its WhatsApp chat, with files opened on request", async ({ page }) => {
  await page.goto(`/admin/households?selected=${adminIds.family}`);
  const part = page.getByRole("region", { name: "Messages" });
  await expect(part).toContainText("Since");
  await part.getByRole("link", { name: "Open messages" }).click();
  await expect(page).toHaveTitle("Messages · FinBoy admin");
  await expect(page.getByRole("heading", { level: 1, name: "Messages" })).toBeVisible();
  await expect(page.getByText("chai 20, auto 50")).toBeVisible();
  await expect(page.getByText("Paid the milkman 500 rupees")).toBeVisible();
  await expect(page.getByText("Tapped a button: Undo")).toBeVisible();
  await expect(page.getByText("can i afford a bike this year?")).toBeVisible();
  await page.getByRole("button", { name: /Play voice note/ }).click();
  await expect(page.locator("audio")).toHaveAttribute("src", /^blob:/);
  await page.getByRole("button", { name: /Show photo/ }).click();
  await expect(page.getByRole("img", { name: "Photo the household sent" })).toBeVisible();
  await page.goto("/admin/audit");
  await expect(page.getByText("Opened a voice note or photo").first()).toBeVisible();
  await expect(page.getByText("Read a household's messages").first()).toBeVisible();
});

test("a household that said No thanks has no kept messages", async ({ page }) => {
  await page.goto(`/admin/households/messages?household=${adminIds.pilot}`);
  await expect(page.getByText(/said No thanks to keeping its messages/)).toBeVisible();
  await expect(page.getByRole("button", { name: /Play voice note/ })).toHaveCount(0);
});

test("an unknown number finds nothing, part of a name finds its household, and filters narrow the list", async ({ page }) => {
  await page.goto("/admin/households?q=9812345679");
  await expect(page.getByRole("heading", { name: "No household matches that search" })).toBeVisible();
  const rows = page.getByRole("list", { name: "Households" }).getByRole("link");
  await page.goto("/admin/households?q=ravi");
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText("Ravi Kumar");
  await page.goto("/admin/households?kind=pilot");
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText("Pilot household 1");
  await page.getByRole("button", { name: /^Filters/ }).click();
  await page.getByLabel("Kind").selectOption("");
  await page.getByLabel("Status").selectOption("suspended");
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText("Ravi Kumar");
});

test("erasing a pending sign-up needs its short ID typed back", async ({ page }) => {
  await page.goto(`/admin/households?selected=${adminIds.pending}`);
  await expect(page.getByRole("heading", { name: "No name yet" })).toBeVisible();
  await page.getByRole("button", { name: "Erase", exact: true }).click();
  const dialog = page.getByRole("alertdialog", { name: "Erase this household?" });
  await expect(dialog).toContainText("never agreed");
  await dialog.getByLabel(/to confirm$/).fill("b2c3d4e4");
  await expect(dialog.getByRole("button", { name: "Erase", exact: true })).toBeDisabled();
  await dialog.getByLabel(/to confirm$/).fill("B2C3D4E5");
  await dialog.getByRole("button", { name: "Erase", exact: true }).click();
  await expect(page.getByText("Household erased.")).toBeVisible();
  await expect(page).not.toHaveURL(/selected=/);
  await expect(page.getByRole("list", { name: "Households" }).getByRole("link")).toHaveCount(4);
});

test("the owner's household can only be viewed", async ({ page }) => {
  await page.goto(`/admin/households?selected=${adminIds.owner}`);
  await expect(page.getByRole("heading", { name: "Arun" })).toBeVisible();
  await expect(page.getByText("The owner's household can only be viewed here.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Erase", exact: true })).toHaveCount(0);
});

test("give Premium days, create a pay link shown once, turn AutoPay off", async ({ page }) => {
  await page.goto(`/admin/households?selected=${adminIds.family}`);
  await page.getByRole("button", { name: "Give Premium days" }).click();
  const premium = page.getByRole("alertdialog", { name: "Give Premium days" });
  await premium.getByLabel("Days of Premium").fill("400");
  await expect(premium.getByRole("button", { name: "Give days" })).toBeDisabled();
  await premium.getByLabel("Days of Premium").fill("30");
  await premium.getByRole("button", { name: "Give days" }).click();
  await expect(page.getByText("Premium days given.")).toBeVisible();

  await page.getByRole("button", { name: "Create pay link" }).click();
  await page.getByRole("alertdialog", { name: "Create a pay link?" }).getByRole("button", { name: "Create link" }).click();
  const shown = page.getByRole("alertdialog", { name: "Pay link, shown once" });
  await expect(shown.getByLabel("Pay link")).toHaveValue("http://127.0.0.1:3032/pay#synthetic-pay-link");
  await shown.getByRole("button", { name: "Done" }).click();
  await expect(shown).toBeHidden();

  await page.getByRole("button", { name: "Turn off AutoPay" }).click();
  await page.getByRole("alertdialog", { name: "Turn off AutoPay?" }).getByRole("button", { name: "Turn off AutoPay" }).click();
  await expect(page.getByText("AutoPay turned off.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Turn off AutoPay" })).toHaveCount(0);
});

test("growth shows households joining, staying and saving records, as charts or tables", async ({ page }) => {
  await page.goto("/admin/growth");
  await expect(page.getByRole("heading", { level: 1, name: "Growth" })).toBeVisible();
  await expect(page.getByRole("group", { name: "Period" }).getByRole("button", { name: "30 days" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await expect(page.getByText("Made a first record", { exact: true }).first()).toBeVisible();
  // 5 of the 6 first savers have had a full day since; 2 of them saved another entry in it.
  await expect(page.getByText("Saved a second entry", { exact: true })).toBeVisible();
  await expect(page.getByText("2 of 5 within a day of the first")).toBeVisible();
  // Exact: "New households" is a panel of its own.
  const households = page.getByRole("region", { name: "Households", exact: true });
  // The table is always there for screen readers, and "Show as table" puts it in the chart's place.
  await expect(households.getByRole("table", { name: "Households and active households by day" })).toBeAttached();
  await households.getByRole("button", { name: "Show as table" }).click();
  await expect(households.getByRole("table")).toBeVisible();
  await expect(households.getByRole("row", { name: /Thu, 5 Nov \(so far\)/ })).toBeVisible();
  const funnel = page.getByRole("region", { name: "From page to first record" });
  await expect(funnel).toContainText("13% of the step before");
  await expect(funnel.getByRole("link", { name: "By source" })).toHaveAttribute("href", "/admin/signups");
  const trial = page.getByRole("region", { name: "Trial set-up" });
  await expect(trial.getByRole("listitem").filter({ hasText: "Finished" })).toContainText("60% of the step before · 3% of cards sent");
  await expect(trial).toContainText("Payment app didn't open");
  await expect(trial).toContainText("9 of the 40 who opened the page last used an app's own browser");

  await page.getByRole("button", { name: "12 weeks" }).click();
  await expect(page).toHaveURL(/\/admin\/growth\?period=12w$/);
  const back = page.getByRole("region", { name: "Coming back" });
  await expect(back.getByRole("columnheader", { name: "Week 3" })).toBeVisible();
  await expect(back.getByRole("row", { name: /Week of 19 Oct/ })).toContainText("60%");
  await page.getByRole("button", { name: "12 months" }).click();
  await expect(back.getByRole("columnheader", { name: "Month 1" })).toBeVisible();
  await expect(trial).toContainText("No household was first sent the trial card in these 12 months.");
});

test("re-check a payment FinBoy hasn't heard back about", async ({ page }) => {
  await page.goto("/admin/payments");
  await expect(page.getByRole("heading", { level: 1, name: "Payments" })).toBeVisible();
  await expect(page.getByText("FBSYNTH0001", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Asha Menon" }).first()).toBeVisible();
  await page.getByRole("button", { name: "Re-check with Razorpay" }).click();
  await expect(page.getByText("Razorpay says FBSYNTH0001 is paid.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Re-check with Razorpay" })).toHaveCount(0);
});

test("tidy stale sign-ups, and read the system settings", async ({ page }) => {
  await page.goto("/admin/signups");
  await page.getByRole("button", { name: "Tidy 2 sign-ups" }).click();
  await page.getByRole("alertdialog", { name: "Tidy sign-ups?" }).getByRole("button", { name: "Tidy now" }).click();
  await expect(page.getByText("Tidied: 2 sign-ups removed.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Nothing to tidy" })).toBeDisabled();
  await page.goto("/admin/system");
  const health = page.getByRole("region", { name: "Health" });
  await expect(health).toContainText("You get an email when something stops working");
  const check = (name: string) => health.getByRole("listitem").filter({ hasText: name });
  await expect(check("Answering on WhatsApp")).toContainText("Working");
  await expect(check("WhatsApp token")).toContainText("Stops working on 4 Jan 2027");
  await expect(check("8 pm job")).toContainText("Not working");
  await expect(check("Backup off the server")).toContainText("Not set up yet");
  await expect(check("Hearing voice notes")).toContainText("On the backup");
  await expect(check("Reading entries")).toContainText("Last known to work on");
  await expect(check("Places for new households")).toContainText("802 left before the waiting list");
  await expect(page.getByRole("region", { name: "Switches" })).toContainText("SIGNUP_ENABLED");
  await expect(page.getByRole("region", { name: "Providers" })).toContainText("Missing");
  await expect(page.getByRole("region", { name: "Service" })).toContainText("0014_admin");
});

test("add an admin, disable another and sign out your other browsers", async ({ page }) => {
  await page.goto("/admin/admins");
  await page.getByLabel("Their email").fill("new.admin@example.test");
  await page.getByRole("button", { name: "Add admin" }).click();
  await expect(page.getByText(TEMPORARY_PASSWORD, { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Hide it" }).click();
  await expect(page.getByText(TEMPORARY_PASSWORD, { exact: true })).toHaveCount(0);
  const colleague = page.getByRole("list", { name: "Admin accounts" }).getByRole("listitem").filter({ hasText: "colleague@example.test" });
  await colleague.getByRole("button", { name: "Disable" }).click();
  await page.getByRole("alertdialog", { name: "Disable this admin?" }).getByRole("button", { name: "Disable" }).click();
  await expect(colleague).toContainText("Disabled");
  await page.getByRole("button", { name: "Sign out the others" }).click();
  await page
    .getByRole("alertdialog", { name: "Sign out your other browsers?" })
    .getByRole("button", { name: "Sign out the others" })
    .click();
  await expect(page.getByRole("list", { name: "Your signed-in browsers" }).getByRole("listitem")).toHaveCount(1);
});

test("the audit log records actions, and signing out ends the session", async ({ page }) => {
  await page.goto(`/admin/households?selected=${adminIds.family}`);
  await page.getByRole("button", { name: "Sign out everywhere" }).click();
  await page
    .getByRole("alertdialog", { name: "Sign this household out everywhere?" })
    .getByRole("button", { name: "Sign out everywhere" })
    .click();
  await expect(page.getByText("Signed out everywhere.")).toBeVisible();
  await page.goto("/admin/audit");
  const first = page.getByRole("list", { name: "Audit entries" }).getByRole("listitem").first();
  await expect(first).toContainText("Signed a household out everywhere");
  await expect(first.getByRole("link", { name: "Asha Menon" })).toHaveAttribute("href", `/admin/households?selected=${adminIds.family}`);
  await page.getByRole("button", { name: /^Admin account/ }).first().click();
  await page.getByRole("menuitem", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/admin\/login$/);
});

test("phones reach the other pages through the tab bar's More menu", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name === "desktop", "the sidebar lists every page on desktop");
  await page.goto("/admin");
  await page.getByRole("button", { name: "More pages" }).click();
  await page.getByRole("menuitem", { name: "Audit log" }).click();
  await expect(page).toHaveURL(/\/admin\/audit$/);
  await expect(page.getByRole("button", { name: "More pages, showing Audit log" })).toBeVisible();
});

test("a lost admin session sends the browser to sign in", async ({ page, api }) => {
  await page.goto("/admin/payments");
  await expect(page.getByText("FBSYNTH0001", { exact: true })).toBeVisible();
  api.admin.signedIn = false;
  await page.getByRole("button", { name: "Refresh" }).click();
  await expect(page).toHaveURL(/\/admin\/login\?next=%2Fadmin%2Fpayments$/);
});

test("every admin page has a task title, one heading and no sideways scroll", async ({ page }) => {
  for (const [path, title] of [
    ["/admin", "Overview · FinBoy admin"],
    ["/admin/growth", "Growth · FinBoy admin"],
    ["/admin/growth?period=12m", "Growth · FinBoy admin"],
    ["/admin/households", "Households · FinBoy admin"],
    [`/admin/households/messages?household=${adminIds.family}`, "Messages · FinBoy admin"],
    ["/admin/payments", "Payments · FinBoy admin"],
    ["/admin/signups", "Sign-ups · FinBoy admin"],
    ["/admin/system", "System · FinBoy admin"],
    ["/admin/admins", "Admins · FinBoy admin"],
    ["/admin/audit", "Audit log · FinBoy admin"],
    ["/admin/password", "Password · FinBoy admin"],
    ["/admin/login", "Sign in · FinBoy admin"],
  ] as const) {
    await page.goto(path);
    await expect(page).toHaveTitle(title);
    await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
    await page.waitForLoadState("networkidle");
    const fits = await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth);
    expect(fits, `${path} is wider than the screen`).toBe(true);
  }
});

test("admin pages are never framed, cached or indexed", async ({ request }) => {
  for (const path of ["/admin", "/admin/login", "/admin/households"]) {
    const response = await request.get(path);
    expect(response.headers()["x-frame-options"], path).toBe("DENY");
    expect(response.headers()["cache-control"], path).toContain("no-store");
    expect(response.headers()["x-robots-tag"], path).toBe("noindex, nofollow");
    expect(await response.text(), path).toMatch(/<meta name="robots" content="noindex, nofollow/);
  }
  expect(await (await request.get("/robots.txt")).text()).toContain("Disallow: /admin");
  expect(await (await request.get("/sitemap.xml")).text()).not.toContain("/admin");
});

test.describe("Home Fund", () => {
  test.use({ scenario: { admin: { fund: "joined" } } });

  test("the panel says who is in it and in what state, never what is in it", async ({ page }) => {
    await page.goto(`/admin/households?selected=${adminIds.family}`);
    const block = page.getByRole("region", { name: "Home Fund" });
    await expect(block).toContainText("Both can see it.");
    await expect(block).toContainText("Sends the money");
    await expect(block).toContainText("from the website");
    await expect(block).toContainText("Totals and categories");
    expect(await block.innerText()).not.toMatch(/₹|\bleft\b|balance/i);
    // The other person's page is one tap away, and has no pay link for someone who never pays.
    await block.getByRole("link", { name: "Leela" }).click();
    await expect(page.getByRole("heading", { level: 2, name: "Leela" })).toBeVisible();
    await expect(page.getByText("Included in their Home Fund")).toBeVisible();
    await expect(page.getByRole("region", { name: "Home Fund" })).toContainText("At home");
    await page.goto(`/admin/households?selected=${adminIds.pilot}`);
    await expect(page.getByRole("region", { name: "Home Fund" })).toContainText("Not in a Home Fund");
  });

  test("include it free, then close it, each confirmed and in the audit log", async ({ page }) => {
    await page.goto(`/admin/households?selected=${adminIds.family}`);
    const block = page.getByRole("region", { name: "Home Fund" });
    await block.getByRole("button", { name: "Include free" }).click();
    const dialog = page.getByRole("alertdialog");
    await expect(dialog).toContainText("at no charge");
    await dialog.getByRole("button", { name: "Include free" }).click();
    await expect(block).toContainText("An admin included it");
    await block.getByRole("button", { name: "Close fund" }).click();
    await expect(dialog).toContainText("AutoPay is cancelled");
    await dialog.getByRole("button", { name: "Close fund" }).click();
    await expect(block).toContainText("An admin closed it");
    await expect(block.getByRole("button")).toHaveCount(0);
    await page.goto("/admin/audit");
    await expect(page.getByText("Closed a Home Fund")).toBeVisible();
    await expect(page.getByText(/now free/)).toBeVisible();
  });

  test("Growth shows how far funds come and where senders are from", async ({ page }) => {
    await page.goto("/admin/growth");
    const funds = page.getByRole("region", { name: "Home Fund" });
    await expect(funds.getByRole("listitem").filter({ hasText: "Both people joined" })).toContainText("61% of the step before");
    await expect(funds).toContainText("3 of the 5 families");
    await expect(funds).toContainText("opened 212 times");
    await page.getByRole("button", { name: "12 months" }).click();
    await expect(funds).toContainText("Nobody started a Home Fund in these 12 months.");
  });
});

test.describe("Home Fund waiting for someone", () => {
  test.use({ scenario: { admin: { fund: "waiting" } } });

  test("an open invitation can be cancelled", async ({ page }) => {
    await page.goto(`/admin/households?selected=${adminIds.family}`);
    const block = page.getByRole("region", { name: "Home Fund" });
    await expect(block).toContainText("The other person hasn't joined.");
    await expect(block).toContainText("Open until");
    await block.getByRole("button", { name: "Cancel invitation" }).click();
    await page.getByRole("alertdialog").getByRole("button", { name: "Cancel invitation" }).click();
    await expect(block).toContainText("no invitation works any more");
    await expect(block.getByRole("button", { name: "Cancel invitation" })).toHaveCount(0);
  });
});
