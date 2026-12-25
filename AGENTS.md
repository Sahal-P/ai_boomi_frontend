# FinBoy engineering guide

## Scope and architecture

- Phase 1 includes the authorized completion round in
  `docs/phase1/parallel-completion.md`, which supersedes conflicting scope,
  ownership, language, provider, and runtime sections of the original contract.
  All other boundaries in `docs/phase1/contract.md` remain binding.
- Keep one FastAPI application in `apps/api` and one Next.js App Router application
  in `apps/web`. PostgreSQL is the only persistent service.
- API routes own HTTP contracts, `services` own business logic, `db` owns SQLAlchemy
  sessions and metadata, and `core` owns settings, errors, and logging.
- Keep UI components presentational. Put backend communication and runtime response
  validation in `apps/web/src/lib/api/` (one module per domain, shared helper in
  `http.ts`) and connection state in a small hook.
- Prefer simple functions and explicit types. Avoid generic repositories, service
  containers, microservices, or shared packages until there is a real need.
- Use Alembic for schema changes; never call `metadata.create_all()` at startup.
  Import future model modules into Alembic's environment before autogeneration.

## Coding standards

- Use uv for Python and pnpm for JavaScript. Commit both lockfiles. Use stable
  releases and official documentation when changing dependencies.
- Python uses type annotations, Pydantic v2, Ruff, and SQLAlchemy 2-style APIs.
  Blocking database work belongs in synchronous routes/services, not async routes.
- TypeScript is strict. Avoid `any`, unchecked response casts, and disabling lint
  rules to hide problems. Use accessible HTML, Tailwind, shadcn/ui, and Lucide.
- Keep modules small, names descriptive, and comments focused on non-obvious intent.
  Add dependencies only when they solve a concrete problem.
- Do not delegate to subagents unless the user explicitly asks for delegation.

## Security and privacy

- Never commit `.env` files, real credentials, tokens, bank identifiers, or financial
  records. Examples must contain only clearly local development values.
- Every future OpenAI call runs on the backend. Never place an API key in a
  `NEXT_PUBLIC_*` variable, client component, browser bundle, or frontend request.
- Never log request/response bodies, query strings, authorization/cookie headers,
  database URLs, raw SQL parameters, exception messages, or financial information.
  Use structured, allowlisted operational fields and generated request IDs.
- Keep CORS origins explicit. Local services bind to loopback. Health responses and
  error envelopes must not reveal internal exception details or credentials.
- Parameterize database queries and validate external input. Future write services
  own their transaction boundaries; session dependencies do not auto-commit.

## Testing and delivery

- Run `pnpm check` and `pnpm build` before completing a code change.
- Add focused pytest/HTTPX coverage for behavior, failure modes, error redaction,
  and CORS when changing backend contracts. Unit tests must not require PostgreSQL.
- For database changes, run `pnpm db:migrate`, `pnpm db:check`, and
  `pnpm test:integration` against a local disposable database. Never use a production
  database for tests or run destructive migrations without explicit authorization.
- Verify frontend changes in a browser at desktop and mobile widths, including
  loading, connected, degraded, and offline behavior when relevant.
- Update setup/architecture documentation when commands, settings, or boundaries
  change. Report commands, actual outcomes, and any remaining verification limits.

## Parallel work

- Follow the ownership table, ports, and per-agent databases in
  `docs/phase1/parallel-completion.md` for this completion round.
- Never stop the shared PostgreSQL container (`db:down` or Compose down).
- Secrets live only in `~/.config/finboy/secrets.env` and gitignored env files.

## Completion-round handoff clarification

- Agent 5 owns final integration after each owner handoff. The human explicitly
  reassigned the absent Agent 2 frontend work to Agent 5; the original uncommitted
  design worktree must remain untouched, with only reviewed snapshot copies used.
- The human's final TTS choice is Resemble Ultra for English/Hindi, Gemini for
  Malayalam. This supersedes the initial Chatterbox requirement; no Replicate setup.
- Do not equate configured providers or Graph acceptance with completed live flows.
  Record actual browser playback, human-confirmed receipt, and unresolved criteria.

## Authorized production round

- On 24 October 2026 the human authorized pushing every branch to the two named
  GitHub repositories, merging main, Vercel frontend deployment and voxpay backend
  deployment, then selected private single-household access and antlegs.in DNS.
- Follow docs/production.md. Keep production access fail-closed; do not introduce
  public multi-user signup, expose unauthenticated finance routes, or copy credentials
  into Vercel/browser configuration. Preserve all other running host applications.

## UX remediation round — 24 October 2026

