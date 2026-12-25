const NUMBER = /^[0-9]{7,20}$/;

/**
 * FinBoy's public WhatsApp number, read when a page is built, so its button opens the chat from
 * the first paint (docs/ad-journey-round/contract.md). Without it the page asks the API first.
 */
export function publicNumber(): string | null {
  const number = process.env.FINBOY_WHATSAPP_NUMBER ?? "";
  return NUMBER.test(number) ? number : null;
}
