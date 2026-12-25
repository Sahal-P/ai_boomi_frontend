# WhatsApp ledger questions

This channel answers text and voice **questions** about FinBoy's email-derived
ledger. It calls the same assistant and speech functions as the web app. Since the
capture round it also accepts UPI/payment screenshots, which can only create records
waiting for review (see the screenshot section below). It cannot confirm or change
transactions, recommend securities, run broadcasts, or send unsolicited financial
updates. Uncertain transactions are reviewed in FinBoy on the demo computer; local web
URLs are removed from phone replies.

## Current real setup (24 October 2026, IST)

- Existing **ai_boom Messaging Demo**, App ID **953180210789448**, **SAHAL** portfolio
  reused. No new Meta app, business phone, production registration, or billing change.
- Chrome resolved using the `sahlcyprus@gmail.com` account/stable extension identity.
  Human completed login. Previously approved test recipient retained privately.
- **Graph v26.0** confirmed in current Meta docs, OAuth dialog, and live Graph reads.
  The original token's debugger returned the correct app and WhatsApp management/
  messaging scopes, but `is_valid=false`; it expired 23 October, 09:00 UTC. Phone and
  WABA requests returned 401/code 190. App-secret authentication succeeded.
- Human completed the existing-settings token renewal. Live debugger confirms a
  valid token for this app with both WhatsApp permissions; phone and WABA reads
  return 200. Actual expiry is **24 October 2026, 03:30 IST** (23 October 22:00 UTC).
  No permanent system-user credential or wider scope was created.
- A temporary HTTPS tunnel forwards only to the restricted ingress described below.
  Before registration, public probes returned 404 for `/`, `/docs`, `/openapi.json`,
  health, money, transactions, privacy, assistant, arbitrary send, trailing-slash
  webhook, and unsupported methods. Correct verification challenge returned 200.
- Meta's actual app-subscription POST returned success; a fresh GET confirmed the
  active `whatsapp_business_account` subscription, exact callback, and `messages`
  field. The separate WABA subscription was absent; its POST returned success and
  a fresh GET confirmed this existing app. These checks do not establish delivery.
- Public synthetic signature/unknown-sender probe returned 200 without a receipt;
  tampered exact bytes returned 403. No message was sent by those probes.
- A real allowlisted text question reached the signed webhook. The frozen runtime
  correctly recorded `assistant_unavailable` and sent its truthful text fallback;
  Meta's delivery callback reached **read**. This is a real text transport result,
  not a successful ledger answer or a claim from mocks.
- Follow-up verification uses fixed assembled commit `cbd2ed2` plus Agent 5's narrow
  `b651d69` audio-error fix (local verifier head `249a1e8`) in the separate
  managed `finboy-whatsapp-live` worktree, still API 8014 and database finboy_p4.
  No moving integration HEAD or other agent's runtime was changed. Its actual demo
  import processed all 42 synthetic emails; actual money APIs matched the truth
  table. The explicitly specified Hotel Arya correction was applied through the
  local review API; English/Hindi/Malayalam assistant HTTP answers each returned
  the correct corrected food fact. No WhatsApp ledger mutation was introduced.
- Latest read-only metadata confirms a second real inbound text completed on the
  assembled shared-assistant runtime, language `en`, no error. Its text reply reached
  **read**. Together with the earlier fallback, two text deliveries are READ. Question
  and answer contents were not retained or printed.
- There is still **no audio receipt or audio delivery**. The human explicitly deferred
  voice acceptance. Actual incoming media/STT and delivered/playable synthesized MP3
  remain unverified; an ambiguous combined text/voice confirmation is not audio proof.

## Private settings

Secrets reside in `~/.config/finboy/secrets.env` and ignored `apps/api/.env`, mode
600. Never print them or put them in frontend variables. Settings do not implicitly
load the private secrets file: copy required values privately into the API env.
The historical prototype's credentials were migrated privately; its old standalone
application is not used.

Required when enabling the channel:

- `WHATSAPP_ENABLED=true`
- `WHATSAPP_APP_ID` (the existing app above)
- `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_ACCESS_TOKEN`
- `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_BUSINESS_ACCOUNT_ID`
- `WHATSAPP_GRAPH_API_VERSION=v26.0` after the actual capability check
- `WHATSAPP_SENDER_ALLOWLIST_JSON`: a private JSON object mapping the explicitly
  approved provider sender ID (country code and digits, no plus) to `LOCAL_USER_ID`
  or, for the village pilot, to an enrolled pilot household's UUID (at most 10 pilot
  households; see [the pilot contract](pilot/contract.md)). No identity is guessed or
  paired from inbound traffic. At most 100 mappings. Messages from a mapping whose
  household does not exist or is not `LOCAL_USER_ID`/`pilot = true` are ignored.
  Outbound addressing adds the leading plus to avoid country-code ambiguity.
- Existing stable `TOKEN_ENCRYPTION_KEY`: domain-separated HMAC key for sender and
  content hashes. Preserve it across Meta token refreshes and restarts. Rotating it
  without migrating bindings loses consent identity and must be planned separately.

Optional: `WHATSAPP_TIMEOUT_SECONDS` (default 15),
`WHATSAPP_MAX_WEBHOOK_BYTES` (default 262144, upper bound 1048576),
`WHATSAPP_REMINDER_TEMPLATE` (the approved pilot reminder template's name, lowercase
letters, digits and underscores; blank means reminders follow replies instead).
The ingress has its own stricter fixed 256 KiB limit and 15-second body deadline.
The channel stays unavailable when disabled/misconfigured; health and imports remain
usable. App ID, WABA, phone, raw sender and credentials are never logged.

For this worktree use API 8014, web 3014, disposable database `finboy_p4`, exact
localhost/127.0.0.1 CORS origins, and `DEMO_TODAY=2026-10-28`. Migration
`0003_whatsapp` is additive with `down_revision=0002_phase1`. No ledger schema changes.

## Webhook-only HTTPS ingress and restart

Run from the owned worktree with its private API env already checked:

```sh
API_PORT=8014 pnpm dev:api
uv run python -m finboy.services.whatsapp.ingress --api-port 8014 --port 8094
ngrok http 127.0.0.1:8094 --inspect=false --log=false
```

The ingress is a stateless ASGI proxy, not a second FastAPI application or persistent
service. It binds loopback, uses a fixed loopback upstream, passes only the exact
GET/POST `/api/v1/whatsapp/webhook`, denies encoded/other paths and methods, bounds
request/response size and time, rejects redirects, strips unrelated headers, and
uses the redacted application log formatter. Ngrok inspection is disabled so it
does not retain raw webhook bodies in its local inspector. **Never tunnel 8014,
8000, the web app, or the PostgreSQL port.** No arbitrary send endpoint exists.

Read the current HTTPS URL from ngrok's local management API at 127.0.0.1:4040.
The current session's URL is also in `/tmp/finboy-whatsapp-ingress-url`; do not assume
it survives a tunnel restart. Keep the app/ingress/tunnel running together for a
demo. Stopping these processes closes access; keep shared PostgreSQL running.