The human assigned Backend/Integration to Agent 1 and Product to Agent 2 from exact
baseline b572565aa521a753fbee1271ca0c68e470ff15c8. This round's additive contract and
scope changes supersede earlier frozen interfaces only as documented in
`docs/ux-round/api-contract.md`. Backend uses feat/finboy-ux-backend, loopback 8031/3031
and disposable finboy_ux_api. Product uses feat/finboy-ux-frontend, 8032/3032 and
finboy_ux_ui. Backend owns apps/api and backend/domain/operations docs; Product owns
apps/web, JavaScript tooling and UI/design docs until its explicit handoff. Final
assembly belongs to Agent 1 on feat/finboy-ux-integration. Do not create more agents,
edit other worktrees, invent local OAuth callbacks, or run production test suites.

## Capture round — 24 October 2026

From main 5d85595 the human chose Groq `whisper-large-v3-turbo` speech-to-text for
English/Hindi (OpenAI `gpt-transcribe` stays for Malayalam) and authorized WhatsApp UPI
screenshot capture into the review queue, read by OpenAI vision. Scope, provider and
contract changes in `docs/capture-round/contract.md` supersede earlier non-goals only as
documented there. One agent on feat/finboy-voice-capture, loopback 8041/3041, disposable
finboy_capture. WhatsApp stays disabled in production; WhatsApp never confirms, edits or
deletes records, and screenshots/transcripts are never stored.

## Authorized WhatsApp production activation — 24 October 2026

The human subsequently explicitly requested enabling WhatsApp in production. This
supersedes the earlier production-disabled statements only for the existing Meta
app and existing private sender allowlist. Preserve household access, consent/STOP
state, stable encryption/session keys and all other host applications. No public
signup, new recipient, business phone, app, billing setup or unsolicited send.
Production speech remains OpenAI (Sarvam since 14 December 2026, see docs/voice.md); screenshot reading uses capability-verified
`gpt-6-luna` and every screenshot-only event still requires review. Record actual
Meta delivery/read status separately from human voice/screenshot acceptance.

## Village pilot round — 26 October 2026

From main b2110a9 the human approved a Hindi, WhatsApp voice-first village pilot on the
existing Meta test number: 4 village households plus the owner, at most 10 pilot households.
Pilot households may confirm, correct the amount of and reject their own records by button,
with undo; record money and dues by voice; and receive opt-in reminders. WhatsApp never
merges or deletes records, and erasure stays operator-run. `docs/pilot/contract.md`
supersedes earlier WhatsApp non-goals and the "no new recipient or unsolicited send" rule
only as documented there. One agent on feat/finboy-village-pilot, loopback 8051/3051,
disposable finboy_pilot. The owner's web app and WhatsApp question flow stay unchanged
unless the owner's pilot flag is set. Never store messages, audio, images or transcripts.

## Sign-up round — 27 October 2026

From main e06ba9b the human approved public self-serve sign-up: WhatsApp first (a login code
sent from the person's own WhatsApp and confirmed by a button tap, or sign-up inside WhatsApp
from a link or QR code), Google sign-in as the backup, at most `SIGNUP_LIMIT` (100) self-serve
households and then a WhatsApp waitlist. Each household gets its own private web app, quick
add by text or voice, and the WhatsApp voice diary in Hindi and English.
`docs/signup-round/contract.md` supersedes the "no public multi-user signup" and
single-household statements above only as documented there. Sign-up stays off
(`SIGNUP_ENABLED=false`) until the human enables it in production. One agent on
feat/finboy-signup, loopback 8061/3061, disposable finboy_signup. Pilot households stay
WhatsApp-only; WhatsApp never merges or deletes records; messages, audio, images, transcripts,
login codes and Google tokens are never stored.

## Malayalam voice round — 28 October 2026

From feat/finboy-signup 4f0a56f the human chose Sarvam AI: Saaras speech-to-text for English,
Hindi and Malayalam (`SPEECH_TRANSCRIBE_PROVIDER=sarvam`, only the live-verified `saaras:v3`),
Bulbul v3 for Malayalam spoken replies (`MALAYALAM_TTS_PROVIDER=sarvam`; English and Hindi stay
on Resemble), and Malayalam in quick add and the WhatsApp money diary.
`docs/malayalam-round/contract.md` supersedes the Hindi/English-only diary and the
Malayalam-always-OpenAI statements only as documented there. One agent on
feat/finboy-malayalam-voice, loopback 8061/3061, disposable finboy_signup. Code defaults stay
openai/gemini, so production is unchanged until the human releases it. Before any real
household's audio reaches Sarvam, the human turns off training and sets "No retention" in
Sarvam's dashboard. Audio, transcripts and Sarvam request IDs are never stored.

## Reply language and direct API round — 29 October 2026

From main 2fb2eb7 the human made two choices.
- **WhatsApp replies** start in English for everyone, village pilot households included. They then
  follow each person's own language, or the one they choose: `en`/`english`, `hindi`/`हिंदी`, or
  `ml`/`malayalam`/`മലയാളം`. A bare `hi` is a greeting.
