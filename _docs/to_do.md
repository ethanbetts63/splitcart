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

## Finish the move to Cloudflare Workers (started 2026-12-15)

The frontend builds for both hosts (`1679d14a`) and runs on the Worker `splitcart`
at https://splitcart.ethanbetts63.workers.dev, deployed with `cd frontend; npm run deploy`.
`www.splitcart.com.au` is still served by Vercel. Left, in order:

1. **`FTP_PROXY_SECRET`** as a Secret on the Worker (Cloudflare → Workers →
   splitcart → Settings → Variables and Secrets), the same value as Vercel's and
   the server's `.env`. Until then the Worker sends Django no visitor address.
2. **Nameservers.** The zone `splitcart.com.au` is on Cloudflare (Free), pending,
   with the three records Crazy Domains serves copied DNS only: apex A
   `216.198.79.1`, `www` CNAME `b603950c0d3ab8b5.vercel-dns-017.com`, `api` CNAME
   `webapp-2801016.pythonanywhere.com`. At Crazy Domains replace
   `ns1/ns2.crazydomains.com` with `gina.ns.cloudflare.com` and
   `hans.ns.cloudflare.com`. Nothing changes for visitors when it activates.
3. **Cut over** once the zone is active: the Worker's Custom Domains for `www` and
   the apex, the apex-to-www Redirect Rule (Vercel's is a 307), Always Use HTTPS,
   Web Analytics; then a live check, the deployment doc, and `AGENTS.md`'s "the
   frontend to Vercel".

## check:baseline fails on @vercel/analytics

Since freethedesk left Vercel on 2026-12-15, `npm run check:baseline` reports
`@vercel/analytics` as drift (freethedesk has none). Its fix belongs in the
registry's `baseline-drift.mjs` (freethedesk scoped the package to the repos
still on Vercel in its own copy, `27f7fa9`), then a re-sync here.
