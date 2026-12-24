import assert from "node:assert/strict";
import { test } from "node:test";
import { isInAppBrowser } from "./in-app-browser.ts";

const android = (wv: string, rest: string) =>
  `Mozilla/5.0 (Linux; Android 15; SM-A155F${wv}) AppleWebKit/537.36 (KHTML, like Gecko) ${rest}`;
const iphone = (rest: string) =>
  `Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) ${rest}`;

test("an app's own browser is told apart from a real one", () => {
  for (const agent of [
    android("; wv", "Version/4.0 Chrome/143.0.0.0 Mobile Safari/537.36"),
    android("", "Chrome/143.0.0.0 Mobile Safari/537.36 Instagram 401.0"),
    android("", "Chrome/143.0.0.0 Safari/537.36 WhatsApp/2.26"),
    iphone("Mobile/15E148"),
  ]) assert.equal(isInAppBrowser(agent), true, agent);
  for (const agent of [
    android("", "Chrome/143.0.0.0 Mobile Safari/537.36"),
    android("", "SamsungBrowser/29.0 Chrome/136.0.0.0 Mobile Safari/537.36"),
    iphone("Version/26.1 Mobile/15E148 Safari/604.1"),
    iphone("CriOS/143.0.0.0 Mobile/15E148 Safari/604.1"),
    "",
  ]) assert.equal(isInAppBrowser(agent), false, agent);
});