- **The browser calls the API** at its own HTTPS origin with credentials, instead of through
  Vercel's proxy, which could not reach the server about 4 times in 10.

These supersede, only as documented in `docs/whatsapp.md` ("Reply language") and
`docs/production.md` ("Access and network"):
- the Phase 1 `credentials: "omit"` client rule;
- the same-origin proxy statements;
- the earlier first-message and Hindi-default language rules.

One agent on feat/finboy-language-and-access, loopback 8061/3061, disposable finboy_signup. CORS
stays exact-origin. Origin checks, `__Host-` host-only cookies and every no-storage rule are
unchanged.

## Money manager round — 29 October 2026

From main 1c724a4 the human chose a WhatsApp-first money manager: diary entries (text, several
items, voice, UPI screenshots, bill photos, pasted bank SMS) are saved at once with Undo, Amount
and Category, and FinBoy asks first only when unsure; categories learn per payee; budgets with
warnings, a savings goal, "today"/"this week"/"this month" replies and an opt-in monthly check-in
template. Email stays later and Gmail invite-only; languages stay English, Hindi and Malayalam;
the web keeps its design. `docs/money-manager-round/contract.md` supersedes "nothing counts until
a tap", "screenshot-only events require review" and "list replies are not used" for diary
households only as documented there. One agent on feat/finboy-money-manager, loopback 8061/3061,
disposable finboy_signup, migration `0011_money_manager`. The check-in timer is enabled only after
Meta approves its template. Messages, audio, images, transcripts and numbers in clear are never
stored; advice stays on budgeting and discipline, never specific investments.

## Fast decisions round — 30 October 2026

From main b89821d the human chose Liquid AI's d1-ultra decision model to make FinBoy answer faster.
It sorts each diary message, question and WhatsApp photo; when it is sure, FinBoy answers without
waiting for OpenAI: simple entries, check-ups in other words, greetings, common questions (engine
figures and templates, without the AI intro line) and photos that are not payments or bills.
Today's OpenAI call always starts at the same moment, so nothing waits longer.
`docs/triage-round/contract.md` supersedes "every question uses OpenAI" only as documented there.
One agent on feat/finboy-fast-decisions, loopback 8061/3061, disposable finboy_signup, no migration.
`TRIAGE_ENABLED` stays false until `pnpm eval:triage` passes for each enabled language, the human has
checked Liquid's data terms and approves the release. d1-ultra gets masked text and a small photo
preview, never ledger amounts; nothing it sees or answers is stored.

## UI refresh round — 31 October 2026

From main a09d1bd the human asked for a calmer web app: four tabs (Home, Transactions with an
All · To review tab, Reports, Ask), Sources and Privacy & data in the account menu, a + that
opens quick add from every screen, glass fields, expense reports (a spending donut, six months
of money in and out, budget meters) and a chat-style Ask like Gemini's in FinBoy's theme.
`docs/ui-refresh/contract.md` supersedes the earlier navigation, Overview and Ask layouts only as
documented there. One agent on feat/finboy-ui-refresh, loopback web 3061 with API 8061,
disposable finboy_signup; web only, no API or migration change. Charts follow the dataviz method
with validated tokens; contrast, blur and reduced-motion rules are unchanged.

## Statement round — 31 October 2026

From feat/finboy-ui-refresh 00904f2 the human asked to import transactions from a Google Pay
statement PDF, on the web and by sending it on WhatsApp, keeping every detail and losing nothing,
with four new report sections: Who you pay most, Regular payments, Money with people and Small
payments. `docs/statement-round/contract.md` supersedes "PDFs can't be read", WhatsApp ignoring
documents and single-month periods only as documented there. One agent on
feat/finboy-statement-import, loopback 8061/3061, disposable finboy_signup, migration
`0012_statement_imports`. `STATEMENT_IMPORT_ENABLED` stays false until `pnpm eval:gpay` passes and
the human approves the release. A statement saves nothing unless every row adds up to Google's own
totals; the PDF, its phone number and email are never stored or logged; WhatsApp never removes an
import or merges records. Never commit a real statement or use one as a fixture.

## Subscription round — 2 November 2026

From main 9fe4274 the human chose FinBoy Premium at ₹299 a month through PayU India: 30 days of
Premium from sign-up (households that signed up earlier get 30 days from launch), then a Free plan
that keeps typed entries, Home, Transactions, Reports, budgets and check-ups, while voice, Ask
FinBoy, photo and screenshot reading and statement import need Premium. The owner and the village
pilot households are always included. Each ₹299 PayU Hosted Checkout payment adds a month; UPI
AutoPay and card auto-renew turn on with `PAYU_AUTOPAY_ENABLED` once PayU enables Subscriptions.
`docs/subscription-round/contract.md` supersedes earlier statements only as documented there. One
agent on feat/finboy-subscriptions, loopback 8071/3071, disposable finboy_billing, migration
`0013_billing`. `BILLING_ENABLED` stays false until the human releases it with live keys. The PayU
salt stays on the backend; card numbers, UPI IDs and bank references are never stored or logged;
the payer's email and phone are kept only encrypted and erased with the account.

