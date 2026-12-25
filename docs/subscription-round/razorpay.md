# FinBoy Premium on Razorpay

Premium costs ₹99 per month through Razorpay Subscriptions. Customers can set up AutoPay during
their 30-day trial. The first renewal debit starts at the end of trial or existing paid coverage.
Razorpay may show a separate temporary authorization amount. A customer past their trial authorizes
the first paid month during checkout. Each mandate is configured for 60 monthly cycles.

The household session still carries the plan. A signed-in household or an existing WhatsApp
pay-link holder starts checkout and can submit the signed result. The browser gets Razorpay's key
ID, the subscription ID, and an opaque FinBoy checkout ID. Razorpay collects payment contact
details in its Checkout. From a WhatsApp pay link, FinBoy passes on the household's own number, and
the page says so first ([trial set-up round](../trial-setup-round/contract.md)). The number isn't in
the link or in the page's data. For a subscription, Razorpay's window also demands an email address
before it shows a payment app. "Collect email from customers" in its dashboard is off, but covers
one-time payments only.
FinBoy keeps no new card, bank, UPI or contact details.

Only the raw-body signature-verified webhook is exempt from the API's Origin requirement.
Subscribe to `subscription.authenticated`, `subscription.activated`, `subscription.charged`,
`subscription.pending`, `subscription.halted`, `subscription.cancelled`,
`subscription.completed`, `subscription.paused`, `subscription.resumed`, and
`subscription.updated`. PostgreSQL stores the unique event ID and the linked enrollment.
The worker fetches the provider's current subscription state and invoices. It books an invoice
once after verifying the captured INR 9900 payment and applies only that invoice's coverage.
A mandate authorization on its own adds no paid time.

Razorpay runs renewals and retries. The grace period is three days from the end of covered time
when a scheduled collection fails. FinBoy verifies cancellation with Razorpay before ending
AutoPay, suspending or erasing a household. Paid coverage lasts until its recorded end. Admins
turn off AutoPay before granting time that would move the next collection date.

## Development and release

Use Razorpay Test keys with plan `plan_U5t6yWbYn9KLg6`, the disposable billing database and
loopback web/API. The Test webhook needs a public HTTPS ingress that forwards only the webhook
route. Keep the Test and Live secrets separate, and disable an ephemeral Test webhook before
shutting down its ingress. Environment names are in the API's example env file. Run the
[billing release procedure](../production.md#razorpay-subscription-release) for production.

## WhatsApp trial expiry rollout

`WHATSAPP_TRIAL_GATE=off` keeps the previous WhatsApp experience. Set it to `tester` with
`WHATSAPP_TRIAL_GATE_HOUSEHOLD_ID` for one self-serve household. Use the billing CLI
`trial-end <household-uuid> --end-now` to end that trial or `--restore` to use the ordinary
launch/signup rule again. The command rejects paid households and open enrollments.

An expired household's next diary request receives the localized checkout. Account controls
and web access remain available. Set the scope to `all` after the handset trial has confirmed
a real payment and resumed diary access. Set it back to `off` to restore prior chat behavior.

## WhatsApp signup trial

`WHATSAPP_TRIAL_SETUP_REQUIRED` defaults to `false` and controls eligibility at direct WhatsApp
signup. Existing households, owner and pilot access, and web-origin signup keep their current
rules. The rollout needs billing and checkout enabled. Turning off the switch stops enrolling
new households under this rule. Stored eligibility and activated trials keep their dates and access.

Eligible households use the Free plan on the web while waiting to start the trial. The chat diary
saves their first `WHATSAPP_TRIAL_FREE_ENTRIES` (default 5) typed or spoken entries and sends a
Start My Free Trial button after the third (`WHATSAPP_TRIAL_CARD_AFTER`; see the
[day-two round](../day-two-round/contract.md)). After the last, it answers anything new with that
button until Razorpay verifies setup. `0` restores the button from the first message. See
[Start a trial from WhatsApp](../whatsapp.md#start-a-trial-from-whatsapp). The offer shows the
refundable ₹5 verification debit and the first ₹99 subscription debit in IST. A household-bound
quote pins the first payment to 30 days after its two-hour checkout window closes. A changed
date needs a new customer tap. Concurrent checkout attempts reuse the open subscription.

A verified Razorpay subscription activates Premium and the diary through the disclosed first
billing instant. Verified cancellation stops future billing and preserves that trial. Each
household can activate one trial. Only verified ₹99 invoices enter FinBoy's payment history.

For the handset test, set `WHATSAPP_TRIAL_SETUP_TESTER_HASH` privately before enabling the switch.
Use the fresh tester's sender digest from `channel_config(settings).digest("sender", number)`,
with the verified international WhatsApp number as digits only. Only that sender can enter the
new signup flow while the digest is set. Check the displayed billing date, Razorpay authorization
and webhook, restored diary access, and cancellation. Remove the tester scope after verification
to open the flow to all new direct WhatsApp signups. The existing expiry-gate tester retains its
current trial history.

## Stopping AutoPay in WhatsApp (24 December 2026)

A household can also stop AutoPay by typing "stop autopay" in WhatsApp, in any of the three languages
(`docs/safety-net-round/contract.md`). It calls the same `mandates.turn_off` as the website, and FinBoy says
it is off only once Razorpay has confirmed. The owner chose not to message households before their first
charge; their bank or UPI app sends its own notice.

## Home Fund plans (25 December 2026)

The Home Fund has two plans of its own, both in rupees: ₹299 monthly and ₹2,999 yearly. Their IDs go in
`RAZORPAY_FUND_PLAN_ID` and `RAZORPAY_FUND_YEAR_PLAN_ID`; production refuses `HOME_FUND_ENABLED` without them while billing
is on. IDs aren't secrets, and Test and Live plans are separate.

```bash
python -m finboy.services.billing.cli fund-plans --create   # makes the missing ones and prints the two settings
python -m finboy.services.billing.cli fund-plans            # checks both against the prices FinBoy shows
```

- One household may hold two open subscriptions only while it moves from ₹99 to the Home Fund. The ₹99 one is
  cancelled once the Home Fund's is approved, and `cli run` retries until Razorpay confirms.
- `cli run` also cancels the AutoPay of a fund that has closed.
- UPI AutoPay takes yearly payments, and ₹2,999 is under its ₹15,000 limit
  ([Razorpay](https://razorpay.com/docs/payments/subscriptions/supported-payment-methods)). Subscriptions on foreign cards
  have to be activated for the account first ([Razorpay](https://razorpay.com/blog/international-subscriptions-india/)).
