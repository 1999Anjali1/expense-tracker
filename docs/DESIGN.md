# Design decisions

- **Layered backend** (routers → services → models): business logic is testable without HTTP.
- **SQL aggregation** for reports (`GROUP BY`, `SUM`), written to work on SQLite and PostgreSQL.
- **Alembic migrations**, checked in CI so a model change without a migration fails the build.
- **Data is scoped by user** in every query; another user's expense returns 404, not 403.
- **One container** serves Angular and the API: one URL, no CORS in production.
- **Login tokens:** the access token lives 15 minutes and only in memory (never in `localStorage`).
  The refresh token is an httpOnly, Secure, SameSite=Strict cookie limited to `/api/auth`,
  stored in the database only as a SHA-256 hash, and **rotated** on every use. If an old,
  already-rotated token is used again, all of that user's sessions end (theft detection).
  A `token_version` on the user makes "log out everywhere" and a password change cancel
  access tokens immediately.
- **Email:** sent over HTTPS, because Render's free plan blocks the SMTP ports: from the
  owner's Gmail through a small Apps Script ([EMAIL.md](EMAIL.md)), or with Brevo's API. The
  script checks a shared secret and can only send, not read, mail. Limits per user protect the
  daily quota, and the public demo never sends email. Locally (`EMAIL_BACKEND=console`) emails are only printed in the terminal.
  "Forgot password" always gives the same answer, so it never reveals who has an account.
- **Shared household:** a separate shared space, so personal data stays private. The
  balance is "paid − own shares ± payments"; splits are exact to the cent and "who pays whom"
  uses the fewest payments. Invites are single-use, hashed, expire in 7 days and work only for
  the invited email. After login, only in-app return paths are allowed (no open redirect).
- **Two-factor login (TOTP):** scan a QR code with an authenticator app; the secret is stored
  encrypted (Fernet, key derived from `SECRET_KEY`), each 30-second code works only once
  (no replay), and 10 one-time backup codes are stored as keyed hashes. Login becomes two
  steps: the password gives a 5-minute "challenge" token, the code turns it into a session.
  Wrong codes count towards the login lock. The shared demo logins cannot turn on 2FA,
  change the password or be deleted, so nobody can lock them for others.
- **Login protection:** 5 wrong passwords for one email, or 20 from one IP address, within
  15 minutes means waiting (HTTP 429 with `Retry-After`). Unknown emails count the same, so
  nothing is revealed. Failed attempts live in the database (they survive restarts). Behind
  Render's proxy only the last `X-Forwarded-For` entry is trusted (`TRUSTED_PROXY_HOPS=1`),
  because clients can put fake addresses in front of it.
- **Browser tests (end-to-end):** `e2e/` has pytest + Playwright tests that click through the
  real app in Chromium: login, session restore, expenses, budgets, bank import, CSV export,
  currency, and two people sharing a household. They run in CI on every push; a failed test
  keeps a screenshot and a step-by-step trace. Run them locally with `bash e2e/run-local.sh`.
- **Custom categories:** expenses store the category *name* (built-in and custom alike), so
  reports, budgets, search and CSV export work unchanged with "GROUP BY category". Renaming a
  category updates the user's expenses, recurring expenses and budget limit in one
  transaction; deleting one moves its expenses to a category the user picks (default "Other").
  Every write checks that the name is a built-in one or one of *your own* (another user's
  category is refused). Names are unique per user ignoring case, cannot copy a built-in name,
  and cannot contain URL characters (`/ \ ? # %`). Hidden categories are not offered when adding
  expenses but keep their history. Shared household expenses use only the built-in categories.
- **Dark mode:** every colour is a CSS variable in `styles.css`; `data-theme="dark"` on `<html>`
  gives them other values, so no component needs theme code. The choice (system / light /
  dark) is kept per device in localStorage; "system" follows `prefers-color-scheme` live.
  A tiny script in `index.html` sets the theme before Angular starts, so a dark screen never
  flashes white. Charts redraw with readable text and grid colours when the theme changes.
- **Carrying unspent money over:** nothing is stored per month. A budget keeps the month the
  carrying started (`carry_from`) and what was carried into it (`carry_base`); the rest is worked
  out from the expenses, so correcting an old expense corrects the carried money too. A month that
  went over budget carries nothing. A new amount moves the start to the current month, so the past
  is not worked out again with an amount it never had.
- **Arabic / right-to-left:** the English text itself is the translation key
  (`{{ 'Add expense' | t }}`, `i18n.t('Deleted "{name}".', { name })`), and `core/i18n/ar.ts`
  holds the Arabic. A missing text simply stays English, and `scripts/check-translations.mjs`
  (run in CI) fails if any text in the app has no Arabic. Arabic sets `<html dir="rtl" lang="ar">`;
  the styles use logical properties (`margin-inline-start`, `text-align: end`), so the whole layout
  mirrors without separate RTL styles. Dates and months use `Intl` with the `ar-QA` locale but
  normal 0-9 digits. Built-in category names are translated on screen only; the data stays English.
  The main pages (log in, dashboard, expenses, budgets, calendar, settings) are translated; the other
  pages and server messages are still English, and adding them is just more `| t` and lines in `ar.ts`.
