import assert from "node:assert/strict";
import { test } from "node:test";
import { failureCode } from "./razorpay.ts";

test("Razorpay's reasons become fixed codes, and nothing else is passed on", () => {
  const failed = (reason: unknown) => ({ error: { code: "BAD_REQUEST_ERROR", description: "UPI ID someone@bank", reason } });
  assert.equal(failureCode(failed("payment_cancelled")), "cancelled");
  assert.equal(failureCode(failed("payment_declined")), "declined");
  assert.equal(failureCode(failed("request_timed_out")), "timed_out");
  assert.equal(failureCode(failed("incorrect_pin")), "pin");
  assert.equal(failureCode(failed("insufficient_funds")), "funds");
  for (const odd of [failed("something_new"), failed(7), failed("constructor"), {}, null, undefined, "x"]) {
    assert.equal(failureCode(odd), "other");
  }
});
