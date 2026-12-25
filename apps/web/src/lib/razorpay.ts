import type { Checkout, Confirmation, FailureCode } from "./api/billing.ts";

type RazorpayOptions = {
  key: string;
  subscription_id: string;
  name: string;
  image: string;
  description: string;
  prefill?: { contact: string };
  config?: { display: { language: "hi" } };
  theme: { color: string };
  handler: (response: Omit<Confirmation, "checkout_id">) => void;
  modal: { ondismiss: () => void };
};

declare global {
  interface Window {
    Razorpay?: new (options: RazorpayOptions) => {
      open: () => void;
      on?: (event: "payment.failed", heard: (response: unknown) => void) => void;
    };
  }
}

let script: Promise<void> | undefined;
export function loadRazorpay(): Promise<void> {
  if (window.Razorpay) return Promise.resolve();
  if (script) return script;
  script = new Promise<void>((resolve, reject) => {
    const element = document.createElement("script");
    element.src = "https://checkout.razorpay.com/v1/checkout.js";
    const timer = window.setTimeout(failed, 10_000);
    function failed() {
      window.clearTimeout(timer);
      element.remove();
      script = undefined;
      reject(new Error("Razorpay checkout could not load"));
    }
    element.onload = () => {
      window.clearTimeout(timer);
      if (window.Razorpay) resolve();
      else failed();
    };
    element.onerror = failed;
    document.head.append(element);
  });
  return script;
}

const FAILURES = new Map<unknown, FailureCode>([
  ["payment_cancelled", "cancelled"],
  ["payment_declined", "declined"],
  ["payment_failed", "declined"],
  ["bank_technical_error", "declined"],
  ["gateway_technical_error", "declined"],
  ["request_timed_out", "timed_out"],
  ["payment_timed_out", "timed_out"],
  ["incorrect_pin", "pin"],
  ["insufficient_funds", "funds"],
]);

/** Why an attempt failed, as one of FinBoy's own codes. Razorpay's text can hold a UPI ID or a
 *  bank's words, so none of it leaves the page. */
export function failureCode(response: unknown): FailureCode {
  const error = typeof response === "object" && response !== null && "error" in response ? response.error : null;
  const reason = typeof error === "object" && error !== null && "reason" in error ? error.reason : null;
  return FAILURES.get(reason) ?? "other";
}

type WindowOptions = {
  /** What Razorpay's window says is being paid for. */
  description?: string;
  /** Razorpay's own languages include Hindi but not Malayalam. */
  hindi?: boolean;
  onFailed?: (code: FailureCode) => void;
};

/** Opens Razorpay's window; null when it is closed without a payment. */
export async function openRazorpay(
  checkout: Checkout,
  { description = "FinBoy Premium · ₹99/month", hindi, onFailed }: WindowOptions = {},
): Promise<Confirmation | null> {
  await loadRazorpay();
  const Razorpay = window.Razorpay;
  if (!Razorpay) throw new Error("Razorpay checkout could not load");
  return new Promise((resolve) => {
    const widget = new Razorpay({
      key: checkout.key_id,
      subscription_id: checkout.subscription_id,
      name: "FinBoy",
      image: new URL("/brand/finboy-icon-192.png", window.location.origin).href,
      description,
      ...(checkout.prefill_contact ? { prefill: { contact: checkout.prefill_contact } } : {}),
      ...(hindi ? { config: { display: { language: "hi" } } } : {}),
      theme: { color: "#fed234" },
      handler: (response) => resolve({ ...response, checkout_id: checkout.checkout_id }),
      modal: { ondismiss: () => resolve(null) },
    });
    if (onFailed) widget.on?.("payment.failed", (response) => onFailed(failureCode(response)));
    widget.open();
  });
}