Before registering/replacing the callback, prove over its **public HTTPS URL**:

1. GET `/docs`, `/api/v1/health`, `/api/v1/money/summary`, `/api/v1/transactions`,
   `/api/v1/privacy/imported-data`, `/api/v1/assistant/ask`, `/api/v1/whatsapp/send`,
   and `/api/v1/whatsapp/webhook/` return 404. PATCH/DELETE/OPTIONS webhook return 404.
2. GET exact webhook with correct `hub.mode=subscribe`, private verify token, and a
   bounded numeric challenge returns only that challenge. Wrong token/mode fails.
3. Signed unknown sender is admitted as a harmless no-op; tampering fails 403.

Register only `HTTPS_BASE/api/v1/whatsapp/webhook`, the private verification token,
and `messages` field for `whatsapp_business_account`, using the existing app's
Dashboard or official app-subscriptions API. A changed temporary URL needs a new
verification. No whole-API forwarding fallback is permitted. Agent 5 consumes this
same ingress for 8015/final 8000 only after checking the assembled environment.

## Token renewal, subscriptions, and approved live tests

The human finishes Meta login, 2FA, consent, recipient verification, and billing.
Reuse previous settings when Meta offers them; do not create a new app or repeat
recipient verification if the existing approved recipient remains valid.

Renew the temporary token in the existing app's **Step 1. Try it out → Generate
token**. Copy it directly into private env files without terminal/chat output.
Restart the API because settings are loaded at startup. Using official APIs:

1. Debug token with the app credential; check `is_valid`, matching app ID, expiry,
   and `whatsapp_business_messaging`/`whatsapp_business_management` grants. Keep all
   input-token query strings out of logs. Check the actual phone/WABA assets.
2. GET `/{WABA_ID}/subscribed_apps` must include the existing app; if missing, POST
   that edge with the authorized WhatsApp token, then GET again. App callback
   registration and app-to-WABA subscription are separate requirements.
3. GET `/{APP_ID}/subscriptions` must show active `whatsapp_business_account`, the
   current restricted callback, and `messages` under the verified version.
4. The human sends a **fresh inbound** question from the approved recipient. This
   opens the 24-hour service window; the channel sends free-form replies only in
   response to a fresh question inside that window. No unsolicited template or
   financial update is sent by this implementation.
5. After Agent 1/3 integration and real ledger import, test text plus a short voice
   question in each language. English: “How much did I spend on food this month?”
   Hindi: “इस महीने खाने पर कितना खर्च हुआ?” Malayalam: “ഈ മാസം ഭക്ഷണത്തിന് എത്ര
   ചെലവായി?” Also try Hinglish/Manglish and explicit `en`, `hindi`, `ml` commands.
6. Inspect **actual received replies on the human's phone**, text and playable MP3.
   Record language, text/audio result, receipt state, and delivered/read status only.
   Do not retain question text, audio, full phone IDs, or financial screenshots.
7. `STOP` disables replies durably; ordinary questions then do not reach the
   assistant. `START` re-enables only an already private-allowlisted sender.
   Unknown senders never get access or a financial response. Language defaults to
   auto detection; explicit language commands persist the preference.

Graph 200 with a message ID means accepted for processing. Delivery requires
`delivered`/`read` webhooks plus the phone inspection. `sent`, missing callbacks,
provider errors, and a historical prototype send do not establish this channel's
successful delivery. A test account does not establish public production eligibility.

## Admission, privacy, failures, and retention

GET validates mode/token with constant-time comparison, rejects duplicate params,
and echoes only a numeric 1–128-character challenge. POST caps exact raw bytes and
verifies `X-Hub-Signature-256` **before JSON parsing**. It validates object, WABA and
phone context; the app secret proves app context. Unsupported message kinds/fields
are acknowledged safely. Image messages go only to the screenshot capture flow below;
captions and webhook-supplied URLs are ignored.