- **Offline / installable (PWA):** the Angular service worker (`ngsw-config.json`) keeps the app
  files, so the app opens without network, and saves the answers of the main GET calls
  (network first, the saved copy only when there is no network). Auth calls, receipts, backups and
  the household are never saved. Because the access token lives only in memory and the refresh
  cookie needs the server, the app also keeps the user's profile (email, currency; no token) in
  localStorage: opening offline uses it, and when the network is back `reconnect()` gets a real
  token, or logs out if the session ended meanwhile. Expenses added offline wait in localStorage
  per user and are sent one by one, in order, when the network returns; one the server refuses
  is reported, not retried forever. Logging out removes the profile and empties the saved data,
  so the next person on the device sees nothing. Editing, deleting and receipt photos need the
  network.
- **Tailwind CSS + shared UI components:** Tailwind v4 (built in with PostCSS, no CDN, so it
  works offline) uses the app's colour variables as its theme colours (`bg-surface`, `text-ink`,
  `text-accent`…), so dark mode and Arabic keep working with no extra classes. The reusable pieces
  live in `src/app/shared/ui`: `appButton` and `appIconButton` are put on a real `<button>` (submit,
  disabled, keyboard and screen readers work as usual); the text, select and search fields
  implement `ControlValueAccessor`, so they work with `formControlName` like a normal input, and
  link their label to the input; `app-confirm-dialog` uses the native `<dialog>` (focus trap, Esc)
  instead of the browser's `confirm()`. Icons are Lucide, imported one by one. All of them can be
  seen at `/ui`. The pages move to these components step by step; until then the old CSS sits in
  a lower CSS layer, so Tailwind classes always win over it.
- **Bank SMS -> expenses:** a website cannot read SMS on any phone, so the phone sends them:
  an iPhone Shortcuts automation ("message contains *was used for*" -> Get Contents of URL) or
  Android MacroDroid ("SMS received" -> HTTP request) posts each bank SMS to
  `POST /api/sms/inbox` with a personal key in the `X-SMS-Key` header (only its SHA-256 hash is
  stored; one click unlinks it; it can only add SMS, not read data). `sms_parser.py` is a pure
  function: the CBQ format word for word, plus the usual wording of other banks ("purchase of",
  "debited"…); one-time passwords, declined payments and adverts are ignored. Payments are added
  at once (no approval), refunds become income, ATM withdrawals and unclear ones wait in "Please
  check". Paid abroad: converted like any expense. The same payment is never added twice (a
  fingerprint of card, amount, time and shop). The stored text hides the balance and long
  numbers. The category comes from the shop ("Talabat" -> Food); when the user changes it, the
  app remembers that shop. Every SMS stays in a list (Added / Please check / Ignored / Removed)
  where a wrong or spam one is removed with one click and the reason can be edited. At most 200
  SMS a day per key, so a broken automation cannot flood the account.
