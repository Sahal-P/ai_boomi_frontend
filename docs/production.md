# Authorized private production deployment

**Current migration, 29 October 2026:** finboy.io is served by a standalone Next.js
frontend on voxpay behind nginx, using a same-origin loopback API route. The previous
Vercel frontend is temporarily retained during cutover. Current progress, verification,
release automation and rollback are tracked in [voxpay frontend hosting](voxpay-hosting.md).
The older deployment descriptions below are historical unless that document says otherwise.

The human authorized GitHub publication, main integration, Vercel frontend and
voxpay backend on 24 October 2026, then chose private single-household access and
an antlegs.in subdomain. This supersedes the old prohibition on production for
this deployment only. Self-serve sign-up came later and stays off until `SIGNUP_ENABLED` is set
(see the [sign-up release procedure](#sign-up-release-procedure)).

Both requested repositories preserve the complete monorepo and all named branches,
including the immutable ready base. Vercel builds apps/web; voxpay runs apps/api.
Shared lockfiles/history remain intact. A complete design snapshot is committed
in a separate publication worktree; its original uncommitted worktree is untouched.
The integrated product already selectively incorporated that design. Snapshot
ancestry is recorded without replacing newer product routes, helpers or privacy copy.

## Access and network

Production refuses to start without a scrypt password hash, independent Fernet
session key, and exact HTTPS web origin. Login returns a 12-hour __Host cookie,
Secure/HttpOnly/SameSite=Lax. Passwords/session values never enter browser storage,
frontend config, Git or logs. Sign-out clears the browser cookie; rotating the
session key invalidates all sessions. There is no self-service password recovery.
Keep the generated password in the private local production-access.txt file.

All product/import/finance/assistant/privacy routes require a session. State-changing
requests require the exact Origin. OAuth callback remains independently protected by
single-use state/PKCE. WhatsApp's signed webhook is a separate public exception;
production WhatsApp stays disabled pending explicit renewed provider setup.
Health is public and safe. Production API docs/OpenAPI are disabled.

Vercel uses NEXT_PUBLIC_API_URL=/ and FINBOY_API_ORIGIN=https://finboy-api.antlegs.in
to proxy /api/v1 through an external rewrite. Cookies remain first-party. There is
no serverless API body parser in this path. API/provider keys stay only on voxpay.
Preview builds receive no production environment; do not add production credentials
or production-origin proxy settings to preview environments.

**Direct API calls (29 October 2026).** Vercel's proxy could not reach the API about 4 times in 10
(`502 ROUTER_EXTERNAL_TARGET_CONNECTION_ERROR`; the attempts never arrived at the host), while
direct requests always worked. So the browser now calls `https://finboy-api.antlegs.in` itself:
- Vercel's Production `NEXT_PUBLIC_API_URL` is that origin. It is not a secret.
- The web client sends `credentials: "include"` to that origin only, and the .eml upload does
  the same.
- The API allows credentials for the exact web origins only. State-changing requests still need
  that Origin.

The household cookies stay `__Host-`, host-only on the API host, Secure, HttpOnly and
SameSite=Lax. `finboy.antlegs.in` and `finboy-api.antlegs.in` are the same site, so browsers send
them. Everyone signs in once more after the switch. `FINBOY_API_ORIGIN` and its rewrite stay, so open
tabs keep working and `/` remains a rollback. Rate limits now see each visitor's own address
instead of Vercel's.

The Connect page uses the shared API URL helper, including the `/` proxy setting.
When the Gmail callback host differs from the frontend host, authenticated
authorization issues an encrypted 60-second, single-use handoff to the API host.
That host consumes the handoff before creating fresh OAuth state/PKCE and setting
its host-only callback cookie. The handoff route is public only to redeem this
capability; Gmail authorization and finance routes still require the household
session. Handoff and OAuth redirects are non-cacheable and suppress referrers.
No session or OAuth cookies are shared with sibling antlegs.in applications.

The API listens on 127.0.0.1:8020 under a dedicated unprivileged systemd service.
Nginx terminates HTTPS and turns off access/error payload logging and proxy body
buffering. Existing nginx sites, Finind services and databases remain untouched.
The existing PostgreSQL service hosts a separate finboy_prod database and role.
FinBoy uses loopback PostgreSQL; its role must be restricted from non-loopback
authentication in pg_hba.conf without changing other applications' rules.

## Releases and recovery

Install uv/Python 3.15, ffmpeg/ffprobe and nginx/certbot from official sources.
Extract a reviewed git archive into /opt/finboy/releases/COMMIT. Sync uv --locked
--no-dev with an isolated .venv and shared managed Python under /var/lib/finboy.
Load /etc/finboy/production.env without printing values, apply additive Alembic
migrations, check drift, switch current atomically, then restart only finboy.service.
Retain previous release and a PostgreSQL custom-format backup for rollback.
Migrations are never automatically downgraded. Do not run tests or fixture evaluation
against production. Backups are private and contain financial data. The daily root-only
backup timer keeps seven days of custom-format archives on the server and checks them
with pg_restore --list. One encrypted copy a day also leaves the server: see "Backups
outside the server". Hosted Privacy discloses backup retention.

Nginx configuration templates are in deploy/. Test nginx -t before reload. Use
Certbot webroot/HTTP challenge and a renewal deploy hook that reloads nginx only
after nginx -t. Confirm the certificate and unattended renewal with a dry run.

Gmail uses a new explicitly registered direct HTTPS backend callback:
https://finboy-api.antlegs.in/api/v1/connections/gmail/callback. OAuth codes avoid the
frontend proxy; nginx access logs are disabled. Local callback registrations remain. Human handles
Google consent. Testing mode still expires refresh tokens after seven days.
Never claim production Gmail works until callback registration and live import pass.

Provider keys are reused privately without regenerating existing local credentials.
Production uses the real IST clock, not DEMO_TODAY. Synthetic demo mailbox remains
available through the same pipeline. Actual speech and all deferred WhatsApp voice,
microphone and Gmail acceptance limitations remain recorded in handoffs/agent-5.md.

## Verified live state — 24 October 2026

- Vercel project shl-s-projects/ai-boomi-frontend, apps/web, Node 24; Git connected
  to Sahal-P/ai_boomi_frontend. Production domain finboy.antlegs.in. Only the two
  origin/proxy settings are configured there; provider/access secrets stay backend.
- GoDaddy A finboy-api points to the authorized voxpay host; frontend CNAME uses
  Vercel's project-specific recommended target. Existing DNS records were preserved.
- Both repositories have all 12 named branches and main as default. All branch tips
  are ancestors of assembled main. No force push, history rewrite or branch deletion.
  Original design and A2 uncommitted worktrees remain unchanged. Snapshot ancestry
  commits explicitly retain newer integrated code instead of applying stale routes.
- Actual public HTTPS health returns 200; unauthenticated money/transaction/privacy
  requests return 401; docs/OpenAPI return 404. Proxy household login/cookie roundtrip
  and authenticated readiness passed. Cross-origin deletion returns 403.
- Actual production import processed 42 .eml, 36 candidates, 26 transactions, six
  merged duplicates, two review items and zero failures. Expected 62000/37420/9800/
  14780 tracked totals passed; category correction produced food 7860. No SQL seeding.
- Actual production EN/HI/ML assistant facts match; each speech API returned an MP3
  that decoded locally. Measured speech latencies were 3.666/3.454/8.914 seconds.
  This establishes production HTTP/media, not human microphone or phone playback.
- A >4.5MB invalid multipart request reached the backend and returned its fixed 400
  with a request ID, validating the rewrite path without importing invalid records.
- pnpm check passed 375 backend unit tests, 16 web tests, lint and strict TypeScript;
  pnpm build passed. Local PostgreSQL integration 28/28 and schema drift passed.
  Production applied only additive migrations to a newly isolated database; no test
  suite was run against production. Actual head is 0003_whatsapp, no drift.
- gitleaks full-ref history scan passed. Private local/server env files are mode 600.
- API runs on loopback 8020 as finboy.service; existing Finind services stayed active.
  Certificate expires 21 January 2027; Certbot renewal dry-run passed. Daily backup
  timer is active and initial pg_restore archive listing passed; full restore drill
  and off-host recovery copy remain operator follow-ups. Server retains ~10GB free.

Remaining human acceptance: live Gmail disconnect/revoke
on the deployed callback; browser microphone and chooser checks from the prior handoff.
WhatsApp remains deliberately disabled in production. English phone text acceptance
belongs to the previous local verifier; live voice remains explicitly deferred.
No public signup, Meta app publication, broad public tunnel or renewed WhatsApp grant
was performed by production deployment.

## Connect repair — 24 October 2026

The deployed Connect page crashed because its Gmail URL builder treated the `/`
production API setting as an absolute URL. A regression test reproduces that
configuration and the URL builder now shares the same validation as API requests.
Cross-host Gmail tests also exercise household login, the one-use handoff, callback
cookie domain, mocked Google exchange/import scheduling, replay/expiry rejection,
and unauthenticated finance-route rejection. These are automated checks; live Google
consent and actual Gmail import must still be recorded separately.

Repair verification: `pnpm check` passed 377 backend unit tests, 19 web tests,
lint and strict TypeScript. `NEXT_PUBLIC_API_URL=/ pnpm build` passed. The API
release is `/opt/finboy/releases/7bf4587`; only finboy.service was restarted after
a successful private backup. Public HTTPS health is 200, unauthenticated finance
and Gmail authorization requests remain 401, and existing Finind, nginx and
PostgreSQL services stayed active. No schema changes or production test suites.
The human signed in; the repaired live Connect page rendered at 1440×1000,
390×844 and 320×740, and Connect Gmail reached Google's account chooser with the
direct backend callback.

The human then completed Google consent. The live Privacy page showed Gmail active,
a last scan at 05:27 IST on 24 October 2026, and the Gmail-connected/import-completed
audit entries. A read-only operational metadata check confirmed 15 candidate emails
processed: four transactions created, all four awaiting review; nine emails skipped;
two emails normalized but yielded no usable transaction events and were marked
failed. The run completed with no run-level error. This verifies the live deployed
callback and first Gmail import, with partial message extraction explicitly recorded.
No revoke/delete action was performed and no mailbox content or financial fields
were printed during verification.

## Financial-event eligibility hotfix — 24 October 2026

Release `/opt/finboy/releases/988a731` requires a bounded, affirmative financial
claim with its own amount and proof before admitting a ledger event. Salary/job
advertisements, examples, balances/limits, negations and future payment instructions
cannot become transactions through global keyword matching. Explicit model rejection
suppresses weak rules; anchored settlements with model disagreement stay in review.
Conflicting bill/EMI claims fail extraction instead of silently becoming deductions.
The live cache policy is versioned. No dependencies, HTTP contracts or schema changed.

`pnpm check` passed 556 backend unit tests, 19 web tests, lint and strict TypeScript;
`NEXT_PUBLIC_API_URL=/ pnpm build` passed. There are 179 new synthetic eligibility
and persistence regressions; the prior rules/offline fixture oracles still pass.
No test suite or fixture evaluation ran against production.

A staged read-only check re-fetched the exact reported Gmail message using the
existing grant, matched its stored source hash and returned non_financial/zero
events. No model/provider extraction request or database write was used for that
shadow check. A private backup succeeded before promotion; only finboy.service
restarted. Public proxied health is 200, unauthenticated finance is 401, and existing
Finind/nginx/PostgreSQL services remain active.

Three proven old job-ad false positives were non-destructively reclassified:
sources are non_financial/skipped and transactions rejected with system revisions
and audit events. Checks required pending/zero-confidence state, no payment proof,
no human changes/locks, no financial links/dependents, the original cached model
veto, and a fresh matching message rejected by the new policy. Original evidence
and values remain. Zero confirmed or human-corrected records changed; no records
were deleted. Other review candidates remain available. This is not a guarantee
of perfect extraction for arbitrary future messages.

The ongoing UX Backend/Product integration must merge this hotfix from main before
release, preserving its eligibility policy alongside the new dataset/retry features.
See `handoffs/ingestion-eligibility-hotfix.md`.

## UX remediation release procedure

The UX round is authorized from b572565 under the implementation brief and
`docs/ux-round/api-contract.md`. Only Agent 1 releases after Agent 2's explicit handoff
and assembled real UI/API verification. Preserve the latest reviewed running release until
integration gates pass; check current again before promotion. API/schema support deploys before the dependent frontend.
The read-only `/api/v1/demo` is a new explicit public exception; it cannot access the
household database. The legacy household demo-import mutation is disabled.

Before migration, run the aggregate read-only source inventory described in
`ux-round/data-isolation-operations.md`, make/validate a private backup, and verify no
active import is being terminated. Stop/restart only finboy.service when necessary
to prevent old reconciliation code writing through a new scope migration. Apply
0004_ux_trust, 0005_scan_continuation and 0006_event_origins; preserve all data/revisions and quarantine
mixed provenance. Never reset the production ledger. No automatic schema downgrade
or old-code rollback that bypasses scope filters. Record any actual mixed-data
operator acceptance separately from passing synthetic preservation tests.

Keep the same session key/password hash, Gmail grants/callback, provider credentials,
proxy origins, DNS, nginx sites and other applications. Do not run tests or fixture
imports in production. Production checks are read-only health/access/schema/provider
configuration and human-session browser journeys, with consent/playback gaps explicit.

Read-only UX preflight on 24 October 2026: production provenance inventory returned
26 demo-only transactions, four demo-only obligations and zero mixed transactions
or obligations. Only aggregate operational counts were printed; no source/financial
fields were read into console output. The current service/release remained unchanged.
Repeat the inventory immediately around migration rather than assuming it is frozen.

The extended read-only UX preflight also found zero merged transactions. 0006 retains
original event lineage for later exact source deletion and removes derived private
review snapshots with the deleted evidence. Unknown older merge lineage fails closed
before deletion instead of guessing. No production privacy action was run for UX tests.

## UX release executed — 24 October 2026

The combined application source `3098a14` is deployed: voxpay current points to
`/opt/finboy/releases/3098a14`; Vercel production deployment
`6BST4o7vdCJjU5GwoP3tnxUStGyh` was Ready for main on `finboy.antlegs.in` (42-second build).
This supersedes the earlier runtime/schema observations above while preserving the eligibility
hotfix. Subsequent release-evidence/test-only commits preserve the same application source.

A fresh private backup passed archive listing. Immediate preflight found zero active imports,
26 demo-only transactions, four demo-only obligations, zero mixed records and zero invalid
cross-scope payment links. Additive 0004–0006 migrations preserved record/source/import counts;
revision/audit counts did not decrease. Current schema is `0006_event_origins`, no drift;
source origins are complete and household reads have zero demo-provenance contamination.
No production record reset/deletion, test suite, fixture import or general rescan was performed.

Only FinBoy stopped/started. Finind, Finind Celery, nginx and PostgreSQL remained active.
Public health and read-only demo return 200; unauthenticated finance/privacy return 401;
docs/OpenAPI return 404, both directly and through the frontend. The existing human household
session survived. Actual browser Sources controls, summary coverage/household identity and
exact evidence passed; evidence dialogs returned focus with no horizontal overflow at
1440×1000, 390×844 and 320×740. The public sample rendered its persistent read-only identity.
Provider keys, session/password settings, Gmail grants/callback, DNS and proxy origins stayed
unchanged. No new consent or microphone permission was requested for this release.

See `handoffs/ux-integration.md` for commands, verification boundaries and CI, and
`ux-round/implementation-map.md` for F01–F38 software completion versus human acceptance.
Never roll the pre-scope API back onto the migrated database; recover forward with scoped code.

## Capture and AI release configuration

The human authorized the coordinated release of the committed capture and live-AI
assistant changes after local verification. The release applies only additive migration
`0007_whatsapp_capture`, after a validated private backup and an active-import check.
Record counts must remain unchanged. Preserve household sessions, Gmail grants and
all unrelated host applications. Only FinBoy is stopped/restarted.

The reviewed assistant model remains `gpt-6-luna`; the newly supplied OpenAI key is
transferred privately from the operator's secrets file to `/etc/finboy/production.env`.
No other production credential or setting changes. Never copy it to Vercel or Git.

Deploying the capability does not activate unverified providers. Production speech
remains `openai` and WhatsApp remains disabled (both since changed: speech is Sarvam from
14 December 2026, see [voice](voice.md#sarvam-ai-malayalam-voice-round-28-october-2026)). Future Groq activation requires a
verified `GROQ_API_KEY`, `GROQ_TRANSCRIBE_MODEL=whisper-large-v3-turbo` and
`SPEECH_TRANSCRIBE_PROVIDER=groq`. Screenshot activation additionally requires a verified
`OPENAI_VISION_MODEL` and separately authorized WhatsApp acceptance. No such live
Groq/vision/WhatsApp acceptance is claimed by this release.

## WhatsApp production activated — 24 October 2026

The human explicitly requested activation after the coordinated release. Production
now has `WHATSAPP_ENABLED=true` with the same private one-sender allowlist, app and
phone context. The renewed token was validated for the existing app, required grants
and phone/WABA access, then exchanged server-side for a long-lived user token expiring
23 December 2026 at 06:37:10 UTC. No system user, new app/phone, recipient or billing
change was created. Credentials remain private; stable encryption/session/Gmail keys
and all unrelated provider settings are preserved.

Meta Dashboard verified and saved the exact production callback
`https://finboy-api.antlegs.in/api/v1/whatsapp/webhook`; fresh Graph reads confirm its
active `messages` subscription and the existing WABA/app subscription. Public exact
challenge succeeds; wrong verify token and invalid signature return 403. Finance
remains authenticated (401 without session), and health returns 200. Only FinBoy
restarted; Finind, Celery, nginx and PostgreSQL remain active.

`OPENAI_VISION_MODEL=gpt-6-luna` passed a synthetic image-input check through the real
reader: one grounded event, matching amount and review-only confidence; zero database
writes. Production speech remains OpenAI; Groq is not configured. Real production text
receipts completed without errors and an outbound reply reached Meta `read` status.
This is actual text transport; it does not establish phone voice playback or a real
image-to-review round trip. The earlier human-deferred voice acceptance remains pending.

Readiness now compares the database revision with the deployed Alembic head instead
of a hard-coded old revision. Current 0007 reports current; 0006 remains degraded.
`pnpm check` passed 733 backend unit and 39 web tests, lint and strict TypeScript;
the production-shaped build passed. No schema or dependency change accompanies this
readiness correction, and no test suite was run against production.

## Village pilot release procedure

The human authorized release of `feat/finboy-village-pilot` through `194c6e2` on 26 October
2026 and separately selected owner pilot mode. Release follows the steps above: validated private
backup, active-import check, additive migration `0008_village_pilot`, drift check, restart of
`finboy.service` only. Record counts must stay unchanged; with every `users.pilot` false the
owner's web app and WhatsApp question flow behave as before.

Then, in order and only as the human approves each step:

1. Dogfood week: `python -m finboy.services.pilot.cli owner on` switches the owner's own number
   to the pilot flows; `owner off` switches back.
2. Enroll each household: `pilot.cli enroll` prints "Pilot household N" and its UUID. The human
   registers the number as a Meta test recipient (at most 5 recipients on the test number),
   adds `"<number>": "<uuid>"` privately to `WHATSAPP_SENDER_ALLOWLIST_JSON` in
   `/etc/finboy/production.env`, and restarts only `finboy.service`.
3. Reminders: after Meta approves the template in [the pilot contract](pilot/contract.md#reminder-template-human-step),
   set `WHATSAPP_REMINDER_TEMPLATE`, restart, then install
   `deploy/finboy-pilot-remind.service` and `.timer` and enable the timer. The job runs every 30
   minutes and sends only 08:00–20:00 IST; it prints counts only. Without a template, leave the
   timer disabled: reminders then follow each household's next reply.
4. Weekly: `pilot.cli report --weeks 1` prints counts only for the pilot review.
5. Erasure on request: `pilot.cli erase <uuid> --confirm`, then remove the number from the
   allowlist and from Meta's test recipients.

Never run tests against production; real Hindi voice, phone taps, low-end Android playback and
reminder delivery are recorded as human acceptance, separately from automated checks.

## Sign-up release procedure

`feat/finboy-signup` adds self-serve households ([contract](signup-round/contract.md)). Release
follows the steps above: validated private backup, active-import check, additive migration
`0009_signup`, drift check, restart of `finboy.service` only. With the new settings unset,
production behaves as before: the owner signs in with the household password, the login page
shows no WhatsApp or Google button, and WhatsApp answers only the allowlist. Keep
`WEB_SESSION_KEY` stable: it also keys the login-code and nonce HMACs, so rotating it signs
everyone out and voids codes in flight. Vercel needs no change; the web app reads the public
sign-in settings from `GET /api/v1/auth/session`.

Then, in order and only as the human approves each step (settings go in
`/etc/finboy/production.env`, followed by a restart of `finboy.service` only):

1. **WhatsApp number:** move the Meta app to the real business number and a permanent System
   User token, then set `WHATSAPP_PUBLIC_NUMBER` (digits only). The test number replies only to
   its registered test recipients, so public sign-up must wait for this step.
2. **Google:** create the sign-in-only client, set `GOOGLE_SIGNIN_CLIENT_ID`, and complete brand
   verification with the reviewed `/privacy-policy` and `/terms`. Keep
   `GMAIL_FOR_NEW_ACCOUNTS=false` until Google verifies the Gmail scopes.
3. **Open sign-up:** set `SIGNUP_ENABLED=true` and `SIGNUP_LIMIT=100`. `SESSION_DAYS` (30),
   `DAILY_AI_LIMIT` (100) and `DAILY_VOICE_LIMIT` (60) have defaults.
4. **Daily:** `python -m finboy.services.accounts.cli counts` prints counts only (agreed,
   pending, limit, waitlist). `tidy` removes sign-ups that never agreed within 7 days; new
   sign-ups also tidy a bounded batch as they arrive.
5. **Closing:** `SIGNUP_ENABLED=false` stops new households only. Existing households keep
   signing in with WhatsApp or Google, and new numbers are ignored as before.
6. **Cap raised (SCRUM-36):** on 1 December 2026, `SIGNUP_LIMIT=300` was added to
   `/etc/finboy/production.env`; it hadn't been set, so 100 was the code default. Only
   `finboy.service` was restarted, and `counts` showed limit 300. Review the admin households
   list (one query) and the growth page's `MAX_PAIRS` before going near 1,000.

People delete their own household from Privacy → "Delete my account"; the owner household cannot
be deleted from the web. Reminders stay pilot-only until self-serve template sends exist. Real
phone sign-ups, Google sign-in and voice quick add are recorded as human acceptance, separately
from automated checks.

## Companion branding release — 28 October 2026

The human selected the yellow companion logo, then authorized merge, push and deployment.
Commit `65b05b6` adds the outlined FinBoy wordmark, twelve SVG variants, PNG/ICO/Apple/app
icons and the manifest; navigation, sign-in, legal pages, footer and README share the mark.
Main and the branding branch were pushed to both named repositories. Vercel production
`FDd7Y8VjAxvJARiUR9LhsDLQ9S4N` reached Ready, with `finboy.antlegs.in` assigned; fetched logo,
mark and 512 px icon match the committed bytes. Live public rendering passed at
1440/390/320 px. Health remains 200 and unauthenticated finance remains 401.

Only frontend identity changed. No backend code, database, provider, access or DNS setting
needed deployment or modification. Production test suites, fixture imports and financial
mutations were not used. Local resolver failures were worked around only in the verification
client using the actual public DNS address and normal HTTPS certificate validation.

A follow-up changes the pilot unit-test fixture to noon UTC on the configured business day,
fixing six existing CI failures caused by SQLite timezone loss and demo-date drift. It changes
tests only. UTC checks (908 API unit tests, 48 web tests, lint/types) and the production build
pass. See [branding release evidence](handoffs/finboy-branding.md) and [asset usage](branding.md).

## Sarvam speech release procedure

`feat/finboy-malayalam-voice` adds Sarvam speech and Malayalam
([contract](malayalam-round/contract.md)). It has no migration. With the new settings unset,
production uses OpenAI transcription and written Malayalam replies (Gemini was removed on 20
November 2026).

**Before release:**
- In Sarvam's dashboard, turn off training on your content and set Data retention → Model APIs
  → "No retention". The privacy policy promises this.
- Pick the Malayalam voice by listening.

**Release.** With approval, add the settings to `/etc/finboy/production.env`, then restart
`finboy.service` only:

```
SARVAM_API_KEY=<from the private secrets file>
SPEECH_TRANSCRIBE_PROVIDER=sarvam
SARVAM_STT_MODEL=saaras:v3
MALAYALAM_TTS_PROVIDER=sarvam
SARVAM_TTS_MODEL=bulbul:v3
SARVAM_TTS_SPEAKER_ML=<chosen voice>
```

**Check:** signed in as the household (readiness needs a session, even on loopback),
`/api/v1/readiness` should report `transcription_configuration` and `malayalam_tts_configuration`
as `configured`.

**Rollback:** set `SPEECH_TRANSCRIBE_PROVIDER=openai` and `MALAYALAM_TTS_PROVIDER=off`, then
restart.

**Acceptance:** record real phone voice notes in Malayalam, Hindi and English, and playback of a
Malayalam reply, as human acceptance, separately from these checks.

## Malayalam voice release — 29 October 2026

The human asked to merge, push and deploy `feat/finboy-malayalam-voice`, which sits on the sign-up
round. Merge commit `21138dc` (main was `bcc9ca4`) and the branches `feat/finboy-malayalam-voice`
and `feat/finboy-signup` were pushed to both named repositories without force. GitHub Actions
passed in both.

**Before release:** Ruff clean; 1,011 API and 48 web unit tests; strict types; `pnpm build` and
the Vercel-shaped build (`NEXT_PUBLIC_API_URL=/`); `pnpm db:check` (no drift); 74 PostgreSQL
integration tests; 232 Playwright tests (119 skipped by design). The published commits hold none of
the local provider keys.

**Backend.** Release `/opt/finboy/releases/21138dc` (archive checksum verified, `uv sync --locked
--no-dev`); `574b4ca` stays for rollback. A fresh private backup (`20261028T190355Z.dump`) passed
`pg_restore --list`. Under the production env file, before the switch: head `0009_signup`, no
drift, settings unchanged (OpenAI speech, Gemini Malayalam speech), the app builds, zero active
imports and zero in-flight WhatsApp messages. `current` switched atomically and only
`finboy.service` restarted (19:06 UTC). Loopback and public health returned 200, finance and
privacy returned 401, docs 404, and the webhook refused a wrong token with 403. nginx, PostgreSQL
and both Finind services stayed active, and no error-level line was logged afterwards. There was
no migration; transactions (69) and WhatsApp receipts (25) were unchanged. One household joined
through Google after the release (the first self-serve sign-up).

**Sarvam is not active in production.** The release adds no Sarvam setting, so speech stays on
OpenAI and Gemini until the human completes the dashboard steps and picks the voice (above).

**Frontend.** Vercel deployment `C8wHYhKMN3Cg6v15SjQAuA7cyvQ3` is Ready for main `21138dc` on
`finboy.antlegs.in`. The served privacy policy names Sarvam AI, and the live sign-in page at 1440 px
shows the large, centred QR code.

**Open issue: intermittent connection failures from Vercel's proxy.** Found while verifying; not
caused by this release, onset unknown. Through the proxy, 22 of 56 timed requests (39%, seven
runs) failed after about 31 s with Vercel's `502 ROUTER_EXTERNAL_TARGET_CONNECTION_ERROR`; 32 of 32
direct requests to the API from the same machine succeeded in about 0.1 s. On the host:
- the failed attempts never arrive. A header-only capture on port 443 showed no packets for them,
  not even SYN retries, while every connection that did arrive was answered;
- the successful proxied connections came from only two Vercel addresses (43.205.236.141 and
  65.2.125.144);
- the kernel reported no listen drops or overflows, there is no firewall or fail2ban, and the load
  was 0.09;
- DNS is a single A record (no AAAA); `nginx` listens on IPv4 only for 443.

The live effect is the sign-in page, and any app call, showing "FinBoy took too long to respond"
about four times in ten. It needs the VPS provider to check inbound filtering from AWS
`ap-south-1` addresses, or a different path between Vercel and the API. Do not call the site
healthy for real users until it is fixed.

**Still human acceptance:** phone voice notes in Malayalam, Hindi and English, playback of a
Malayalam reply, and a native read of the Malayalam copy (`malayalam.py`).

## Reply language and direct API release procedure

`feat/finboy-language-and-access`
([reply language](whatsapp.md#reply-language-29-october-2026), [direct API calls](#access-and-network)):

1. **Backend first,** following the steps above:
   - validated private backup and active-import check;
   - additive migration `0010_whatsapp_last_language`, which adds `last_language` and clears the
     stored reply languages;
   - drift check, then restart `finboy.service` only.

   Browsers see no change yet: CORS also allows credentials for the exact web origins.
2. **Web:** push main and Vercel builds. Then set Vercel's Production
   `NEXT_PUBLIC_API_URL=https://finboy-api.antlegs.in` and redeploy (`NEXT_PUBLIC_*` values are
   fixed at build time).
3. **Check:**
   - the sign-in page and Overview load every time, and the sidebar stays "Service available";
   - signing in with WhatsApp and Google works;
   - Review, Ask, quick add, an .eml upload and Gmail connect work;
   - a login code from a number with no history gets an English card.

**Rollback:** set `NEXT_PUBLIC_API_URL=/` and redeploy; the proxy path still works. Migration
`0010` is not rolled back (cleared languages are not restored).

## Money manager release procedure

`feat/finboy-money-manager` ([contract](money-manager-round/contract.md)):

1. **Backend first,** following the steps above:
   - validated private backup and active-import check;
   - additive migration `0011_money_manager` (budgets, merchant memory, check-ins, the savings
     goal, the check-in choice and wider prompt purposes);
   - drift check, then restart `finboy.service` only.

   Diary entries are saved at once from this restart. `WHATSAPP_CHECKIN_TEMPLATE` stays unset, so
   no check-in is offered or sent.
2. **Web:** push main; Vercel builds the Budgets card. This build also applies the saved
   `NEXT_PUBLIC_API_URL=https://finboy-api.antlegs.in`, so check the direct API calls as in the
   previous procedure.
3. **Check:**
   - health 200 and finance routes 401 without a session; migration head `0011_money_manager`,
     no drift; record counts unchanged;
   - on the owner's phone: "chai 20, auto 50" is saved, Category opens the list, then "food budget
     3000" and "this month";
   - after the web deploy: sign-in (WhatsApp and Google), Review, Ask, quick add, the Budgets card
     and the status dot, at desktop and phone width.
4. **Check-in, only after Meta approves the template:** set
   `WHATSAPP_CHECKIN_TEMPLATE=finboy_monthly_checkin`, restart `finboy.service`, then install and
   enable `deploy/finboy-checkin.service` and `.timer` (hourly on the 1st to 3rd; the job sends
   only 08:00–20:00 IST). `python -m finboy.services.pilot.cli checkin` prints counts only.

**The template** (`finboy_monthly_checkin`, category Utility, no buttons, four body parameters:
{{1}} month, {{2}} money in, {{3}} money out, {{4}} where most went):
- en: "Your FinBoy check-in for {{1}}: money in {{2}}, money out {{3}}. Most went on {{4}}. Reply
  "this month" to see this month so far, or STOP to stop FinBoy messages."
- hi: "{{1}} का FinBoy हिसाब: आए {{2}}, गए {{3}}। सबसे ज़्यादा {{4}} पर। इस महीने का हिसाब देखने के
  लिए "इस महीने" लिखिए, बंद करने के लिए "बंद"।"
- ml: "{{1}}-ലെ FinBoy കണക്ക്: വന്നത് {{2}}, പോയത് {{3}}. കൂടുതൽ ചെലവായത് {{4}}. ഈ മാസത്തെ
  കണക്കിന് "ഈ മാസം" എന്നും, നിർത്താൻ "നിർത്തുക" എന്നും അയക്കൂ."

**Rollback:** redeploy the previous release and restart `finboy.service`. Migration `0011` is
additive and harmless to the old code, so it stays; `alembic downgrade 0010_whatsapp_last_language`
removes it and its budgets, goals and memory if that is ever needed. Disable the check-in timer
first if it was enabled.

## Fast decisions release procedure

`feat/finboy-fast-decisions` ([contract](triage-round/contract.md)) has no migration. With
`TRIAGE_ENABLED` unset, production behaves as before, apart from two things: an explicit security
pick declines without an OpenAI call, and the new `triage.answered` and `whatsapp.processed` logs
show reply times.

**Before release:**
- The Liquid key is in the private secrets file, and `pnpm eval:triage` passed locally for each
  language to enable, with its output recorded in the contract. Done 31 October 2026: English,
  Hindi and Malayalam passed.
- Liquid's console and terms are checked for training and retention controls, as the privacy
  policy promises.

**Release.** With approval, deploy the release as usual (backend first, then push main for the
privacy text), add the settings to `/etc/finboy/production.env`, then restart `finboy.service` only:

```
LIQUID_API_KEY=<from the private secrets file>
LIQUID_DECISION_MODEL=d1-ultra
TRIAGE_ENABLED=true
TRIAGE_LANGUAGES=["en","hi","ml"]
```

**Check:** signed in, `/api/v1/readiness` reports `triage_configuration` as `configured`. The
service log shows `triage.sorted` with outcome `sorted` and `triage.answered` with outcomes `fast`
and `model`; `whatsapp.processed` gives reply times to compare with the days before.

**Rollback:** set `TRIAGE_ENABLED=false` and restart.

**Acceptance:** real phone messages, questions and a stray photo in each enabled language, recorded
separately from these checks.

## AI providers

`ENTRY_PARSER_PROVIDER=deepseek` selects DeepSeek’s hosted `deepseek-flash` for
WhatsApp diary parsing and the web Quick Add preview. Set `DEEPSEEK_API_KEY` in the
backend environment file. Manual entry saves directly, and speech transcription
uses its own provider settings. The default parser is `openai`.

The same key supports `ASSISTANT_PROVIDER=deepseek` for question interpretation, summaries
and coach wording, `ADVISOR_ANSWER_PROVIDER=deepseek` for Ask with ledger tools,
`EMAIL_EXTRACTION_PROVIDER=deepseek` for minimized email text, and
`SCREENSHOT_PROVIDER=deepseek` for payment and bill images. Enable each after its
synthetic checks and publication of the privacy notice. DeepSeek caches request context
on disk. Each setting defaults to `openai` and can be reverted independently with a
restart of `finboy.service`. Transcription and embeddings use their own settings.

## Statement import release procedure

`feat/finboy-statement-import` ([contract](statement-round/contract.md)) adds migration
`0012_statement_imports` and the `pypdfium2` wheel. With `STATEMENT_IMPORT_ENABLED` unset,
production behaves as before: Sources shows no statement card, `POST /imports/gpay` answers 404
`statement_import_off` before reading a body, and WhatsApp documents are ignored. Two things change
regardless: Reports' period control offers Last 3, 6 and 12 months with the four payee sections,
and the records search ignores spaces.

**Before release:** `pnpm eval:gpay <statement.pdf>` passes on the server's build with a real
statement kept outside the repository (and deleted after). Done locally 31 October 2026 on the
human's statement: every row read, both totals matching, under half a second.

**Release.** With approval, deploy as usual (backend first, `alembic upgrade head` for `0012`, then
push main for the web), add the setting to `/etc/finboy/production.env` and restart
`finboy.service` only:

```
STATEMENT_IMPORT_ENABLED=true
```

**Check:** signed in, the session reports `statement_import: true` and Sources shows **Import a
Google Pay statement**. The audit log shows `import.completed` (or `import.failed`) with mode
`gpay_statement`; nothing about the statement's contents is logged.

**Rollback:** set `STATEMENT_IMPORT_ENABLED=false` and restart. Imported records stay, and a
household can still remove an import from its page in Sources (the operator does it for pilot
households). Migration `0012` is additive; its downgrade refuses while statement imports exist.

**Acceptance:** a household imports its own statement on the web and on WhatsApp, recorded
separately from these checks.

## Razorpay subscription release

FinBoy Premium renews through Razorpay at ₹99/month. The [current billing contract](subscription-round/razorpay.md)
covers checkout, trial scheduling, receipts and cancellation.

1. Confirm both main refs, API and web revisions, and a private database backup. Check for
   unresolved legacy payments or mandates before switching off their provider. Deploy the matched
   backend and web release with billing off, applying migration `0025_razorpay` and verifying
   schema drift using the normal Voxpay release procedures.
2. Set `RAZORPAY_MODE=live`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`,
   `RAZORPAY_PLAN_ID=plan_U5t3x6nyTUx2q0`, `RAZORPAY_ACCOUNT_ID`, and a distinct
   `RAZORPAY_WEBHOOK_SECRET` in the private backend environment. Remove obsolete PayU settings
   and FinBoy-only PayU webhook destinations. Keep payment secrets out of the web build.
3. Run `python -m finboy.services.billing.cli check-provider` to verify ₹99 INR monthly
   pricing. Confirm the checkout displays UPI AutoPay and eligible cards and the customer
   pays ₹99. In Razorpay Subscriptions settings, leave UPI and cards enabled and turn off eMandate.
   In Live Webhooks, add `https://finboy.io/api/v1/razorpay/webhook` with the dedicated secret
   and the ten subscription events listed in the contract. Verify unsigned requests fail and
   ordinary finance endpoints still require a session.
4. Start the reconciler with `finboy-billing.timer`. Set `BILLING_LAUNCH_DATE` to the
   actual IST launch date, `BILLING_ENABLED=true` and `BILLING_CHECKOUT_ENABLED=true`.
   Restart only FinBoy's API process. Verify the branded live checkout, signed deliveries, and
   the first actual ₹99 capture separately from Test-mode results.
5. To pause enrollment, set `BILLING_CHECKOUT_ENABLED=false`. Keep Razorpay credentials, the
   webhook and reconciler available so existing mandates can settle and be cancelled. After any
   Razorpay mandates exist, use a compatible Razorpay release for rollback.

## Admin release procedure

`feat/finboy-admin` ([contract](admin-round/contract.md)) adds the admin panel at
`https://finboy.io/admin` and migration `0014_admin` (admin accounts, admin sessions, the admin
audit log and `users.suspended_at`). Nothing changes for households until an admin acts: no
admin account exists after the migration, so every admin route answers 401.

**Release.** Backend first, as in [Releases and recovery](#releases-and-recovery): validated
backup, no import running, `alembic upgrade head` for `0014`, `alembic check`, switch `current`,
restart `finboy.service` only. Then nginx, then the web:
- `finboy.io` (`deploy/nginx-finboy-web.conf`): the `finboy_admin_login` zone and the
  `location = /api/v1/admin/login` block (10 requests a minute per address, burst 5, 8 KB).
- `finboy-api.antlegs.in` (`deploy/nginx-finboy.conf`, kept for the Gmail and Meta callbacks):
  `location ^~ /api/v1/admin/ { return 404; }`.
- `nginx -t`, then reload. Other host applications are untouched.
- Push `main`; CI releases the web once the API digest matches.

Nothing goes into `/etc/finboy/production.env`; `ADMIN_SESSION_HOURS` (default 8) is optional.

**The first admin (the human, in their own terminal on voxpay).** Nobody else types or receives
a production admin password:

```
systemd-run --quiet --pty --wait --collect -p User=finboy -p Group=finboy \
  -p EnvironmentFile=/etc/finboy/production.env -p WorkingDirectory=/opt/finboy/current \
  /opt/finboy/current/.venv/bin/python -m finboy.services.admin.cli create --email <you>
```

It asks for the password twice without echo (12-256 characters, not the email). The same CLI
lists admins, disables or re-enables one, and resets a forgotten or locked password (which also
ends that admin's sessions). Further admins can be added from the panel's Admins page; they get a
temporary password shown once and must change it at first sign-in.

**Check:**
- `/admin` redirects to `/admin/login`; the page is `noindex`, framed nowhere
  (`X-Frame-Options: DENY`) and `no-store`; `robots.txt` disallows `/admin`;
- `/api/v1/admin/overview` answers 401 `admin_required` without a session, also with a household
  cookie; `https://finboy-api.antlegs.in/api/v1/admin/session` answers 404;
- a burst of wrong admin sign-ins ends in 429 from nginx;
- the human signs in, and their sign-in is the first entry on the Audit log page.

**Rollback:** switch `current` back and restart `finboy.service`; the older API ignores the new
tables. Migration `0014` is additive and its downgrade refuses while any admin account or
suspended household remains, so the audit trail and a suspension never vanish silently.

## Advisor release procedure

`feat/finboy-advisor` ([contract](advisor-round/contract.md)) adds migration `0015_advisor` and no
dependency. With `ADVISOR_ENABLED` unset, production behaves as before: Ask stays Premium and keeps
nothing, WhatsApp questions use the earlier path, and no Memory page shows. Three things change
regardless: an explicit pick of shares or stocks (plural too) is declined by the rules, readiness
and the admin panel report `advisor`, and the public Free plan lists asking and memory. So release
the web only together with `ADVISOR_ENABLED=true`.

**Before release:**
- `pnpm eval:advisor` passes live (three runs) with the production model on the development
  machine, with its output recorded in the contract.
- The human approves the release, and the Hindi and Malayalam copy has had a native read.

**Release.** Backend first (validated backup, `alembic upgrade head` for `0015`, drift check),
then add to `/etc/finboy/production.env` and restart `finboy.service` only, then push main:

```
ADVISOR_ENABLED=true
```

`OPENAI_ADVISOR_MODEL` stays unset (the assistant model answers) unless another model passes a
live capability check and the gate.

**Check:** signed in, `/api/v1/readiness` reports `advisor_configuration` as `configured`; the
session reports `advisor: true`; the account menu shows Memory. The log shows `advisor.answered`
with outcomes `answered`, `repaired` or `fallback` and its latency; nothing about questions,
answers or figures is logged.

**Rollback:** set `ADVISOR_ENABLED=false` and restart, then release the previous web. Chats and
memories stay (export and erasure include them); migration `0015` refuses to downgrade while any
remain.

**Acceptance:** real questions, a follow-up, a remembered fact recalled in a later chat, and
"forget everything" on the web and on WhatsApp in each language, recorded separately from these
checks.

### Advisor phase 2: guides, recall, diary memory and live steps

Phase 2 is on the same branch ([contract](advisor-round/contract.md#phase-2-money-guides-deeper-recall-diary-memory-and-live-steps)).
It adds migration `0016_knowledge` and no dependency. It needs no pgvector or other extension:
embeddings are plain `real[]` columns.

**What changes with `ADVISOR_ENABLED=true` alone:**
- The web asks through `POST /api/v1/assistant/ask/stream` and shows each step. The API's nginx
  snippet already has `proxy_buffering off` and a 120-second read timeout.
- The advisor can work out planning figures and search earlier chats.
- With more than 40 memories, it recalls the relevant ones.
- WhatsApp diary messages can teach lasting facts.

The guides stay off until `KNOWLEDGE_ENABLED=true`. Search by meaning stays off until
`OPENAI_EMBEDDING_MODEL` is set.

**Before the guides are switched on:**
- A person has reviewed every guide that will be served against its official sources and filled
  `reviewed_on`, with a native read of the Hindi and Malayalam titles and terms.
- Production serves only reviewed guides. Readiness reports `knowledge_configuration: missing`
  while none is reviewed.

**Before embeddings are switched on:**
- A live capability check of the model at `ADVISOR_EMBEDDING_DIMENSIONS` (256) has passed.
- Then, on the server, run `pnpm knowledge:index` with the production environment. It prints only
  the guide counts.

**Release:**
1. Apply `alembic upgrade head` for `0016` with the backend release (a validated backup first, then
   a drift check).
2. Add the settings that have passed their checks to `/etc/finboy/production.env`.
3. Restart `finboy.service` only.

```
KNOWLEDGE_ENABLED=true
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

**Check:**
- Signed in, readiness reports `knowledge_configuration: configured` and the expected
  `knowledge_search`.
- An Ask about a scheme shows its guide chip, linking to the official site.
- `curl -N` on the stream (with a household cookie) shows `progress` lines arriving before the
  `answer`.
- Logs carry `advisor.answered` and `advisor.embedding` with outcomes and counts only.

**Rollback:**
- `KNOWLEDGE_ENABLED=false` hides the guides.
- Unsetting `OPENAI_EMBEDDING_MODEL` returns to keyword search.
- Migration `0016` can be downgraded at any time: everything it adds can be recomputed.

### Advisor phase 3: the proactive coach

Phase 3 is on the same branch ([contract](advisor-round/contract.md#phase-3-the-proactive-coach)).
It adds migration `0017_coach` (additive) and no dependency. With `COACH_ENABLED` unset, nothing
changes: no "For you" card, no "Coach me" button, "coach on" is an ordinary message and the timer
job prints `Nudges: off`.

**Before release:**
- `pnpm eval:advisor --runs 3` passes live, including the coach's wording gate (at least 90% of
  nudges in the advisor's words).
- A native read of the Hindi and Malayalam coach copy and template bodies.
- The human approves the release. The coach needs `ADVISOR_ENABLED=true`.

**The template (optional at first):** submit `finboy_coach_update` to Meta in the same WhatsApp
Business Account as the check-in. Use category Utility, no buttons, one body parameter (`{{1}}`,
the code-written nudge line), in English, Hindi and Malayalam, with the bodies in the
[contract](advisor-round/contract.md#the-template-finboy_coach_update-category-utility-no-buttons-one-body-parameter).
Until Meta approves it, leave `WHATSAPP_COACH_TEMPLATE` unset. Readiness then reports
`coach_configuration: window_only`, and nudges reach only households that wrote to FinBoy in the
last day.

**Release:**
1. Backend first: a validated backup, `alembic upgrade head` for `0017`, then a drift check.
2. Add to `/etc/finboy/production.env`, then restart `finboy.service` only:

   ```
   COACH_ENABLED=true
   ```

3. Install and enable the timer: copy `deploy/finboy-coach.service` and `.timer` to
   `/etc/systemd/system/`, then `systemctl daemon-reload` and `systemctl enable --now
   finboy-coach.timer`. It runs hourly 09:00–19:00 IST; the job sends only 08:00–20:00 IST.
4. After Meta approves the template: add `WHATSAPP_COACH_TEMPLATE=finboy_coach_update` and restart
   `finboy.service` only.
5. Push main for the web: Home's "For you" shows only when the session reports `coach: true`.

**Check:**
- Readiness reports `coach_configuration` as `window_only` or `configured`; the session reports
  `coach: true`; the admin panel shows "Coach nudges".
- On the owner's phone: "this week" shows "🔔 Coach me"; tap it; the next timer run sends one nudge
  at most (`python -m finboy.services.pilot.cli coach` prints `Nudges: sent …, quiet …`).
- "coach off" stops them; STOP stops everything.
- Logs carry `advisor.nudge` with the kind, the outcome, who wrote it and the latency, and never
  its words or figures.

**Rollback:** set `COACH_ENABLED=false` and restart. The timer may stay installed (it prints
`Nudges: off`), or disable it with `systemctl disable --now finboy-coach.timer`. Opt-ins and sent
nudges stay. Migration `0017` can be downgraded; it drops the opt-ins and claim rows, while the
nudges' words stay in the chats.

**Acceptance:** a real nudge received on a phone inside the window and, after approval, by
template, each with a reply that continues it, recorded separately from these checks.

## Names and web search release

`feat/finboy-names-web-search` ([contract](names-search-round/contract.md)) adds migration
`0019_names` and no dependency. Released without the flag, it changes three things: self-serve
households are asked their name once on the web, the admin panel shows names, phone numbers and
emails, and the privacy policy says so. Web search stays off until `ADVISOR_WEB_SEARCH_ENABLED=true`.

**Release:**
1. Backend first: a validated backup, `alembic upgrade head` for `0019`, then a drift check. The
   migration is additive and reversible; its downgrade puts back the "Household" placeholder.
2. Push main for the web: the name step and the new privacy policy go live together.
3. For web search, after a live check with the production advisor model and a live
   `pnpm eval:advisor`, add to `/etc/finboy/production.env` and restart `finboy.service` only:

   ```
   ADVISOR_WEB_SEARCH_ENABLED=true
   ```

**Check:** the admin System page shows "Web search: Configured"; a question like "can I afford a
Honda Activa?" shows "Searching the web…" and an answer with "From the web" links. The log shows
`advisor.answered` with `search_web` among its tools, never the question or what was found.

**Rollback:** set `ADVISOR_WEB_SEARCH_ENABLED=false` and restart; Ask asks for prices and rates
again. Names stay; migration `0019` can be downgraded.

## Conversation log release

`feat/finboy-conversation-log` ([contract](conversation-round/contract.md)) adds migration
`0020_conversations` and the `boto3` dependency. Released with the flag off, nothing changes for
households. The admin household panel gains a "Messages" part, and the privacy notice says what is
kept for households that agree.

**Release** (with the human's approval at the time):
1. Backend first:
   - a validated backup, `alembic upgrade head` for `0020`, then a drift check;
   - `df -h /var/lib/finboy` for free disk. Files go to R2, but backups still grow with text.
2. Push main for the web. The privacy policy, Privacy & data, the landing and the admin Messages
   page go live together.
3. When the human turns the log on:
   - add the R2 values to `/etc/finboy/production.env` over SSH stdin, never echoed or typed into
     chat;
   - check egress to `<account>.r2.cloudflarestorage.com`;
   - restart `finboy.service` only.

   ```
   CONVERSATION_LOG_ENABLED=true
   R2_ACCOUNT_ID=<from the marketing app's private grant>
   R2_ACCESS_KEY_ID=<from the marketing app's private grant>
   R2_SECRET_ACCESS_KEY=<from the marketing app's private grant>
   R2_BUCKET=finboy-growth-media
   ```

   `R2_PREFIX` stays unset, so production writes under `finboy-conversations/`.

**Check:**
- The admin System page shows "Message log: On" and "Voice notes and photos (R2): Configured".
- A household's next voice note shows under Messages with a playable recording and what was
  heard. The first message did not ask them to agree again.
- The audit log shows "Read a household's messages" and "Opened a voice note or photo".
- Logs show `conversation.log_failed` (stage only) if anything fails, never words or file names.

**Rollback:** set `CONVERSATION_LOG_ENABLED=false` and restart. Recording stops. Kept messages
stay until cleared. Keep the R2 values while any
file remains: erasure deletes the files before their rows and answers `try_later` without them.
Migration `0020` downgrades only once no messages remain.

## Feedback release

`feat/finboy-feedback` ([contract](feedback-round/contract.md)) adds migration `0022_feedback`,
the household `/feedback` page, the admin Feedback page and the owner's email. There is no flag:
the page is live once the web is pushed. Screenshots need the R2 values already in production for
the conversation log; without them the page hides the screenshot picker.

**Release** (with the human's approval at the time):
1. Backend first:
   - a validated backup, `alembic upgrade head` for `0022`, then a drift check;
   - switch and check health.
2. Push main for the web. The menu item, the page, the admin page and the privacy policy go live
   together.
3. Add the owner's address after the human confirms it. Send it over SSH stdin, never echoed,
   typed into chat or committed, then restart `finboy.service` only:

   ```
   FEEDBACK_EMAIL=<the owner's address, confirmed at release time>
   ```

   `RESEND_API_KEY` must already be set; without it, reports still reach the admin page.

**Check:**
- From the owner's household, send a Problem with a screenshot. The page shows it as New.
- The admin overview counts it under Feedback. Opening it shows the words and the screenshot.
- Set it to Done; the household page shows Done.
- The audit log shows "Read a household's feedback", "Opened a feedback screenshot" and
  "Changed a feedback status".
- The email arrived, with a link and no words.
- Logs show only `feedback.screenshot_failed` or `feedback.notify_failed` with a report ID if
  anything fails.

**Rollback:** redeploy the previous web and backend releases. Migration `0022` downgrades only
once no feedback rows remain. Keep the R2 values while any screenshot remains: erasure deletes the
files before their rows and answers `try_later` without them.

## Ad journey release

`feat/finboy-ad-journey` ([contract](ad-journey-round/contract.md)) adds:
- migration `0023_signup_visits`;
- the public `/api/v1/visits` routes;
- the Malayalam page `/ml`;
- the new welcome copy;
- the admin "Where sign-ups came from" table.

There is no flag: visits are recorded once the web is pushed.

**Release** (with the human's approval at the time):
1. Backend first:
   - a validated backup, `alembic upgrade head` for `0023`, then a drift check;
   - switch and check health.
   The new welcome and the ref handling go live here. An old page's "Hi FinBoy" link still works.
   Before the switch, run `pnpm eval:diary` with production's DeepSeek entry parser: the local run used
   OpenAI only (64/65, 0 wrong; the miss was "ചായ ഇരുപത്" written without "രൂപ").
2. The web workflow sets `FINBOY_WHATSAPP_NUMBER` to `916282392247` when it builds `/ml`. Digits
   only, the same as the API's `WHATSAPP_PUBLIC_NUMBER`, and not a secret. Push main. "FinBoy fast
   deploy" builds the page with it and deploys the standalone web to voxpay.
3. Give the next ad
   `https://finboy.io/ml?utm_source=instagram&utm_medium=paid_social&utm_campaign=<yyyy-mm>-<name>&utm_content=<creative>`.
   The Instagram bio link can point at `https://finboy.io/ml` too; Instagram adds its own `ig` tags.

**Check:**
- Open the tagged `/ml` link inside Instagram, on Android and on iPhone. The Malayalam screen shows
  at once, and the button opens FinBoy's chat with "നമസ്കാരം FinBoy (ref …)" typed in.
- From a number that isn't a household yet, send it, then "ചായ 20". The welcome is Malayalam, and the
  saved card ends with the first-entry line.
- Admin Sign-ups shows the visit under its campaign, with times. Erase the test household after.

**Rollback:** redeploy the previous release. The `signup_visits` table can stay. Migration `0023`
downgrades by dropping it, since visits are anonymous counts.


## Advisor edits release

`feat/finboy-advisor-edits` ([contract](advisor-edits-round/contract.md)) adds:
- migration `0024_record_changes` (`record_change_sets`, `whatsapp_prompts.change_set_id`, two card
  purposes, `merchant_categories.display_name` with `category` now optional);
- the read tools `other_payees` and `spending_review`, and paging in `find_payments`;
- `propose_changes` and Apply behind `ADVISOR_EDITS_ENABLED` (default false);
- `POST /api/v1/assistant/changes/{id}/apply|undo|dismiss`, the web Ask card and the WhatsApp card;
- remembered payee names in diary saves, statement imports and quick add.

**Release** (with the human's approval at the time):
1. Backend first: a validated backup, `alembic upgrade head` for `0024`, a drift check, switch and
   health. The read tools go live with it; proposals stay off.
2. Push main. "FinBoy fast deploy" builds and deploys the web, with the card and the privacy line.
3. Run `pnpm eval:advisor` with production's answer provider on the server (the local run used
   OpenAI). When it passes, set `ADVISOR_EDITS_ENABLED=true` in `/etc/finboy/production.env` and
   restart `finboy.service`.

**Check** on the owner's household, web and WhatsApp: "categorise my Other payments" shows the card;
Apply moves them on Transactions and Reports; Undo puts them back; reopening the chat keeps the
state.

**Rollback:** set `ADVISOR_EDITS_ENABLED=false` (Apply stops; Undo and Not now still work), or
redeploy the previous release. Migration `0024` downgrades only when no change sets or remembered
names remain.

## Evening check-in release

`feat/finboy-evening-checkin` ([contract](evening-round/contract.md)) adds:
- migration `0026_evening_checkin`: two binding columns, two prompt purposes, the delivery kind
  `offer` and `whatsapp_evening_sends`;
- the one-time offer, the "evening on/off" commands and the check-in's buttons;
- `pilot.cli evening` with `deploy/finboy-evening.{service,timer}`, behind `EVENING_CHECKIN_ENABLED`
  (default false).

**Release** (with the human's approval at the time):
1. Backend: a validated backup, `alembic upgrade head` for `0026`, a drift check, switch and
   health. Nothing is offered or sent while the flag is off.
2. Set `WHATSAPP_EVENING_TEMPLATE=finboy_evening_checkin` in `/etc/finboy/production.env`, and
   `WHATSAPP_WEEKLY_TEMPLATE=finboy_weekly_summary` unless Sunday should keep the usual check-in.
   Then set `EVENING_CHECKIN_ENABLED=true` and restart `finboy.service` only.
3. Install the timer: copy both units to `/etc/systemd/system/`, run `systemctl daemon-reload`, then
   `systemctl enable --now finboy-evening.timer`.

**Check:**
- on a diary household you control (the owner's, with its pilot flag set), save an entry: the
  offer card follows the saved card; Yes switches the check-in on;
- `python -m finboy.services.pilot.cli evening` (under the production env) prints counts only;
- after the first evening, `whatsapp_evening_sends` holds one row per number at most, and the admin
  Messages page shows the sends.

**Rollback:**
- `EVENING_CHECKIN_ENABLED=false` stops offers and sends at once; `systemctl disable --now
  finboy-evening.timer` stops the job.
- Migration `0026` downgrades by removing pending evening cards and offer deliveries.

## Own categories release

`feat/finboy-own-categories` ([contract](personal-categories/contract.md)) adds:
- migration `0029_personal_categories`: the `personal_categories` table, a nullable
  `personal_category_id` on transactions and payee memory, and two card purposes;
- the personal categories API, names on web records and the "Your categories" page;
- own names in WhatsApp's category list, behind `PERSONAL_CATEGORIES_ENABLED` (default false).

**Release** (with the human's approval at the time):
1. Backend first: a validated backup, `alembic upgrade head` for `0029`, a drift check, switch and
   health. While the flag is off, WhatsApp is unchanged and the web hides the page.
2. Push main. Web paths changed, so "FinBoy fast deploy" builds the web once the API digest gate
   sees production's API.
3. After a native read of the Hindi and Malayalam lines, set `PERSONAL_CATEGORIES_ENABLED=true` in
   `/etc/finboy/production.env` and restart `finboy.service` only.

**Check** on a household you control (the owner's):
- open Category on a saved entry and type "kuri": the reply says "counted under … for now" and the
  group card follows; choose Savings;
- "kuri 500" saves as kuri;
- the web shows "kuri (Investments)" on the record, and "Your categories" renames it.

**Rollback:**
- `PERSONAL_CATEGORIES_ENABLED=false` stops new names and hides the page at once. Records keep
  their names and groups.
- Migration `0029` downgrades by removing open group and remove cards and every name. Records and
  payees keep their main category.

## Next-ad round release

`feat/finboy-next-ad` ([contract](next-ad-round/contract.md)) holds own categories (see "Own
categories release") and adds:
- the cash-in-hand reply, the named amount question and reply times by part;
- `GET /api/v1/exports`, Download on Transactions and "excel" on WhatsApp, with the new dependency
  XlsxWriter;
- `finboy-logs`, a daily 90-day copy of FinBoy's log events.

**Release** (with the human's approval at the time):
1. Backend first: stage the release and run `python -m finboy.services.whatsapp.evaluate` with
   production's own reader (0 wrong). Then a validated backup, `alembic upgrade head` for `0029`, a
   drift check, switch and health.
2. Push main to both repositories. Web paths changed, so "FinBoy fast deploy" builds the website.
3. Logs: `install -m 755 deploy/finboy-logs.sh /usr/local/sbin/finboy-logs`, copy
   `deploy/finboy-logs.{service,timer}` to `/etc/systemd/system/`, run `systemctl daemon-reload`,
   `systemctl enable --now finboy-logs.timer`, then `systemctl start finboy-logs.service` once.
4. Malayalam voice: the three lines in [voice](voice.md#sarvam-ai-malayalam-voice-round-28-october-2026).

**Check**, from a household you control:
- "excel" brings the file, and it opens;
- "I have 500 in hand" saves nothing;
- a Malayalam voice note gets a written and a spoken reply;
- `/var/log/finboy` holds a file for each of the last 6 days, with mode 600.

**Rollback:**
- Switch back to the previous release. Migration `0029` can stay: the older code ignores its table
  and columns.
- `systemctl disable --now finboy-logs.timer` stops the copies. Removing the three voice lines makes
  Malayalam replies written only.

## Day-two round release

`feat/finboy-day-two` ([contract](day-two-round/contract.md)) is built on `feat/finboy-next-ad`, so it
goes out with or after "Next-ad round release". It adds:
- a new first day on WhatsApp, with the trial card after the third entry and five free entries;
- one message on a new household's first evening, behind `EVENING_FIRST_ENABLED` (default false);
- "list" and "clear today" in the chat, short fixed replies, and a Growth tile for second entries;
- migration `0030_first_evening`: one more kind in `whatsapp_evening_sends` and two more card
  purposes.

**Release** (with the human's approval at the time):
1. Backend first, as in "Next-ad round release" step 1, with `0029` and `0030`. Run the diary eval with
   production's own reader (0 wrong). The new first day starts with the switch; nothing is sent
   unasked yet.
2. Push main to both repositories, which builds the website. The Growth page needs the new API.
3. First evening: set `EVENING_FIRST_ENABLED=true` in `/etc/finboy/production.env` and restart
   `finboy.service` only. Copy `deploy/finboy-evening.timer` to `/etc/systemd/system/` and run
   `systemctl daemon-reload`, then `systemctl restart finboy-evening.timer`: it gains a 19:00 IST run.
   `systemctl list-timers finboy-evening.timer` shows the next one.

**Check:**
- a new household you control: hi, one entry (Add one more, no trial card), a second, and a third
  (Start My Free Trial);
- "list", "clear today" and Put them back on that household;
- after the first evening, `whatsapp_evening_sends` holds at most one row of kind `first` per number.

**Rollback:**
- `EVENING_FIRST_ENABLED=false` stops the first-evening message at once.
- `WHATSAPP_TRIAL_CARD_AFTER=1` and `WHATSAPP_TRIAL_FREE_ENTRIES=2` restore the earlier trial timing.
- To go back to the previous release, downgrade `0030` first: it removes `first` rows and the new
  cards. Or leave it: the older code only reads kinds and purposes it knows.

## WhatsApp token

FinBoy sends nothing on WhatsApp without a valid Meta token. The one installed on 24 December 2026 is a
personal, 60-day token and **expires on 21 February 2027**. The watch job emails 14 and 3 days before,
and admin System shows the date.

1. **Make a token.** A system user's lasts longest and isn't tied to a person's login: Meta Business
   settings > System users > Add, then assign the app (Manage app) and the WhatsApp account (Manage
   WhatsApp Business accounts). Generate a token with `whatsapp_business_messaging` and
   `whatsapp_business_management`.
2. **Install it**, from the repository on your computer:

   ```bash
   ssh -t voxpay "$(cat deploy/renew-whatsapp-token.sh)"
   ```

   Paste the token at the hidden prompt. The script checks with Meta that it belongs to this app, has
   both permissions and reaches the number. Only then does it change that one line and restart
   `finboy.service`. A token that ends within 50 days is first exchanged for a 60-day one.
3. **Send FinBoy a message.** The warning ends when a reply gets through.

## Backups outside the server

Once, on the owner's computer:

```bash
sh deploy/make-backup-key.sh
```

It asks for a passphrase, keeps the private key in `~/.config/finboy/backup-key.pem` and gives the server
only the public half. **Keep that file and the passphrase in a password manager.** Without both, no copy
can be opened. From the next nightly backup on, a copy goes to `finboy-backups/` in the private R2 bucket.

To check that the newest copy opens and is complete:

```bash
sh deploy/open-backup.sh
```

**To rebuild FinBoy on a new server:**
1. In the Cloudflare dashboard, download the newest file in `finboy-backups/`.
2. Open it into an encrypted disk, never a shared folder:
   `openssl cms -decrypt -inform DER -binary -inkey backup-key.pem -in COPY.cms | tar -xf -`.
   It holds `finboy.dump` and `production.env`.
3. Set the server up as in "Access and network" and "Releases and recovery". Put `production.env` in
   `/etc/finboy/` with mode 600, and create the `finboy_prod` database and its role.
4. As postgres: `pg_restore --no-owner --role=finboy_prod --dbname=finboy_prod finboy.dump`, into the empty
   database.
5. Release the commit that was live, then run `alembic current` and `alembic check`.
6. Point the DNS records at the new server, install the timers in `deploy/`, and send FinBoy a message.
7. Delete the opened files.

## Safety-net round release

`feat/finboy-safety-net` ([contract](safety-net-round/contract.md)) adds the watch job, the Health card on
admin System, the outside check, the encrypted backup copy and stopping AutoPay in WhatsApp. Migration
`0031_watch` adds one table and one card purpose.

**Release** (with the human's approval at the time):
1. Backend first: stage the release, run `python -m finboy.services.whatsapp.evaluate` with production's own
   reader (0 wrong), take a validated backup, run `alembic upgrade head`, check for drift, switch and check
   health.
2. Push main to both repositories, which builds the website and starts the outside check.
3. **Settings**, then restart `finboy.service`:
   - `WARNING_EMAIL` and `FEEDBACK_EMAIL`, the same address, never written in the repository;
   - `MALAYALAM_TTS_PROVIDER=sarvam`, `SARVAM_TTS_MODEL=bulbul:v3`, `SARVAM_TTS_SPEAKER_ML=kavitha`;
   - `PERSONAL_CATEGORIES_ENABLED=true`, only once the Hindi and Malayalam lines have had a native read
     ("Own categories release").
4. **Watch job:** copy `deploy/finboy-watch.{service,timer}` to `/etc/systemd/system/`, run
   `systemctl daemon-reload`, then `systemctl enable --now finboy-watch.timer`.
5. **Backup:** `install -m 755 deploy/finboy-backup.sh /usr/local/sbin/finboy-backup` and copy
   `deploy/finboy-backup.service`. The owner makes the key, then `systemctl start finboy-backup.service`
   sends the first copy and the owner opens it.
6. **Restore test, once:** restore that night's dump into a throwaway database on the server, compare each
   table's row count with the live one, and drop it.

**Check:**
- admin System's Health card: every row is Working within ten minutes, and Backup after the first copy;
- "stop autopay" from a household without AutoPay answers that nothing will be charged;
- a Malayalam voice note gets a written and a spoken reply;
- the outside check has run once in GitHub Actions.

**Rollback:**
- `systemctl disable --now finboy-watch.timer` stops the warnings. Removing `/etc/finboy/backup-cert.pem`
  stops the copies.
- Remove the three voice lines for written replies only. `PERSONAL_CATEGORIES_ENABLED=false` hides own
  categories; names already made keep working.
- To go back to the previous release, downgrade `0031` first or leave it: the older code ignores the table
  and doesn't know the new card.

## Trial set-up round release

`feat/finboy-trial-setup` ([contract](trial-setup-round/contract.md)) sits on top of the safety-net round, so one
release carries both. Migration `0032_trial_setup` adds one table, three watch checks and one receipt code.

**Razorpay's email question** is still open. "Collect email from customers" (Accounts & Settings > Checkout
Features) is off, as the owner confirmed on 24 December 2026, but it covers one-time payments only: a subscription's
window asks for an email address anyway ([contract](trial-setup-round/contract.md#finishing-the-set-up-scrum-89)).
To check it, look at the window. The `optional` list in Razorpay's `/v1/preferences` says nothing about it: it is
empty for both.

**Release** (with the human's approval at the time): the steps of "Safety-net round release", with
`alembic upgrade head` taking the schema to `0032_trial_setup`, and in the settings also `SIGNUP_LIMIT=1000`.
`OPENAI_API_KEY`, `OPENAI_ASSISTANT_MODEL` and `OPENAI_TRANSCRIBE_MODEL` must stay set: they are the backup.

**Check:**
- Start My Free Trial from a phone: the number is filled in, Google Pay and PhonePe follow after the email, and
  admin Growth counts the steps under Trial set-up;
- admin System shows Hearing voice notes and Reading entries as Working after the first of each, and the
  places left;
- no `standby.first_failed` in the log beyond a hiccup.

**Rollback:** the previous release ignores the new table, checks and code. `alembic downgrade 0031_watch` drops the
table and turns `speech_unavailable` receipts into `invalid_audio`.

## Home Fund release

`feat/finboy-home-fund` ([contract](home-fund-round/contract.md)) adds migration `0033_home_fund` (four tables and
columns on five others, additions only), the `/api/v1/fund` routes, two Razorpay plans, an hourly job and the web pages.
Three switches, released one at a time:

| Switch | Where | What it does |
| --- | --- | --- |
| `HOME_FUND_ENABLED` | `/etc/finboy/production.env` | People can start and join funds |
| `HOME_FUND_OFFERED` | `/etc/finboy/production.env` | FinBoy mentions it in the chat and its help |
| `FINBOY_HOME_FUND_PAGE` | a variable of the web repository | `/home-fund`, `/ml/home-fund` and the links to them |

**Release with every switch off** (with the human's approval at the time):
1. Backend: a validated backup, `alembic upgrade head` for `0033`, a drift check, switch and health.
2. Push main; "FinBoy fast deploy" builds the web. The privacy policy, terms and refund policy already describe the
   Home Fund, so the rules are public before anyone can use it.

**First switch,** to try it on two phones:
1. Make the live plans with `billing.cli fund-plans --create` under the production settings, add the two lines it prints,
   and check them with `billing.cli fund-plans`.
2. File the three templates in English, Hindi and Malayalam as UTILITY, with the wording in the
   `whatsapp/fund_*.py` files (`joined_notice`, `low_message`, `week_message`), and set
   `WHATSAPP_FUND_JOINED_TEMPLATE`, `WHATSAPP_FUND_LOW_TEMPLATE` and `WHATSAPP_FUND_WEEK_TEMPLATE` once they are
   approved. Until then those messages go only inside the 24-hour window.
3. Set `HOME_FUND_ENABLED=true` and restart `finboy.service` only.
4. Install the job: copy `deploy/finboy-fund.{service,timer}` to `/etc/systemd/system/`, `systemctl daemon-reload`,
   `systemctl enable --now finboy-fund.timer`. The watch job emails the owner if it stops.

**Second switch,** after a native read of the Hindi and Malayalam lines:
1. `HOME_FUND_OFFERED=true` and restart.
2. `gh variable set FINBOY_HOME_FUND_PAGE --body on --repo Sahal-P/ai_boomi_frontend`, then run "FinBoy fast deploy" again.

**Check:** on two phones, start, invite, join, add money, log three entries and keep one private; `/fund` for both; admin
household page, Growth and System (Home Fund messages). The start card opens Razorpay with ₹299 and ₹2,999.

**Rollback:** `HOME_FUND_ENABLED=false` hides everything at once; funds, entries and AutoPay stay, so tell payers or cancel
their AutoPay from the admin panel first. The previous release ignores the new tables. `alembic downgrade 0032_trial_setup`
drops the funds and the money added; every entry stays in the diary of the person who logged it.