Only allowlisted senders create bindings, except unknown numbers while self-serve sign-up is on
(see [self-serve households](#self-serve-households-27-october-2026)). PostgreSQL retains user UUID, keyed sender/
content hashes, inbound/outbound provider IDs, language preference, enabled flag,
fixed processing/delivery states and timestamps. It never retains raw sender/phone,
webhook JSON, question, transcript, audio, or financial answer. No file/queue/cache
stores those payloads. Transport metadata currently remains in the disposable local
DB until explicitly removed; consent must be preserved when introducing a retention
job. Imported-ledger deletion does not implicitly re-enable a stopped WhatsApp binding.
Meta/WhatsApp retain content under their own policies; uploaded Cloud API media can
persist 30 days per Meta's media documentation. Local memory-only processing does
not imply deletion of messages from the user's phone or Meta.

Admission commits before 200 and scheduling FastAPI `BackgroundTasks`. Unique inbound
IDs prevent concurrent/retried admission. Atomic `admitted → processing` claims and
unique `(receipt, delivery kind)` prevent duplicate assistant calls/sends. STOP and
send admission serialize on the binding. This is **not exactly-once delivery**.
The transport records `sending` before network I/O, then `sent` (accepted), `failed`,
or `unknown`; unknown timeouts/5xx/malformed success are never blindly retried.
A delivery callback updates only a known outbound ID for its approved hashed sender;
provider status tracks sent/failed/delivered/read separately and monotonically.
A callback arriving before its provider ID was durably recorded can be missed; an
uncertain send remains unknown and requires a fresh inbound question.

FinBoy uses Meta's native typing indicator for inbound messages it will answer. This
also marks the message as read. WhatsApp clears it when FinBoy replies or after
25 seconds. The indicator request runs alongside reply processing with a two-second
deadline. Its failure has no effect on the reply.

Media is resolved by authenticated Graph media ID with the expected phone ID; webhook
or user-supplied URLs are never fetched. The returned URL must be HTTPS on the exact
allowlist (`lookaside.fbsbx.com`, `mmg.whatsapp.net`), without credentials/custom port
or redirects. Both metadata and streaming bodies are bounded, MIME/size/SHA-256 are
verified, and provider reads have deadlines. Incoming audio is at most 3 MiB; shared
Agent 3 transcription bounds decoding/duration to 30 seconds. OGG/Opus, MP3, MP4,
AAC and AMR route to that service; unsupported/invalid decode gives a truthful text
fallback. Synthesized MP3 is uploaded with `audio/mpeg`, then sent by media ID. If
TTS/upload/audio send fails, the already correct text reply is preserved. No fake audio.

A restart can interrupt memory-only work. `interrupt_stale(session, before=...)`
marks admitted/processing receipts older than ten minutes `interrupted` and stale
`sending` deliveries `unknown`. It runs before new admission; Agent 5 is asked to
invoke it at startup too. It never replays payloads that were not retained. Duplicate
old provider IDs stay suppressed; the user must send a fresh request. Failure logs
contain fixed operational events only, never exception messages or message content.

## Verification

- `uv sync --locked --all-packages`, `pnpm install --frozen-lockfile`, env setup passed.
- `pnpm db:migrate`, `pnpm db:check` passed on `finboy_p4`; no schema drift.
- WhatsApp unit/HTTP and local PostgreSQL tests cover signatures/tampering, challenge
  failures, context, body limits, unknown senders, language routing/commands, status
  events, duplicate/concurrent admission, actual concurrent HTTP→DB→shared-service
  fakes, atomic claims, schema constraints, restart interruption, provider auth/quota,
  expired/oversize/bad-MIME/redirected media, STT/TTS failure, send uncertainty, no
  retry, phone-safe review guidance and log redaction. Fakes never establish live TTS.
- `pnpm check` and `pnpm build` passed. Full `pnpm test:integration` is limited by
  inherited database-name guards, the old exact `0002_phase1` assertion, and one
  transient connection timeout; owned PostgreSQL tests pass. Shared requests are
  recorded in `docs/handoffs/agent-4-dependencies.md` for Agent 5.
- No Next.js changes or UI screen is owned by this channel; viewport/microphone UI
  QA belongs to Agent 2/3/5. No phone-delivery screenshot is claimed or fabricated.

## Official references inspected

Meta pages were read in Chrome on 24 October because the search fetcher returned 429:

- [Webhook endpoint and signature verification](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint)
- [Media APIs, expiry, MIME/codec limits](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/media)
- [Getting started, tokens and service window](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started/)
- [Service messages and delivery status](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/send-messages)
- [App subscriptions API](https://developers.facebook.com/docs/graph-api/reference/app/subscriptions/)
- [Meta's WABA subscription API example](https://www.postman.com/meta/whatsapp-business-platform/request/26gui66/subscribe-to-a-waba)

## Post-handoff integration observations

The assembled service adds a fixed `InvalidAudio(ValueError)` input exception.
Agent 5 fixed its STT/TTS text-fallback handling in narrow commit `b651d69`. That
explicit shared fix was consumed only in the temporary live verifier (`249a1e8`),
without changing the original frozen-base source branch. Focused processor tests
22/22 and assembled `pnpm check` (365 backend unit tests, 10 web tests, strict TS)
pass. No Agent 5 checkout/runtime/source was edited after ownership handoff.

## Human decision — voice verification deferred

On 24 October 2026 the human explicitly selected **Keep the voice check pending**.
Do not wait for or request another voice recording in this round. WhatsApp incoming
audio, STT/TTS response and actual phone audio playback remain unverified. The real
text fallback round trip remains verified through Meta READ status; actual local
ledger/assistant answers in en/hi/ml passed in the isolated assembled verifier.
Existing approved ingress/runtime/ports are left intact for integration coordination;
no further live voice message was sent or synthesized by this deferred check. Resume
the human phone voice acceptance only when the human requests it.

## Feature status — 24 October 2026

Recorded from code and the evidence above, before the capture round changes anything.

| Capability | Status |
| --- | --- |
| Text questions | Implemented. One allowlisted test number reached Meta READ through the local restricted ingress and tunnel. Production WhatsApp is disabled. |
| Voice notes | Implemented in code: Graph media download, shared transcription, shared assistant, text reply, then an MP3 reply. Never verified on a real phone; the human deferred voice acceptance. |
| Live voice calls | Not implemented. The channel is message-based questions and answers. |
| UPI/payment screenshots | Not implemented. The webhook acknowledges and ignores image messages; this was a documented non-goal. |
| Speech-to-text provider | OpenAI `gpt-transcribe`, shared with the web microphone. No Groq integration. |

The capture round (`docs/capture-round/contract.md`) adds Groq transcription for
English/Hindi and screenshot capture into the review queue. Its outcomes are recorded
in that document, not assumed here.

## Screenshot capture (capture round)

An allowlisted, enabled sender inside the 24-hour window may send a JPEG/PNG payment
screenshot. The webhook admits it as an `image` receipt; only the Graph media ID and MIME
are read. The processor downloads it through the same bounded Graph media path (5 MiB,
host allowlist, MIME/size/SHA-256 checks), validates and re-encodes it through
ffprobe/ffmpeg pipes, and asks OpenAI vision (`OPENAI_VISION_MODEL`, `store=false`) for a
verbatim transcript plus proposed payment fields.

Code accepts a proposed field only when it appears in the transcript, refuses pending,
failed, requested or reversed screens, and writes one line such as
`Rs. 500.00 paid to Ravi Kumar via UPI on 24-10-26 10:42, UPI Ref: 612345678901`. That
line runs through the `.eml` import pipeline as source/mode `whatsapp_image`, so the UPI
reference is pseudonymized before storage. A screenshot-only record cannot exceed 0.706
confidence and always waits for review; a matching bank alert merges with it by reference.

Replies (en/hi/ml): saved for review with amount and payee, already in FinBoy, no
completed payment found, busy importing, unreadable image, or capture unavailable.
Receipt error codes: `invalid_image`, `capture_busy`, `capture_unavailable`. Captions,
images, transcripts and proposed fields are never stored or logged. Capture is
unavailable when `OPENAI_VISION_MODEL` is unset or extraction runs offline/rules-only.

Not verified live: no real Meta image webhook, no live OpenAI vision call, and no phone
reply. Production WhatsApp stays disabled.

## Subsequent production activation

The human explicitly enabled production on 24 October 2026. This supersedes the
disabled status above: the existing private allowlist is active, Meta's verified
callback points to `finboy-api.antlegs.in`, and actual production text replies have
reached `read`. See [production activation](production.md#whatsapp-production-activated--24-october-2026)
for the verified token expiry, configuration and operational checks.

The screenshot reader's real OpenAI synthetic-image capability check passed with
`gpt-6-luna`; screenshot-only records remain review-only. Real phone image capture and
voice playback are still unverified, and the prior voice deferral remains in effect.

## Village pilot households (26 October 2026)

The human approved a Hindi, WhatsApp-first village pilot; [the pilot contract](pilot/contract.md)
is binding and supersedes this document only as written there. Everything below applies only
to households with `users.pilot = true`. The owner's household keeps the question flow above
unless the owner switches the dogfood flag on (`pilot.cli owner on`).

- A consent card (text and voice) gates every pilot household, in English unless the first
  message shows Hindi or Malayalam ("Reply language" below); बंद/शुरू work like STOP/START.
- Voice or text statements ("दूधवाले को 500 दिए") become one `whatsapp_voice` line through the
  import pipeline, always into review. FinBoy replies with a confirm card and reply buttons
  (हाँ, रकम बदलें, नहीं) plus a Hindi voice readback. Taps go through the versioned review
  decisions with undo. Screenshots use the same card.
- Spoken dues, the paid and next-month flows, opt-in reminders (an approved template, or a card
  after the next reply) and the "हिसाब" weekly summary are described in the contract.
- New receipt kind `button`; new delivery kinds `interactive` (a reply with buttons) and
  `reminder` (a due card after the reply), each at most once per inbound message. Template
  reminder statuses update `whatsapp_reminders` only for the matching household's number.
- Prompts keep only IDs, a keyed fingerprint, state and expiry. No message text, transcript,
  audio or image is stored, as before.

## Self-serve households (27 October 2026)

[The sign-up contract](signup-round/contract.md) is binding and supersedes this document only as
written there. Everything below applies only while `SIGNUP_ENABLED` is on, plus to households
that joined while it was.

- **Admission:** a message from an unknown number creates a household that has not agreed yet
  and its binding: the sender HMAC as before, plus a Fernet-encrypted copy of the number. At
  most 200 such households exist at once (newer numbers are ignored), and any that never agree
  are removed after 7 days. When `SIGNUP_LIMIT` households have agreed, FinBoy says it is full;
  JOIN keeps a place in `signup_waitlist` (encrypted number) and removes the new household.
- **Language:** replies follow each message ("Reply language" below). `english.py` mirrors `hindi.py` name for name, and English amounts
  ("five hundred", "2.5k", "1,250") are read like Hindi ones. STOP/START and बंद/शुरू both work.
- **Consent:** the self-serve consent card gates everything; No erases the new household.
- **Login codes:** "FinBoy login code XXXX-XXXX" from a self-serve, owner or new number gets a
  card naming the browser that asked; ✅ confirms the waiting web login, ❌ declines it. Pilot
  households are told the web isn't part of the pilot. Codes are stored only as HMACs.
- **Diary:** the pilot flows above (records, confirm cards with undo, dues, हिसाब/summary).
  Reminders stay pilot-only, so self-serve households are not offered them.
- **Daily limits:** each text or voice message from an agreed self-serve household counts
  toward `DAILY_AI_LIMIT` or `DAILY_VOICE_LIMIT`; over the limit FinBoy replies "try again
  tomorrow". Button taps never count.
- New receipt error codes: `signup_full`, `login_expired`, `usage_limit`,
  `web_not_available`. Nothing new is stored about messages: no text, audio, image, transcript
  or login code.

## Malayalam households (28 October 2026)

[The Malayalam voice contract](malayalam-round/contract.md) applies.

- **Language:**
  - a text in Malayalam script, or in Manglish, is answered in Malayalam ("Reply language"
    below);
  - `ml`, `malayalam` or `മലയാളം` chooses it at any time. Before agreeing, a choice brings the
    consent card in that language; afterwards, a short "chosen" note.
  - The owner's question flow keeps its own language replies.
- **Copy:** `malayalam.py` mirrors `english.py` and `hindi.py` name for name (a test checks
  this). It covers consent, cards, buttons of at most 20 characters, dues, the "കണക്ക്" week
  summary, and the sign-in, sign-up and link cards. നിർത്തുക/നിർത്തൂ and തുടങ്ങുക/തുടങ്ങൂ work
  like STOP/START.
- **Voice:**
  - voice notes get a language hint only after a choice; otherwise speech-to-text detects
    the language (Sarvam when `SPEECH_TRANSCRIBE_PROVIDER=sarvam`);
  - spoken replies use Bulbul when `MALAYALAM_TTS_PROVIDER=sarvam`;
  - amounts can be digits or Malayalam number words (20 November 2026; see "Missing amounts").
- **Unchanged:** buttons, undo, daily limits, the pilot's Hindi reminder template and the
  no-storage rules. WhatsApp never merges or deletes.

## Reply language (29 October 2026)

The human asked for English by default, replies in each person's own language, and a way to choose.
This supersedes the language rules in the sections above (`services/whatsapp/language.py`).

- **Someone new gets English.** Nothing is assumed from a voice note or photo: the consent card goes
  out before anything is transcribed. Village pilot households start in English too (the human's
  choice).
- **Each message decides:**
  - typed text, by its script or its Hinglish/Manglish words. This is the web assistant's "Match my
    question" detector, which now also knows everyday money words such as diye, kharcha, koduthu and
    kitti;
  - a voice note, by what speech-to-text heard.
- **No language in the message:** a greeting ("Hi", "Hi FinBoy"), a single word like "ok", digits,
  emoji, a button tap, a photo, STOP/START or FinBoy's prefilled login line. These get the language
  FinBoy last used with that person (`whatsapp_bindings.last_language`).
- **A choice sticks** until the person picks another:
  - `en` or `english`;
  - `hindi`, `हिंदी` or `हिन्दी`;
  - `ml`, `malayalam` or `മലയാളം`.

  A bare `hi` is a greeting, not Hindi. Voice notes get a language hint only after a choice. The
  consent cards name the words ("हिंदी: hindi · മലയാളം: ml").
- **Questions** in the diary are answered in the question's own language unless one was chosen.
- **Migration `0010_whatsapp_last_language`** cleared the languages stored earlier. They came from
  code defaults (Hindi for diary households) or from "hi" greetings, not from choices.

## Money manager (29 October 2026)

Diary households' money is saved at once, and FinBoy asks first only when it is unsure (₹50,000 or
more, a possible duplicate, or a typed entry matching a screenshot, bill, SMS or email record). The
[money manager contract](money-manager-round/contract.md) has the full behaviour. In short:
- several items per message, photos of bills and pasted bank SMS (numbers masked before the model);
- saved cards with Undo (then Put it back), Amount and Category; Category is a WhatsApp list
  message (`interactive.list_reply`, the same `fb1:<prompt>:<choice>` IDs) and typing a category
  works too;
- the category chosen for a payee is remembered for its next entries;
- "today", "this week" and "this month" are calculated replies, with budgets ("food budget 5000")
  and a savings goal ("save 5000 a month");
- an opt-in monthly check-in template (`WHATSAPP_CHECKIN_TEMPLATE`), sent by
  `finboy.services.pilot.cli checkin` from `deploy/finboy-checkin.timer`.

**Self-serve replies.** Until this round the Meta client refused every number outside the private
allowlist, so self-serve households got no reply. `send_reply` now vouches for a number only after
matching it to its own self-serve binding, and only for that message's client.

## Fast decisions (30 October 2026)

With `TRIAGE_ENABLED`, Liquid AI's d1-ultra sorts each diary message and photo while the OpenAI call
runs ([contract](triage-round/contract.md)). When it is sure:
- one payment with no payee named ("chai 20", "salary 30000 aayi"), a budget or a savings goal is
  read by code, with d1-ultra's category, and saved as before;
- a check-up in other words ("aaj ka kharcha batao", "is hafte ka hisaab dikhao") gets the today,
  week or month check-up;
- a greeting gets the "not sure" reply;
- a photo that is neither a payment screen nor a bill gets the existing "send a payment screenshot
  or a bill photo" reply without a vision read.

A named payee, several items, a pasted bank SMS or a due still go to the statement model, as does
anything d1-ultra is unsure of. d1-ultra gets the masked text and a small JPEG of the cleaned photo;
nothing is stored. `whatsapp.processed` logs each message's reply time.

## Google Pay statements (31 October 2026)

Specified in the [statement round contract](statement-round/contract.md). While
`STATEMENT_IMPORT_ENABLED` is true (`ChannelConfig.statements`), a `document` message of type
`application/pdf` (10 MB at most, downloaded through the bounded Meta media path) is read as a
Google Pay statement with the web's reader and importer; other document types get the existing
"can't read this" reply, and while the flag is off documents are ignored as before. Diary
households agree to the terms first. No AI is used. The reply follows the household's reply
language: the rows and period, paid and received both matching Google Pay, new / already in
FinBoy / to check, regular payments and small payments a month, and — for web households only —
a link to Reports for the statement's months. Every other outcome is one plain line. Receipts
keep kind `document` and a fixed code (`invalid_document`, `document_unavailable`,
`capture_busy`); the PDF, its phone number and email are never stored. WhatsApp never removes an
import or merges records.

## Premium (2 November 2026)

The [Razorpay cutover](subscription-round/razorpay.md) sets the ₹99 monthly AutoPay price in
English, Hindi and Malayalam. Existing WhatsApp links open that checkout.

Specified in the [subscription round contract](subscription-round/contract.md). Only while
`BILLING_ENABLED` is true, and only for self-serve households on the Free plan (pilot households
and the owner are always included):
- a voice note, a photo or screenshot, a statement PDF, or a question that needs an AI answer
  gets one short reply in the household's reply language (`PREMIUM_VOICE`, `PREMIUM_PHOTO`,
  `PREMIUM_STATEMENT`, `PREMIUM_ASK`) with a 7-day pay link, and for voice how to type it
  instead. Nothing is downloaded, transcribed or counted against the daily limits first, and the
  receipt records the fixed code `premium_required`;
- typed entries, Undo/Amount/Category and the "today / this week / this month" check-ups stay
  free;
- inside the 24-hour window, a reply gains one line with the pay link when the trial has 3 days
  left, on its last day, after it ends, and when an AutoPay renewal fails — once per stage. No
  message is sent outside the window.

The pay link (`<WEB_APP_URL>/pay#<token>`) opens without sign-in in the same language and returns
to a result page with **Back to WhatsApp**.

## Advisor (7 November 2026)

With `ADVISOR_ENABLED` ([contract](advisor-round/contract.md)), questions and everyday chat go to
the advisor for every household, in the household's language: it answers from the household's own
figures, keeps the conversation going for six quiet hours and remembers lasting facts ("I'm saving
for a bike", "Ramesh is the milkman"). A reply adds "📝 Saved to memory" when it saved something.
Money entries, dues, budgets, goals and the today / week / month check-ups work as before; voice
notes, photos and statements stay Premium. Commands that need no model, in English, Hindi and
Malayalam: "memory off" / "memory on" (मेमोरी बंद / चालू, മെമ്മറി ഓഫ് / ഓൺ), "forget everything"
(सब भूल जाओ, എല്ലാം മറക്കൂ) and "clear chat history". The question's words and the answer are kept
as the household's chat; audio and diary messages are not.

Phase 2:
- **Diary facts.** A diary message can also teach a lasting fact without an extra model call. For
  example, "Ramesh doodhwale ko 60 diye" saves "Ramesh is the milkman", and the entry's reply ends
  with "📝 Saved to memory" the first time only. Only the fact is kept, never the message. This
  needs both the advisor and the household's memory on.
- **Guide sources.** An answer based on FinBoy's money guides ends with "📚 From FinBoy's money
  guides: …", giving each guide's official site.

Phase 3, the proactive coach, with `COACH_ENABLED` as well
([contract](advisor-round/contract.md#phase-3-the-proactive-coach)):
- **Opt-in.** "🔔 Coach me" under the "this week" check-up, or "coach on" / "coach off" (कोच चालू /
  बंद, കോച്ച് ഓൺ / ഓഫ്). STOP stops everything, as before.
- **What it says.** At most one short nudge a day, 08:00–20:00 IST, about the most important thing
  it noticed: the Sunday recap, a due within two days, a budget over or near its limit, a payment
  far above the usual, the month's salary or wages arriving, the savings goal from the 20th, or a
  newly regular payment. A day with a check-in or due reminder gets no nudge, and no nudge is sent
  twice.
- **How it arrives.** Inside the 24-hour window, the advisor writes it with the household's memories
  (figures checked against FinBoy's own; a code-written line otherwise), with a "🔕 Stop coaching"
  button that works on older nudges too. Outside the window, only the approved
  `WHATSAPP_COACH_TEMPLATE` (`finboy_coach_update`) carries the code-written line. Without it,
  nudges wait until the household writes again.
- **What is kept.** The nudge joins the household's chat, so "how?" continues it. Its claim row in
  `advisor_nudges` holds a kind, a keyed period digest, the date and the delivery state. Meta's
  delivery statuses update it only for the household's own number.
- **Timer.** `python -m finboy.services.pilot.cli coach` from `deploy/finboy-coach.timer` (hourly
  09:00–19:00 IST) prints counts only.

## Missing amounts (20 November 2026)

When a diary message has everything but the amount, FinBoy asks for it. Since 23 December 2026 the
question names the item ("How much for tea? Send just the number, like 20."), in the household's
language; without a safe name it is "How many rupees?".
- **The next message.** If it is only an amount ("700", "₹700", "पचास", "എഴുനൂറ് രൂപ"), it
  completes that entry. The entry is then saved like any other, with Undo, Amount and Category,
  without another model call.
- **Anything else.** Any other message, a button tap or a photo is read as usual and forgets the
  entry. A voice answer that cannot be heard, or asking for the Excel file, keeps it waiting.
- **Counting.** `diary.amount_recovered` and `diary.amount_abandoned` (`replaced` or `expired`) give
  any week's recovery rate, with no content.
- **Where it waits.** The entry (kind, payee, category, mode, day) waits in the API process's memory
  for at most ten minutes. It is never written to the database or a log, and a restart forgets
  it. The API runs one worker (`deploy/finboy.service`).
- **Credits and top-ups.** The diary reader now treats bought credits, a top-up or a recharge as
  money spent, also when written in Malayalam (ക്രെഡിറ്റ്സ്). In live checks, OpenAI and DeepSeek
  read the voice note's transcript as spent, where before they read it as received; with the
  Malayalam amount reader it is saved as ₹700. Salary, cashback and money people send are still
  received.

## Kept messages (22 November 2026)

With `CONVERSATION_LOG_ENABLED` on ([contract](conversation-round/contract.md)), FinBoy keeps the
conversation of every household that agrees, for the admin panel's Messages page:
- **What is kept:**
  - every admitted message, with its words masked (card, account, reference and phone numbers, UPI
    IDs and login codes);
  - taps, as their choice;
  - voice notes, as the recording in R2 plus the words heard;
  - photos, in R2;
  - FinBoy's replies with their buttons, delivery and read state, and the words of spoken
    replies;
  - reminders, check-ins and coach messages.
- **What isn't:** statement PDFs, or messages ignored after STOP.
- **Continuing:** the first message agrees. A greeting gets the welcome; an expense, photo,
  voice note or statement is handled at once. There is no consent card. The landing hero links
  the terms. "clear chat history" (`चैट हिस्ट्री मिटाओ`, `ചാറ്റ് മായ്ക്കൂ`) deletes the kept
  messages and their files. A stored decline is not overwritten.
- **Timing:** files go to R2 after the reply has gone, so replies are never slower. A failed write
  is logged as `conversation.log_failed` with its stage and nothing else.

## Dates and card replies (22 November 2026)

A new household sent "264.51 to pay later on january 1" and got a card dated **1 December**. The
diary reader could only hold a day of the month, so the month was dropped. Its only fix button,
"Change amount", closed the card, so "No" then said the button no longer worked. For ten minutes
every message was then read as the new amount, so questions got "I didn't get the amount", and
the due was left `pending` with no card. This round fixes all of it.

- **Dates** are read by rules in `services/ingestion/dates.py`, in English, Hindi and Malayalam
  and in romanised text:
  - month names in either order, with ordinals and typos ("jan 1st", "1st of January",
    "janurary 5", "1 जनवरी", "5 janvari", "ജനുവരി ഒന്നിന്");
  - numeric dates, day first ("01/01", "1-1-27", "2027-01-01");
  - a day alone ("on the 10th", "10 तारीख", "പത്താം തീയതി"), relative words ("tomorrow",
    "in 10 days", "next friday", "month end", "next month 5th") and weekdays.
- **Direction:** a due looks forward and a payment looks back, so Hindi कल is tomorrow for a due
  and yesterday for a payment.
- **Which year:**
  - a named date without a year that passed within the last 31 days is overdue ("was due 20
    November"); an older one is next year;
  - a day of the month alone is the next one (monthly instalments);
  - cards show the year when it is not this year.
- **When FinBoy asks instead:** a month without its day, an impossible date, two dates, or one
  more than 400 days ahead. The entry waits for one message ("Which day in January?").
- **Amounts:** a number that is part of a date is never an amount ("january 1" is not ₹1).
- **✏️ Change** asks for the right amount, date or name, and the card's ✅ and ❌ keep working.
  - A reply that is only an amount and/or a date corrects the card; a month alone keeps the
    card's day.
  - A short name renames a due.
  - A question or a new entry is handled as usual, and its reply says the card above is still
    waiting.
  - Something unclear asks again and says how to drop the card.
  - A saved entry's "Amount" button still asks for the amount only.
- **Typed replies** act on the newest open card (from the last 30 minutes), or on the card a
  swipe-reply quotes:
  - yes words ("ok", "haan", "हाँ", "ശരി", 👍) confirm;
  - no words ("galat", "नहीं", "അല്ല") ask what is wrong; cancel words drop;
  - undo words undo a saved entry.
  - Each card's WhatsApp message ID is kept on its prompt (`whatsapp_prompts.outbound_message_id`,
    migration `0021_card_replies`), so a swipe-reply to an older card acts on that card.
- **No duplicates, nothing unseen:**
  - the same amount sent again before it was confirmed replaces the unconfirmed due;
  - a saved due of the same amount within 20 days is flagged on the new card;
  - a pending due whose card is gone is offered again after the household's next reply.
- **Old buttons** say what happened: already saved, already dropped, replaced by a newer card, or
  too old. Receipts record `prompt_answered`, `prompt_replaced` and `prompt_expired`, plus
  `date_unclear` and `reply_unclear`.
- **Several dues** in one message: the first gets its card, with "send the others one by one".
  Payments sent with a due are saved, and the due is asked for on its own.
- **Ask:** the advisor's dues tool looks up to 366 days ahead, so "any payment for jan" works.
- **Website:** quick add leaves a due's date empty when it couldn't be read, instead of today.
- **Gate:** `pnpm eval:diary` runs 62 phrasing cases (EN, HI, ML, Hinglish, Manglish) through the
  reader with the configured model; `--check` runs without the network.
  - A wrong date or amount fails the run, and 95% must be exact.
  - On 22 Nov 2026, OpenAI read 62/62 exactly. DeepSeek, production's reader, runs on the server.
- **Still to do:** a native speaker checks the new Hindi and Malayalam wording.

## Page visits and the first entry (23 November 2026)

See [the ad journey contract](ad-journey-round/contract.md).

- **The ref.** A page's WhatsApp button types its greeting plus ` (ref XXXXXX)`: "Hi FinBoy" on
  `/`, "നമസ്കാരം FinBoy" on `/ml`. Login-code links carry the ref too.
  - `events.parse_events` splits off a trailing ref, so everything after it sees the text alone.
    A ref inside a sentence stays text, and a message that is only the ref reads as "hi".
  - The new household's first message claims the visit (`visits.claim` in
    `receipts._self_serve`). Existing households never do.
- **Malayalam from the first message.** "നമസ്കാരം FinBoy" is a greeting, and its script makes the
  welcome Malayalam. "Hi FinBoy" still shows no language, so it gets English.
- **The welcome** asks what the household last spent on, "like *chai 20*" (since 24 December 2026,
  `docs/day-two-round/contract.md`), and the language-chosen reply ends with the same example.
- **The first saved card** of a household with no earlier records adds `FIRST_SAVED` once: it asks
  for one more entry, with "Add one more" in Category's place. A later card or a household with
  earlier records gets neither.


## Changes Ask proposes (23 November 2026)

See [the advisor edits contract](advisor-edits-round/contract.md).

- **The card.** When an advisor answer proposes changes, `_advise` sends the reply, then a card
  (`_offer_changes`, purpose `advisor_changes`, one day): the lines that fit WhatsApp's 1,024
  characters, "+N more on the FinBoy website." for the rest, how many payments the household set
  itself stay, and "Nothing changes until you tap Apply." Buttons: "✅ Apply N" and "❌ Not now".
- **Apply** (`changes.apply`) works the changes out again against the records as they are now. The
  reply says how many changed, adds that FinBoy will remember the payees when it does, and carries
  "↩️ Undo" (purpose `advisor_undo`, one day). The spoken twin says only the count.
- **Undo** puts back what is still as Apply left it and says how many changed since stay.
- **Refusals** reuse receipt outcomes: an expired proposal `prompt_expired`, an answered card
  `prompt_answered`, edits switched off (`ADVISOR_EDITS_ENABLED=false`) `disabled`.
- **Remembered names.** A payee renamed through Ask keeps the new name for its next diary entries:
  `_confirm` applies `merchants.remembered_name` with the remembered category.
- WhatsApp still never merges or deletes records.

## Diary accuracy (30 November 2026)

This builds on "Missing amounts" above (`docs/diary-accuracy/contract.md`).

- **Amounts after the item.**
  - In a diary entry, a lone number word after the item is the amount from ₹10 up: "ചായ ഇരുപത്",
    "breakfast sixty", "रोटी बीस", "ചായ ഇരുപത് കൊടുത്തു".
  - A count stays a count: "രണ്ട് ചായ", "do chai", "ചായ രണ്ട്".
  - "100+250+50+20" is one amount, added by code even when the model copies only one part.
  - Bank SMS and statements still need rupees named.
  - Speech-to-text spellings count inside amounts only: `നുപ്പത്` is 30 and `ഒന്നൂറ്` is 100,
    so "ഒന്നൂറ്റമ്പത്" is 150.
  - "one fifty" and "two fifty" are asked about, since "two fifty" can mean two ₹50 notes.
- **Short entries are saved, not sent to Ask.** "kuri 300" or "200 rs shop" is saved even when the
  reader took it for chat. It must have 6 words or fewer, one amount, no question word, no "?" and
  no budget or saving word.
- **Bare amounts.**
  - "20" with nothing waiting gets "What was ₹20 for?" in the household's language.
  - The reply ("chai") is read with the amount and saved. A reply with its own amount is a new entry.
  - The amount waits in memory only, for up to ten minutes, like a missing amount.
- **Questions.** "Any payment for January" goes to Ask: "any" starts a question.
- **Webhook.**
  - One unreadable message or status no longer rejects the call. It is skipped and logged as
    `whatsapp.webhook_item_skipped` with its `stage`, `outcome`, `field` path and `error_type`,
    never a value.
  - The others are processed, and Meta gets 200.
  - Events for another WhatsApp account or phone number are skipped the same way.
  - A body that isn't JSON or isn't a WhatsApp event still gets 400, and a bad signature 403.

## Totals, lists and the day line (1 December 2026)

This builds on "Diary accuracy" above (`docs/totals-round/contract.md`).

- **Totals and balance.**
  - A whole message such as "total", "ആകെ എത്ര", "कितना खर्च हुआ पिछले हफ्ते", "balance" or "ബാക്കി"
    is answered from the money engine before the diary reader. It never calls a model and is free.
  - With no period it shows today, this week and this month, money in and the top categories.
  - A total for exactly today, this week or this month gets that check-up's reply.
  - Balance is the overall budget left, or money in minus spending, never the bank balance.
  - An amount, a category or a payee leaves the message to the diary or to Ask.
- **Lists.**
  - "fish 400 and vegetables 150", "tea powder 30, sugar 45", one per line,
    "മീൻ 400ഉം പച്ചക്കറി 150ഉം" and "ചായ 20 പിന്നെ ബിസ്കറ്റ് 10" are split by code. Each part
    holds one amount, and the code's amounts win.
  - "2 chai 40" stays one entry, and "veg 100+200, fish 300" is two.
- **The day line.** The reply that brings today's records to three adds "📊 Today so far: ₹X on N
  things", once a day.

## Evening check-in (2 December 2026)

See `docs/evening-round/contract.md`.

- **The offer.** After the reply to a saved entry, a household never asked gets one card: "Shall I
  remind you at 8 pm to add the day's spending?" with Yes and No. It never follows a first entry,
  and holds back while a new household's first-evening message is still to come.
- **The first evening** (`EVENING_FIRST_ENABLED`, `docs/day-two-round/contract.md`). A household
  that joined by itself gets one message at about 8 pm, once ever and without asking: "Today so
  far: ₹50 on 2 things. Anything else today?" It always goes inside the 24-hour window.
- **Switching.** "evening on" and "evening off" (Hindi and Malayalam too) switch it whenever the
  household likes. STOP still ends everything.
- **The send.** On days the household hasn't written, a check-in goes out between 19:30 and
  21:00 IST: this month's spending so far, with Add now, Nothing today and Stop check-ins.
  - It is a free message inside the 24-hour window, otherwise the approved template.
  - On Sunday, the week's summary replaces it.
  - It is the only unasked message that day, and it pauses after 7 check-ins in a row get no reply.

## Your own categories (2 December 2026)

See `docs/personal-categories/contract.md`. It is behind `PERSONAL_CATEGORIES_ENABLED`.

- **The list.** Category on a saved card shows up to 4 of the household's own names first, then at
  least 5 main categories, with "Other" last, and says "Not here? Type a name, like: kuri". Any
  older name can be typed.
- **A new name.** A short name typed while the list is open (1 to 3 words, no digits, not a chat
  reply like "ok", "sheri" or 👍) is saved on the record at once: "Saved as kuri, counted under
  Other for now." A card then asks for its group for 24 hours, with "Not a category" last.
- **At ten.** An 11th name opens a card to remove one; the new name is added after the tap.
- **Next time.** The next entry from the same payee or item gets the name.

## Lengths of time and category totals (3 December 2026)

See `docs/period-questions/contract.md`.

- **Lengths of time.** "last 7 days", "3 months", "पिछले 7 दिन" and "കഴിഞ്ഞ 7 ദിവസം" are never
  amounts.
  - "Outing last 7 day" asks a question, and code reads it as one.
  - "milk 30 days 1800" is ₹1,800.
  - "maid 200 day" and "rent 500 month" keep their amounts.
- **Category words are not payees.** "Friends 22" saves ₹22 under Friends & outings with no payee.
  "Swiggy 300" keeps Swiggy.
- **One category's total.** Code answers these from the engine, with no model:
  - "Friends total", "total Friend today", "food this week" and "outing last 7 days";
  - "खाने का कुल खर्च" and "ഭക്ഷണം ആകെ എത്ര".

  With no period, the reply gives the category today, this week and this month. Payees,
  businesses, two categories and money coming in still go to Ask.

## First day from an ad (13 December 2026)

See `docs/first-day-round/contract.md`.

- **One message at a time.** A household's messages are answered one at a time, in the order they
  arrived. A message that fails before any reply gets "please send it again" in its language.
- **Voice notes.** A transcript in a script FinBoy can't read is heard once more in Malayalam
  (South Indian scripts) or Hindi (North Indian scripts). A reported language counts only when the
  transcript is written in its script, and a transcript written only in Malayalam gets a
  Malayalam reply. Nobody gets a Hindi reply from a misread script.
- **Openers.** With no entries yet, "ok", "hi", "FinBoy", emoji alone or "how does this work" get
  a how-to in the household's language, with no model call. With entries they get a line asking
  for the next spend (see "Lists, clearing a day and short replies").
- **Languages in words.** "Malayalathil para", "in English" and "हिंदी में बोलो" choose that reply
  language.
- **Click-to-WhatsApp ads.** A new household's first message from such an ad records where it
  came from: "meta · whatsapp_ad · <ad ID>" in admin. The click ID and the ad's words are never
  kept.

## Cash in hand, Excel files and reply times (23 December 2026)

See `docs/next-ad-round/contract.md`.

- **Cash in hand.** "I have ₹500 in hand", "मेरे पास ₹500 हैं" and "എന്റെ കയ്യിൽ ₹500 ഉണ്ട്" are
  never saved, and the reply says why. "Got 500" and "gave 500" save as before.
- **Excel.** "excel", "send november excel", "एक्सेल भेजो" or "എക്സൽ അയക്കൂ" sends the entries as
  a file in the chat: this month, or the month, year or "all" it names. It is free for everyone.
  Meta keeps the upload for up to 30 days; FinBoy keeps only the caption.
- **Reply times.** `whatsapp.processed` logs milliseconds by part (`stages`): wait, download,
  speech, read, save, answer, reply and spoken. The written reply goes out before `spoken`.

## Lists, clearing a day and short replies (24 December 2026)

See `docs/day-two-round/contract.md`.

- **List.** "list", "list yesterday", "कल की लिस्ट" or "ഇന്നത്തെ ലിസ്റ്റ്" shows the entries by date with
  each day's total, 20 at most; "excel" has the rest. It is free for everyone. An entry waiting for
  a check is marked ⚠️ and not counted.
- **Clear today.** "clear today", "आज की एंट्री हटाओ" or "ഇന്നത്തെ എൻട്രികൾ മാറ്റൂ" asks first, then takes
  out what was typed, said or photographed today. Nothing is deleted: the entries are rejected, and
  one tap puts them all back for a day. Imported records stay.
- **Short replies.** "ok", "thanks", 👍, "yes" and "hi" get one line asking for the next spend, and "how
  does this work" gets the how-to, with no model call. They still reach Ask when the last thing it
  said, in the past half hour, was a question. A typed "yes" or "no" to FinBoy's own last question,
  like "Shall I remind you at 8 pm?", counts as its button.
- **Amount.** The question names what is saved: "This is saved as ₹20. Send the right amount, like
  400. If ₹20 is right, just send your next spend."

## When a provider is down (24 December 2026)

See `docs/trial-setup-round/contract.md`.

- Sarvam hears voice notes and DeepSeek reads entries. If either doesn't answer within 8 seconds, OpenAI
  takes over, and for the next minute messages go straight there.
- When nobody can hear a voice note, the reply is "🎤 I can't listen to voice notes right now. Please type
  it, like *chai 20*." An unclear recording still gets "I couldn't hear that clearly".
- The owner is emailed after two failures in a row, and when the usual provider is back.

## Stopping AutoPay (24 December 2026)

See `docs/safety-net-round/contract.md`.

- "stop autopay", "cancel my subscription", "autopay बंद करो", "autopay നിർത്തൂ" and the like bring a card
  with the day Premium lasts to: Yes, stop it, or Keep it. Typed "yes" and "no" count.
- Yes cancels at Razorpay. If Razorpay can't be reached, FinBoy says AutoPay is still on.
- It works while the diary is paused, and by voice.
- STOP turns replies off, not AutoPay. For someone on AutoPay, its reply says so, and typing "stop
  autopay" then stops it at once.
- FinBoy doesn't bring it up otherwise.

## Set up Premium from WhatsApp

Eligible households see a short hint after their first saved entry. Sending `Premium` or
`AutoPay` opens the household's Razorpay checkout from a WhatsApp URL button, with the first
debit date shown before authorization. The checkout's return link prefills `Premium` so the
customer can ask the chat to check the mandate status. This uses the customer-initiated
conversation window. The app reads billing state from FinBoy's Razorpay reconciliation.

## WhatsApp diary after the trial

With the trial gate enabled for a household, expiry pauses the diary, including pending
diary cards. The next normal inbound message after the trial receives an **Unlock Premium** button. An
existing mandate gets a payment-status or recovery reply. Existing records and account
controls stay accessible on the web. Sign-in, STOP/START, and language and privacy controls
remain available in chat. The gate sends no messages at the moment a trial expires.

### Start a trial from WhatsApp

When `WHATSAPP_TRIAL_SETUP_REQUIRED` is enabled, households signing up directly in WhatsApp
try the diary before they start the trial, then get a localized Start My Free Trial button in
chat. Until Razorpay verifies setup, web sign-in, Free features and account controls remain
available. The offer shows the first ₹99 billing date in IST. The switch defaults to off. See
[WhatsApp signup trial](subscription-round/razorpay.md#whatsapp-signup-trial).

- **Free entries:** the diary saves the first `WHATSAPP_TRIAL_FREE_ENTRIES` (default 5, 2 before
  24 December 2026) typed or spoken entries. Their welcome leaves out photos.
- **Invitation:** Start My Free Trial follows the third entry's card once
  (`WHATSAPP_TRIAL_CARD_AFTER`, default 3), or the last free one if that comes sooner, in the
  reply's offer slot. An entry corrected or put back isn't a new one. The evening check-in's offer
  can follow it in the follow-up slot (`docs/day-two-round/contract.md`).
- **Setting it up:** the button opens the pay page. It passes the household's number to Razorpay, so the
  window opens on the payment apps, and says what comes next in the person's language. If the window is
  closed, it asks once what stopped them. FinBoy keeps how far each household got, in fixed codes, for
  admin Growth (`docs/trial-setup-round/contract.md`).
- **Photos and statements:** they wait for the trial. A photo's reply says to type or say the
  entry instead.
- **After the free entries:**
  - new entries, questions and check-ups get the button, with a line to send them again once
    the trial starts;
  - a voice note waits before it is downloaded;
  - the cards already sent still take Undo, Amount, Category and typed fixes.
- **Counting:** each diary message that saved something counts once, however many items it
  listed; any other record counts on its own. Undone entries still count, so Undo doesn't give
  an entry back (13 December 2026).
- **`WHATSAPP_TRIAL_FREE_ENTRIES=0`:** pauses the diary from the first message, as before.

## Home Fund (25 December 2026)

See `docs/home-fund-round/contract.md`. Off until `HOME_FUND_ENABLED`; FinBoy mentions it only with `HOME_FUND_OFFERED`.

- **Start.** "home fund" asks which side they're on and for a name, then gives a Send invitation button that opens
  WhatsApp's contact list with the message ready. The other person taps the link and Join.
- **Money sent.** "sent 50000 home", "घर 50000 भेजे", "വീട്ടിലേക്ക് 50000 അയച്ചു", or "sent 2000 AED (46000)". If both
  people add the same rupees within three days, FinBoy asks whether it is the same money.
- **At home** each reply ends with what's left. The saved card's third button is Private in place of Category; typing
  "category" still opens the list. Taking out cash saves nothing.
- **What's left.** "how much is left?" and "this month" answer from the fund, for both people.
- **Ending.** When one person leaves, the other is told once, under their next reply.
- **Settings.** "home fund" again: the low limit, both messages, a name, what the family shares, and leaving. Leaving
  asks first and closes the fund for both.
- **Outside the 24-hour window** the payer's messages need an approved template; without one they wait.
