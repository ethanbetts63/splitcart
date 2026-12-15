# To do

Open tasks for this repository. Append any you find; delete one once you know it's done.

## Deploying the session migration (2026-10-13)

`main` was pushed on 2026-10-13, so Vercel may already be building the new
frontend while PythonAnywhere still runs the July backend. Until step 3 is done,
signing in and signing up fail in production: the old API has no `/api/token/`.
In this order, because the frontend speaks only the new protocol:

1. **Python package access on PythonAnywhere.** `requirements.txt` now installs
   `freetheplatform` from its private GitHub repository at `v0.35.0`. The
   console needs the `GH_TOKEN` `insteadOf` entry in `~/.gitconfig` that
   `../freetheplatform/_docs/deployment-standard.md` describes — exactly one —
   unless this account already has it for another site.
2. **`FTP_PROXY_SECRET`.** It exists nowhere yet: generate one value with
   `python -c "import secrets; print(secrets.token_urlsafe(48))"` and put the
   same string in two places — the server's `.env` at the repository root
   (beside `SECRET_KEY`; `settings.py` reads it through `load_dotenv`), and
   Vercel → splitcart project → Settings → Environment Variables, Production,
   as a plain (not `NEXT_PUBLIC_`) variable.
   Without it every request is attributed to Vercel and the cart rates become
   one bucket for everyone.
3. **Backend.** On the server: `git pull`, install `requirements.txt`, run
   `manage.py migrate` (adds the token blacklist and `ftp_auth` tables) and
   `scripts/check-security.sh`, and reload the web app.
4. **Vercel.** Delete `NEXT_PUBLIC_DJANGO_API_URL`; keep `DJANGO_API_URL`
   pointing at `https://api.splitcart.com.au`. Then redeploy the frontend so it
   picks up both variables.
5. **Everyone is signed out once.** The old DRF tokens stop working; signing in
   again is the whole recovery. Carts are untouched.
6. **Optional cleanup.** The `authtoken_token`, `account_*`, `socialaccount_*`
   and `django_site` tables are orphaned and can be dropped once the deploy has
   settled.

## Product pages qualify for search only after a fresh scrape (2026-10-14)

Product pages are indexable when at least two of Aldi, Coles and Woolworths
have a price scraped within the last 14 days (`INDEXABLE_PRICE_MAX_AGE_DAYS` in
`config/settings.py`). On 2026-10-14 production qualifies **none**: it holds no
Coles prices at all, and the newest Woolworths and Aldi prices are from late
June. Nothing needs changing in code — the sitemap and the robots tags follow
the data — but nothing reaches Google until a Coles and Woolworths scrape is
ingested on the server. Scrape Coles and Woolworths together, then check the
count at `https://api.splitcart.com.au/api/products/indexable/`. If scrapes stay
months apart, the window has to grow to match, or every page drops back to
`noindex` two weeks after each one.

## Retire Vercel once the Worker has run a week

The frontend moved to Cloudflare Workers on 2026-12-15
([`deployment.md`](deployment.md)); the Vercel project still builds on every push
as the rollback. Once the Worker has served a week without trouble, and the
owner agrees: delete the Vercel project (and its `FTP_PROXY_SECRET`), then
remove `@vercel/analytics`, `frontend/src/lib/deploy.ts`'s Vercel branch,
`frontend/scripts/vercel-install.sh` and the "Vercel, kept as the rollback"
section of `deployment.md`.

## check:baseline fails on @vercel/analytics

Since freethedesk left Vercel on 2026-12-15, `npm run check:baseline` reports
`@vercel/analytics` as drift (freethedesk has none). Its fix belongs in the
registry's `baseline-drift.mjs` (freethedesk scoped the package to the repos
still on Vercel in its own copy, `27f7fa9`), then a re-sync here.

## The move to the OVH server (prepared on `ovh-prep`, 2026-12-15)

The container, Kamal config and `/api/health/` are on the local branch
`ovh-prep` ([`deployment.md`](deployment.md), "OVH server (Kamal)"); the
checklist is `../ftd-infra/sites/splitcart.md`. Still open:

- Merge `ovh-prep` (the owner's call) and deploy it to PythonAnywhere first: it
  must behave there exactly as today. Bump `requirements.txt` there too
  (gunicorn and whitenoise; WhiteNoise's middleware needs the package).
- At the switch-over, move the Worker's `placement` in
  `frontend/wrangler.jsonc` from `aws:us-east-1` to `aws:ap-southeast-2`
  (beside Sydney), then `npm run deploy`. Not before: until then Django is in
  the US.
- Check from the server that Gmail's SMTP (`smtp.gmail.com:587`) is reachable
  before the switch-over; password resets depend on it.
- The local pipeline's `API_SERVER_URL` stays `https://api.splitcart.com.au`.
  Its calls (the uploads, the translation tables, the exports) reach the new
  server through Cloudflare, so Bot Fight Mode must stay off for the zone.
- `pipeline/tests/command_tests/test_update_command.py::...preserves_files`
  asserts a Windows path (`pipeline\data\archive\...`) and fails on macOS and
  Linux.
- The 20 PuLP tests fail on an Apple Silicon Mac without Rosetta (PuLP's
  bundled CBC is x86-64). The container is amd64 Linux; check a cart optimise
  in the rehearsal.
