import type { Page } from "@playwright/test";

/** Razorpay's window: pays at once, is closed, or refuses the payment and is then closed. */
export async function interceptRazorpay(page: Page, dismiss = false, refuses = false) {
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
            description: this.options.description,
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
export const openedWith = (page: Page) =>
  page.evaluate(() => JSON.parse(sessionStorage.getItem("razorpay-test") ?? "null") as unknown);