## Admin round — 5 November 2026

From main 1eadf04 the human asked for an admin panel at `/admin`, signed in with an admin email and
password and built from FinBoy's existing design, with full operator control: overview counts,
households (search by ID or exact phone number), Premium grants, AutoPay cancel, pay links,
sign-out, suspend and restore, erase, payments and PayU re-checks, sign-up tidying, system status,
admin accounts and an audit log. `docs/admin-round/contract.md` records it. Admins see activity,
never a household's money: no record amounts, payees, categories, messages, phone numbers, names,
hashes or keys; FinBoy's own ₹299 payments are the only money shown. Flags stay in
`/etc/finboy/production.env`; the panel only shows them. Admin accounts live in the
database and are created on the server with `python -m finboy.services.admin.cli`; no admin
password goes into an env file, Git or the browser. Admin sessions are server-side and never
reuse `WEB_SESSION_KEY`. One agent on feat/finboy-admin, loopback 8081/3081, disposable
finboy_admin, migration `0014_admin`.

## Liquid Glass round — 6 November 2026

From main 47f37fc the human asked for Apple's latest Liquid Glass "as exactly as possible" across
the signed-in app, the landing and public pages and sign-in: refracting glass for the navigation
layer (bars, the sidebar, menus, sheets, dialogs, Ask's composer), Apple's selection platter and
drag lens, a fixed tab bar, and a Clear · Tinted choice in the account menu.
`docs/liquid-glass-round/contract.md` supersedes the header capsule, black active capsule,
floating-glass and "never glass over yellow" statements only as documented there. One agent on
feat/finboy-liquid-glass, loopback web 3091 with the contract double on 8091 (Playwright 3092);
web only, no API, migration or dependency change. Refraction is a Chromium enhancement over a
frosted fallback (never send `url()` to other engines' backdrop filters); text ≥ 4.5:1, control
boundaries ≥ 3:1, ≤ 3 blurred layers in view, no frosted glass over yellow and every
accessibility fallback still hold. After "it doesn't feel like Liquid Glass", a second pass gave
the app a wallpaper with colour and shape (`bg-wallpaper`; the landing keeps its field), widget-glass
cards without backdrop filters, a floating desktop toolbar for page actions, a gliding sidebar
highlight and pointer light, as the contract's *Second pass* records.

## Advisor round — 7 November 2026

From main 42b1a53 the human asked for the best AI advisor with a personalised experience and
long-term memory like ChatGPT's, said privacy is not a blocker, chose a money coach (never a fund,
stock or other product pick) and made the advisor and memory free for every household. Ask reads
the household's records through read-only money-engine tools, every figure it writes is checked
against FinBoy's own numbers, and the keyword rules answer when the model fails. Chats with FinBoy
and saved memories are kept until the household deletes them (Memory page, WhatsApp commands,
erasure); the privacy policy says so. `docs/advisor-round/contract.md` supersedes "Ask stores
nothing", "never store messages/transcripts" (for advisor questions and answers only), "model
output never selects tools", "no generated figures", the Premium gate on Ask and the template
fast path for questions, only as documented there. One agent on feat/finboy-advisor, loopback
8101/3101, disposable finboy_advisor, migration `0015_advisor`. `ADVISOR_ENABLED` stays false
until `pnpm eval:advisor` passes live and the human approves the release. Audio, photos,
screenshots and diary messages are still never stored; admins never see chats or memories. Phase 2 (same branch,
migration `0016_knowledge`, no pgvector) adds reviewed money guides behind `KNOWLEDGE_ENABLED`
(production serves only guides with `reviewed_on`), recall by keywords and optional embeddings
(`OPENAI_EMBEDDING_MODEL`), planning figures computed in code, lasting facts learned from WhatsApp
diary messages (only the fact, never the message) and streamed steps on the web. Phase 3 (same
branch, migration `0017_coach`) adds the proactive coach behind `COACH_ENABLED`: detectors over
the money engine, Home's "For you", and opt-in WhatsApp nudges ("coach on"), at most one a day
counting check-ins and reminders, 08:00–20:00 IST, never twice, STOP and "coach off" respected.
Inside the 24-hour window the advisor words a nudge with memory, figures checked; outside it only
the approved `WHATSAPP_COACH_TEMPLATE` with the code-written line, unset until Meta approves it.

## Voice amounts round — 20 November 2026

From main 6b7e212 the human asked to fix a WhatsApp voice entry that lost its amount, and to remove
Gemini:
- Malayalam number words are read as amounts, deterministically.
- An entry that lacks only its amount waits in the API's memory, never stored, for the household's
  next message.
- The diary reader treats bought credits, top-ups and recharges as spending.
- `MALAYALAM_TTS_PROVIDER` is `off` (the default, written replies) or `sarvam`.

This supersedes "Malayalam number words are not read", the Gemini Malayalam voice and the
`openai/gemini` code defaults, only as documented in `docs/voice.md` ("Malayalam amounts and
speech") and `docs/whatsapp.md` ("Missing amounts"). One agent on feat/finboy-voice-amounts; no
migration.

## Names and search round — 21 November 2026

From release f7f422f the human asked for three things:
- **Ask** looks up public prices and loan rates on the web, the way ChatGPT does, instead of asking
  for them.
- **The admin panel** shows who each household is: name, full phone number, email and payment
  contact. It still never shows money records, chats or memories.
- **Every self-serve household** gives a name, and only a name, once on the web after signing in.

`docs/names-search-round/contract.md` supersedes these statements only as documented there:
- the sign-up round's "no personal name";
- the admin round's "no names, phone numbers or contact details";
- the advisor round's "interest rate: one the person gave" and "never estimate prices".

One agent on feat/finboy-names-web-search, loopback 8111/3111, disposable finboy_signup, migration
`0019_names`. `ADVISOR_WEB_SEARCH_ENABLED` stays false until a live search check and
`pnpm eval:advisor` pass and the human approves the release. Only the search question leaves
FinBoy, never an amount, and nothing it returns is stored or logged.

## Conversation round — 22 November 2026

From main 53749df the human asked for the WhatsApp conversation to be kept for the admin panel:
messages in and out, voice notes with their transcripts, and photos, playable and viewable by
admins. The first WhatsApp message continues, with no agree card. The landing hero says that
continuing agrees to the terms, which say messages, voice notes and photos are kept and that the
FinBoy team can see them. Replies carry no other notice.

Files go to Cloudflare R2 (the marketing app's existing keys and private bucket, in their own
`finboy-conversations/` folder), with no app-level encryption. Everything is kept until "clear chat
history", "Delete my account" or an admin's erase.

`docs/conversation-round/contract.md` supersedes these statements only as documented there:
- the "never store messages, audio, images or transcripts" statements;
- "admins never see chats";
- "PostgreSQL is the only persistent service".

One agent on feat/finboy-conversation-log, loopback 8121/3121, disposable finboy_signup, migration
`0020_conversations`, new dependency `boto3`. `CONVERSATION_LOG_ENABLED` stays false until the
human releases it. Statement PDFs
and login codes are never kept; typed card, account and phone numbers and UPI IDs are masked; logs
never carry message text; and every admin view and file opened is audited.

## Diary dates round — 22 November 2026

From release ba1ad3f the human asked that the WhatsApp diary understand every way people write
dates, amounts and replies. A household's "january 1" due had been saved for 1 December, and
fixing it trapped the chat.
- Dates are read by rules in English, Hindi and Malayalam (also romanised), forward for dues and
  back for payments.
- ✏️ Change fixes the amount, date or name while the card keeps working.
- Typed yes, no, dates and amounts, and swipe-replies, answer cards; nothing waits unseen.

`docs/whatsapp.md` ("Dates and card replies") supersedes "a due needs a day of the month" and
"बदलें changes a pending amount" (docs/pilot/contract.md) only as documented there. One agent on
feat/finboy-diary-dates, loopback 8131/3131, disposable finboy_signup, migration
`0021_card_replies`. `pnpm eval:diary` gates the reader. The only new stored value is each card's
WhatsApp message ID.

## Feedback round — 22 November 2026

From main fc5b4e2 the human asked for a feedback section in the web app.
- "Send feedback" in the account menu opens a page where a household reports a problem, an idea
  or anything else, with the screen it came from and one optional screenshot.
- The household sees each item as New, Planned or Done, and can delete it.
- Admins read reports on a Feedback page, and each report or screenshot opened is audited.
- The owner gets an email for each new report, with a link, never the words.

`docs/feedback-round/contract.md` supersedes "admins never see messages", "images are never stored"
and "PostgreSQL is the only persistent service" only for feedback, as documented there. One agent
on feat/finboy-feedback, loopback 8141/3141, disposable finboy_signup, migration `0022_feedback`.
Screenshots are redrawn in the browser and kept in the private R2 bucket. Feedback text is never
logged or emailed. `FEEDBACK_EMAIL` stays out of the repository.

## Ad journey round — 23 November 2026

From release 6c2b261 the human asked to track the journey from an ad to a household's first record,
and to make the first entry easy:
- A Malayalam ad page `/ml`.
- A short random ref at the end of the prefilled WhatsApp greeting, removed on arrival.
- Times for page open, WhatsApp tap, first message, agreement, WhatsApp link and first record.
- A welcome that asks for one entry, with a one-time line after the first saved one.

`docs/ad-journey-round/contract.md` supersedes the "Hi FinBoy"-only greeting and the earlier welcome
copy only as documented there. One agent on feat/finboy-ad-journey, loopback 8151/3151, disposable
finboy_signup, migration `0023_signup_visits`. A visit keeps only cleaned utm tags, the page, its
language, coarse browser and phone classes and times: no IP address, cookie, device ID, User-Agent or
click ID. Visits that lead nowhere go after 90 days, and erasure unlinks them. Logs never carry a ref.


## Advisor edits round — 23 November 2026

From feat/finboy-ad-journey 047213e the human asked that Ask analyse every payment properly and be
allowed to fix records: it shows the exact changes, one tap applies them all and one Undo puts them
back, on the web and on WhatsApp. Ask may change categories (one payment or every payment to a
payee), mark own-account transfers so they stop counting as spending, rename payees (remembered for
their next entries) and set budgets and the savings goal. Amounts, dates and deleting stay on the
Transactions page. `docs/advisor-edits-round/contract.md` supersedes "Ask reads records through
read-only tools" and "WhatsApp never confirms, edits or deletes records" only as documented there.
One agent on feat/finboy-advisor-edits, loopback 8161/3161, disposable finboy_signup, migration
`0024_record_changes`. `ADVISOR_EDITS_ENABLED` stays false until `pnpm eval:advisor` passes live and
the human approves the release. WhatsApp never merges or deletes records; logs carry counts, never
payees or amounts; admins never see change sets.

## Diary accuracy round — 30 November 2026

From release d3a7ac3 the human asked to build the high-priority Jira work that fits one round:
SCRUM-12 (amounts said in words), SCRUM-13's sums, SCRUM-15 (entries that went to Ask), SCRUM-14's
bare amounts and SCRUM-21 (the webhook). `docs/diary-accuracy/contract.md` supersedes these only
for diary entries and the webhook, as documented there:
- "a lone number word needs rupees named";
- "a webhook call with any unreadable item is rejected".

One agent on feat/finboy-diary-accuracy; no migration, flag or dependency; `pnpm eval:diary` gates
the reader. Nothing new is stored. Logs carry stages, codes and field paths, never message text,
payees, amounts or phone numbers.

## Totals and lists round — 1 December 2026

From release ef0ad5a the human approved a plan for Jira SCRUM-36, 13, 28, 18 and 19, and chose:
- a sign-up cap of 300 (done on 1 December);
- an evening check-in offered once to new and existing households;
- the weekly summary folded into Sunday's check-in;
- check-ins paused after 7 unanswered sends.

Round A, on feat/finboy-totals-lists, does three things:
- it answers whole-message total and balance questions from the money engine with no model, on
  WhatsApp and in Ask;
- it splits lists of items in code;
- it adds a once-a-day line after the third record of a day.

`docs/totals-round/contract.md` supersedes "questions go to the advisor" and the several-item
amount rule only as documented there. Backend only; no migration, flag or dependency; loopback
8061/3061, disposable finboy_signup. Nothing new is stored, and logs carry outcomes and counts.
Round B (the evening check-in, migration 0026) waits for Meta to approve `finboy_evening_checkin`
and `finboy_weekly_summary`.

## Evening check-in round — 2 December 2026

From release 4b8ce31 the human started Round B of the 1 December plan: the evening check-in
(SCRUM-18). FinBoy offers it once, after a saved entry, to new and existing households. It goes
out at about 8 pm IST on days a household hasn't written: inside the 24-hour window as a free
message, outside it as an approved template. On Sunday the week's summary takes its place
(SCRUM-65). It is the only unasked message that day, and it pauses after 7 unanswered sends.
`docs/evening-round/contract.md` records it. One agent on feat/finboy-evening-checkin, loopback
8061/3061, disposable finboy_signup, migration `0026_evening_checkin`. `EVENING_CHECKIN_ENABLED`
stays false until the human releases it and decides on the three templates Meta filed as
MARKETING. Nothing new is stored but dates, kinds and delivery states; logs carry kinds and
outcomes only.

## Own categories round — 2 December 2026

From main 918d856 the human asked for category choice that is dynamic and customisable, but simple
(Jira SCRUM-16), on WhatsApp and the web's records:
- A household types its own name ("kuri") in WhatsApp's category list. The record takes it at once,
  counted under a main category the household then chooses, and payee memory keeps it.
- The list keeps at most 4 own names, so main categories stay. At the cap of 10, a card removes one.
- The web shows names on records, offers them in the correction form, and renames, regroups or
  removes them on "Your categories".

Reports, budgets, totals, Ask and triage stay by main category. `docs/personal-categories/contract.md`
records it. One agent on feat/finboy-own-categories, loopback 8061/3061, disposable finboy_signup,
migration `0029_personal_categories`. `PERSONAL_CATEGORIES_ENABLED` stays false until the human
releases it after a native read of the Hindi and Malayalam lines. Names are household data: never
logged or shown to admins.

## Period questions round — 3 December 2026

From main 91e1126 the human asked to fix, properly, what one household's WhatsApp day showed:
"Outing last 7 day" was saved as ₹7, "Friends 22" was saved with the payee "Friends", and Ask
totalled that payee (₹22) instead of the category (₹59).
- Lengths of time ("last 7 days", "पिछले 7 दिन", "കഴിഞ്ഞ 7 ദിവസം") are never amounts. A message whose
  only number is one is a question.
- A category word is never a payee; a business such as Swiggy is.
- One spending category's total is answered by code on WhatsApp and in the advisor.
- Ask's model gets a `last_n_days` period and reads a category word as a category.
- A due that names two dates always asks which one, whatever date the model copied.

`docs/period-questions/contract.md` supersedes "a category goes to the advisor"
(`docs/totals-round/contract.md`) only for one spending category's total. One agent on
feat/finboy-period-questions; no migration, flag or dependency. `pnpm eval:diary` gates the reader.
Nothing new is stored.

## First-day round — 13 December 2026

From release f178f4d the human asked to fix, properly and without breaking anything, what the 11–13
December click-to-WhatsApp ad cohort (97 households, 3 AutoPay trials) showed:
- A household's WhatsApp messages are answered one at a time, in arrival order. A second entry sent
  while the first was being read had failed and gone unanswered. A message that fails before any
  reply now gets "please send it again".
- A voice transcript in a script FinBoy can't read is heard once more in Malayalam or Hindi.
  `gpt-transcribe`'s reported language counts only in its script, so a Malayalam speaker never
  gets a Hindi reply.
- Households waiting to start their trial are offered the evening check-in after Start My Free
  Trial. They get no check-in while their entries wait for the trial.
- With no entries yet, "ok", "hi", "FinBoy" or "how does this work" get a how-to with no model call.
  "Malayalathil para" and the like choose a language.
- A free entry is a message, however many items it lists.
- A click-to-WhatsApp ad's ID is recorded as where a new household came from. The click ID and the
  ad's words are never kept.

`docs/first-day-round/contract.md` supersedes the free-entries "every record counts" rule and the
"offer after the trial" slot rule only as documented there. One agent on feat/finboy-first-day;
backend only; no migration, flag or dependency; integration tests on the disposable `finboy_test`.
Logs carry outcomes, stages and exception types, never message text, transcripts, ad words or
click IDs.

## Next-ad round — 23 December 2026

From main 6c3f984 the human asked to choose, plan and build the major pending Jira tickets: SCRUM-14,
16, 22, 23, 32, 41 and 84.
- Money in hand is never saved as income or spending.
- The amount question names the item.
- Transactions downloads as Excel or CSV, and "excel" on WhatsApp sends the file into the chat, free
  for every household.
- Reply times are logged by part, and FinBoy's log events are kept for 90 days.
- Own categories are merged in with their flag off; their migration is `0029_personal_categories`.
- Malayalam spoken replies go on once the human has picked a Sarvam voice.

`docs/next-ad-round/contract.md` records it. One agent on feat/finboy-next-ad, in the
finboy-own-categories worktree; loopback 8061/3061, disposable finboy_advisor and finboy_billing;
new dependency XlsxWriter. `pnpm eval:diary` gates the reader. An exported file is never stored or
logged; Meta keeps its own copy of a WhatsApp file for up to 30 days.

## Day-two round — 24 December 2026

From feat/finboy-next-ad 9ee01a2 the human asked for the next round of Jira tickets: SCRUM-85, 29, 33
and 34. They chose the trial card after the third entry with five free entries, one unasked message
on every new household's first evening, and agreed to "clear today".
- The first entry's reply only asks for one more. The Amount question names the saved amount.
- `EVENING_FIRST_ENABLED` stays false until the human releases it. The message goes once ever, inside
  the 24-hour window, and never after STOP, a No or another unasked message that day.
- "ok", "thanks" and "hi" get a fixed reply. "Yes" still answers a question Ask just asked.
- "list" shows entries by date. "clear today" rejects the day's typed, spoken and photographed entries
  after one tap, and one tap puts them back. Nothing is deleted, and imports stay.
- Admin Growth shows how many first savers save another entry within a day.

`docs/day-two-round/contract.md` supersedes the evening round's "opt-in", the first-day round's trial
timing and "ok" reaching Ask, only as documented there. One agent on feat/finboy-day-two, in the
finboy-own-categories worktree; loopback 8061/3061, disposable finboy_advisor and finboy_billing;
migration `0030_first_evening`; no new dependency. Hindi examples say "ऑटो 30", never "बस 30", which
reads as "just 30". Logs carry kinds, stages and counts only.

## Safety-net round — 24 December 2026

From release 8ec0d04 the human asked for the next round. The WhatsApp token had expired and FinBoy sent
nothing for 17 hours without anyone noticing, so this round covers SCRUM-86, 87 and 88, and switches on
SCRUM-23.
- **Watch job:** every 10 minutes it checks replies, the WhatsApp token, the 8 pm job and the off-server
  backup, and emails `WARNING_EMAIL`. Admin System shows the same rows. A GitHub schedule opens the
  site and the API from outside.
- **Backup outside the server:** the nightly dump and `production.env`, encrypted to the owner's public key,
  kept seven days in the private R2 bucket. The private key never reaches the server, R2 or the
  repository.
- **Stop AutoPay in WhatsApp**, in all three languages. The human chose that nobody is told before their
  first charge; FinBoy mentions stopping only after STOP.
- kavitha is the Malayalam voice. Own categories stay off until their Hindi and Malayalam lines have
  had a native read.

`docs/safety-net-round/contract.md` supersedes "backups stay on the server" and "secrets live only in
`~/.config/finboy/secrets.env` and gitignored env files" (for the encrypted copy only) as documented there.
One agent on feat/finboy-safety-net, in the finboy-own-categories worktree; loopback 8061/3061, disposable
finboy_advisor and finboy_billing; migration `0031_watch`; no new dependency. The warning address stays out
of the repository, which is public. Warnings, rows and logs carry counts, times and fixed words only.
`whatsapp_phone_number_id` and `whatsapp_business_account_id` are secrets in Settings: use
`.get_secret_value()`, and give tests stand-ins that mask them.

## Trial set-up round — 24 December 2026

From feat/finboy-safety-net 3e8a1a4 (not released) the human asked for the next round. In December, 87
households were sent Start My Free Trial, 14 opened Razorpay's window and 3 finished: the window demands a
phone number and an email address before it shows a payment app. The round covers SCRUM-89, 90 and 91.
- **AutoPay stays first**, as the human confirmed after seeing the numbers.
- **The payment step:** a WhatsApp pay link passes the household's own number to Razorpay, and the page says
  so first. The page gives three steps, asks once what stopped people, and `trial_setups` keeps how far each
  household got, in fixed codes. Razorpay's window still asks AutoPay customers for an email address: its
  dashboard switch covers one-time payments only. The human chose to ask Razorpay's support before FinBoy
  fills in an address of its own.
- **A backup for models:** when Sarvam or DeepSeek fails or hangs, OpenAI hears the voice note or reads the
  entry (`services/standby.py`). The watch job emails the owner about it.
- **1,000 places** (`SIGNUP_LIMIT` in production), with an email at 50 left and when the list is full.

`docs/trial-setup-round/contract.md` supersedes "prefill only for the matching signed-in household" and "never
retried with another provider" (Sarvam and DeepSeek only) as documented there. One agent on
feat/finboy-trial-setup, in the finboy-own-categories worktree; loopback 8061/3061, disposable finboy_advisor
and finboy_billing; migration `0032_trial_setup`; no new dependency. Logs, rows and emails never carry a phone
number, UPI ID, bank text or User-Agent.

## Home Fund round — 25 December 2026

From feat/finboy-trial-setup e2b100b (production is a1e25d7) the human asked for the Home Fund as a full feature
(SCRUM-92, 11 of its 12 tickets): someone who sends money home and the family who spends it share one balance.
- **Money sent is never an entry.** The payer adds it, the home logs its spending in its own chat, and both see what's
  left. "personal" keeps an entry out of the fund and away from the payer.
- **`services/funds/views.py` decides who sees what, once.** Every screen, message, file and answer reads it. Never add
  another way to read a fund. Until the home shares its entries the payer gets whole months only.
- **The payer pays** ₹299 a month or ₹2,999 a year, with Premium for both. The home never sees a price, a trial or a
  payment, in the chat, on the website or from the API.
- **The payer hears** when the fund runs low and once a week, in their own evening, at most one unasked message a day.
- **Admins** see who is in a fund and in what state, never an amount or a category.

`docs/home-fund-round/contract.md` supersedes "money sent home counts as spending", "one household, one plan" and "no
unasked message except those a household switched on" only as documented there. One agent on feat/finboy-home-fund, in
the finboy-own-categories worktree; loopback 8061/3061, disposable finboy_advisor and finboy_billing; migration
`0033_home_fund`; no new dependency. `HOME_FUND_ENABLED`, `HOME_FUND_OFFERED` and the web build's
`FINBOY_HOME_FUND_PAGE` stay off until the human releases each. Invitation codes are kept only as a keyed digest; logs
carry stages, roles and outcomes, never a name, code, amount or payee. Never propose or file tests by hand with
families, interviews or pilots: the human wants features, with their rules and tests.