- **Full backup:** one versioned JSON file (`"format"`, `"version": 1`) with every table of
  the user, keeping the links (accounts, tags, split receipts, goal contributions). Not in it:
  login data, receipt photos and the household. Restoring needs the password, validates the
  whole file with the same rules as the app (plus "every account and category it uses
  exists"), then replaces the data in ONE transaction: a bad file changes nothing. Ids in the
  file are only labels; new ids are mapped. A round-trip test exports, changes everything,
  restores and checks the app shows exactly what it showed before.
- **Loan planner:** a pure function simulates month by month, in cents: interest is added,
  the monthly payments are made, then the extra money goes to the target loan, the highest
  rate first (avalanche, least interest) or the smallest balance first (snowball, quick wins).
  A paid-off loan's payment rolls over to the next one. It is checked against the textbook
  loan formula, and a payment that does not even cover the interest is flagged as "never".
- **Multi-currency:** `amount` is always stored in the user's own currency, so every report,
  budget and chart keeps working; an expense paid abroad also keeps `original_amount`,
  `original_currency` and `exchange_rate`. The day's rate comes from the free currency-api
  (no key; dated daily files, QAR included) with its documented fallback address, and is saved
  in `exchange_rates`, so a pair is downloaded at most once per day. The user can type their
  bank's rate instead; if no rate can be found, the API says so (503) and the form asks for it.
- **Calendar:** one request per month. Two `GROUP BY` day queries (expenses, income) fill every
  day; a day's colour shows how much was spent compared with the busiest day. A recurring
  expense shows as a 🔔 bill only on days it has not been added yet; once added it is a normal
  expense, so nothing is counted twice. Clicking a day loads its expenses with the existing
  search endpoint. The week starts on Sunday, as in Qatar.
- **Subscription finder:** groups the last 400 days of expenses by description with the
  changing parts removed ("Ooredoo Fiber Nov" = "Ooredoo Fiber Dec"), then keeps groups paid
  at least 3 times, at most once a month, 24-38 days apart (one missed month allowed), with
  amounts within 30% of the usual one, last paid less than 45 days ago, and not already
  recurring or dismissed. Accepting starts the recurring expense at the NEXT payment, so
  nothing is counted twice. Every rule has a unit test, and the finder was checked against
  every day of two years (month ends, February, a leap year).
- **Reading receipts (OCR):** Tesseract runs on our own server (free, and receipts never go
  to another company); e-receipt PDFs are read with pypdf. Simple, tested rules find the fields:
  "Grand total / Amount due" first, then "Total" (not "Subtotal", "Total VAT" or "Total items"),
  else the biggest amount that is not cash or change; the first real date, day first as in
  Qatar; the shop is the first line near the top that is mostly letters. Nothing is saved: the
  form opens filled in, the user checks it, and the photo is attached on save. OCR runs in a
  worker thread, at most 2 at a time (memory on a small server). Locally: `brew install tesseract`
  (without it, the reading tests are skipped and the app says reading is not set up).
- **Receipt photos:** stored in the database (Render's free disk is wiped on every deploy;
  the database is persistent and backed up). The file type is checked from the content, not
  the name. Photos are rotated the right way up, shrunk to 1600 px and saved again as JPEG with
  Pillow, which also removes EXIF metadata such as GPS location. PDFs up to 2 MB are kept as
  they are. Limits: 5 MB per upload, 50 megapixels (against "decompression bombs"), 25 MB per
  user. The bytes column is `deferred`, so listing expenses never loads the files. The file is
  served with `no-store` and `nosniff`, and needs the login token, so the Angular app fetches it
  as a Blob and shows it through a temporary `blob:` URL.
- **Split receipts:** each line of a split receipt is saved as a normal expense with its own
  category, and the lines share a `split_id`. So the dashboard, budgets, reports, search and CSV
  export count every line in the right category with no extra code. Editing replaces all the
  lines in one transaction; deleting removes the whole receipt. The form works in cents, so
  0.1 + 0.2 really adds up to 0.3, and it can only be saved when the lines match the total.
- **Tags:** a many-to-many link (`expense_tags` table) between expenses and the user's
  `tags`. Tags are cleaned the same way on both sides (`" #Trip India "` → `trip-india`),
  unique per user, and a tag exists only while an expense uses it. The tags of a page of
  expenses are loaded with one extra query (`selectin`), not one query per expense. Renaming
  onto an existing tag merges the two without giving any expense the same tag twice.
- **Monitoring and logs:** every request gets an ID (a valid incoming `X-Request-ID` is kept,
  otherwise a new one is made). It is returned in the `X-Request-ID` header and written on
  every log line of that request, together with the user's ID (never the email). One access
  line per request has the method, path, status and time in ms; query strings are never
  logged, because reset and invite links contain tokens. `LOG_FORMAT=json` gives one JSON
  object per line for Render's log search. An unexpected crash returns
  `{"detail": "Something went wrong on our side.", "request_id": ...}` and the app shows
  "Reference: …", so a user's report leads straight to the right log lines. With `SENTRY_DSN`
  set, crashes go to Sentry tagged with the request ID, version (`RENDER_GIT_COMMIT`) and user
  ID; cookies, request bodies, query strings, IP addresses and code variables are not sent.
  `/api/health` says the app is running (and which version); `/api/health/ready` also checks
  the database (503 if it does not answer).
- **Dev proxy:** `ng serve` forwards `/api` to the backend (`proxy.conf.json`), so the app and
  API share one origin in development too, exactly like production.
- **Demo data:** `app/seed.py` makes two demo users with a year of invented spending up to today.
  When the server starts, demo users made before today are deleted and made again, so the
  dashboard is never empty in a new month and visitors do not see each other's changes. Real users
  are never touched, and a copy of the app where nobody ran the script has no demo users. The tests
  check the first day of a year, a leap day and the end of a month.
- **Security headers:** `security_headers.py` adds a Content-Security-Policy and other headers to
  every answer. The one inline script in `index.html` is allowed by its hash, calculated from the
  built file when the server starts. Angular's inlined critical CSS is off, because it needs an
  inline event handler that the policy would have to allow.
- **Unknown emails take as long as wrong passwords:** the password check also runs when no such
  account exists, so the response time does not reveal who has one.
- **Fixed package versions:** `requirements.in` lists what the app uses, and `requirements.txt` is
  generated from it with exact versions, so a build today and a build next month are the same.
