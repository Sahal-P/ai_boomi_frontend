/**
 * An app's own browser (a WebView), which often can't open a payment app. The API classes the same
 * User-Agents for its totals (`services/billing/setups.py`); keep the two in step.
 */
export function isInAppBrowser(userAgent: string): boolean {
  if (/; wv\)|WhatsApp|Instagram|FBAN\/|FBAV\/|FB_IAB/.test(userAgent)) return true;
  return /iPhone|iPad/.test(userAgent) && !userAgent.includes("Safari/");
}
