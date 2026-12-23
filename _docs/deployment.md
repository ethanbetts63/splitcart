# Deployment

The backend (Django, `api.splitcart.com.au`) runs on the OVH server
`ftd-syd-1` since 2026-12-16, deployed with Kamal behind Cloudflare Tunnel
(below); before that it ran on PythonAnywhere, kept (disabled) as the rollback
until 2026-12-30. The frontend runs on Cloudflare Workers since 2026-12-15;
before that it was on Vercel.

## Frontend (Cloudflare Workers)

The Worker is `splitcart` in Cloudflare account
`29944bbbf55b03e8707b7f95212064f0`, built with the OpenNext adapter
(`@opennextjs/cloudflare`). Pushing to `main` does not put it live; deploy with:

```bash
cd frontend
npm run deploy
```

- **Only `npm run deploy`** (`frontend/scripts/deploy-cloudflare.mjs`), never
  bare `wrangler deploy` or `opennextjs-cloudflare deploy` from a checkout: the
  adapter bundles every `.env*` file it finds into the Worker, so `.env.local`
  would ship. The script refuses unless `HEAD` is `origin/main`, builds a clean
  `git archive` copy with `wrangler.jsonc`'s vars as the build environment,
  writes `next.config.ts`'s headers into the static files' `_headers` (plus a
  year's cache for `/_next/static`), and deploys that. The build installs
  `@freetheplatform/web-security` over SSH, as `npm ci` does locally.
- **Settings** are the `vars` in `frontend/wrangler.jsonc`: `DEPLOY_HOST=cloudflare`
  (which also picks the analytics hosts in the CSP), `DJANGO_API_URL` and
  `NEXT_PUBLIC_SITE_URL`.
- **The one secret**, `FTP_PROXY_SECRET`, is a Secret on the Worker in the
  dashboard only (Workers → splitcart → Settings → Variables and Secrets), the
  same value as the API's (`SPLITCART_FTP_PROXY_SECRET` on the OVH server). Never put it in `wrangler.jsonc`;
  the dashboard's "update your configuration" note about it is expected, and a
  deploy keeps it. On Cloudflare the visitor's address comes from
  `cf-connecting-ip` (`frontend/src/lib/serverApi.ts`, `visitorAddressFrom`).
- **Domains**: `www.splitcart.com.au` and `splitcart.com.au` are the Worker's
  Custom Domains. The apex goes to `www` by the zone's Redirect Rule "apex to
  www" (307, as Vercel did, query kept); "Always Use HTTPS" sends `http` to
  `https`. `api.splitcart.com.au` is the tunnel `ftd-syd-1`'s published
  application (to `http://kamal-proxy:80`) since 2026-12-16; before that a
  DNS-only CNAME to `webapp-2801016.pythonanywhere.com` (the rollback value).
- **DNS** is on Cloudflare (Free plan) since 2026-12-15; the domain is still
  registered at Crazy Domains, with nameservers `gina.ns.cloudflare.com` and
  `hans.ns.cloudflare.com`.
- **Placement**: `aws:ap-southeast-2`, beside the API in Sydney, since pages and
  the `/api/*` rewrite call Django (`aws:us-east-1` while it was on
  PythonAnywhere).
- **ISR**: the cache is the R2 bucket `splitcart-opennext-cache`, filled with
  the prerendered pages on every deploy; the Durable Object queue
  (`DOQueueHandler`) regenerates stale pages in the background.
- **Analytics**: Cloudflare Web Analytics, injected by the zone's automatic
  setup (nothing in the code). Vercel Analytics renders only on Vercel
  (`frontend/src/lib/deploy.ts`).
- **Local preview**: `npm run preview:cloudflare` (port 4895). It bundles
  `.env.local`, so never deploy its output.
- **Roll back** to a previous Worker version: dashboard → Workers → splitcart →
  Deployments, or `npx wrangler rollback`.

### Vercel, kept as the rollback

The Vercel project still builds on every push but no longer serves the site,
and keeps its own `FTP_PROXY_SECRET`. To fall back to it: remove the two Custom
Domains from the Worker (Workers → splitcart → Domains), delete the "apex to
www" Redirect Rule, and add back the two DNS records the move replaced, both DNS
only, TTL Auto: apex A `216.198.79.1` and `www` CNAME
`b603950c0d3ab8b5.vercel-dns-017.com`. Vercel's own apex-to-www redirect (307)
then applies again. Retiring Vercel is a to-do kept by the owner.

## OVH server (Kamal): live since 2026-12-16

The API runs as a container, deployed with Kamal to the shared OVH server
`ftd-syd-1`, behind Cloudflare Tunnel, the way freethedesk moved. Prepared on
2026-12-15, switched over on 2026-12-16. Deploy with `kamal-ftd deploy` (or, on
a slow link, `ftd-infra/bin/server-build` then
`kamal-ftd app boot --version <sha>`). The plan and the rollback steps are in
`../ftd-infra/sites/splitcart.md`; the runbook is
`redesigns/.notes/backend-hosting-runbook.md`, outside this repository.

- **Files**: `Dockerfile` (Python 3.12 slim trixie; freetheplatform through a
  build secret that never reaches a layer), `.dockerignore`,
  `bin/docker-entrypoint` (migrate and `check --deploy --fail-level WARNING`
  before gunicorn), `config/gunicorn_conf.py` (2 workers × 2 threads),
  `config/deploy.yml` and the rehearsal destination
  `config/deploy.rehearsal.yml` (`api-next.splitcart.com.au`), and
  `.kamal/secrets*`, which hold Bitwarden Secrets Manager lookups only
  (`SPLITCART_<NAME>`, `SPLITCART_REHEARSAL_<NAME>`). Run Kamal as `kamal-ftd`.
- **Health**: `/up` (`config.middleware.UpCheckMiddleware`, first in
  `MIDDLEWARE`) is kamal-proxy's check: it answers before the host check and
  the SSL redirect, runs `SELECT 1`, and isn't answered through Cloudflare.
  `/api/health/` is the uptime monitor's: 200 while the database answers, 503
  when it doesn't, never throttled.
- **Visitor address**: `TRUST_CF_CONNECTING_IP=true` (set only in the
  container) turns on `config.middleware.CloudflareClientMiddleware`, which
  makes Cloudflare's `CF-Connecting-IP` the request's address. It runs before
  `ForwardedClientMiddleware`, so the Worker's verified `X-FTP-Client-IP`
  still wins; `check --deploy` warns (`splitcart.W001`/`W002`) if it is
  missing or out of order.
- **Settings from the environment**, with today's values as the defaults:
  `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` and `EMAIL_BACKEND` (the rehearsal
  uses the console backend and has no Gmail password). WhiteNoise serves the
  static files; `LOGGING` sends everything to stderr.
- **Files on the server**: the upload inboxes are the volume
  `splitcart_inboxes` (`/app/pipeline/data/inboxes`); the two translation
  tables `update` writes are links from `pipeline/data/` into the volume
  `splitcart_tables`. The tracked seeds under `pipeline/data/` are in the
  image.
- **Server-side commands** run in the container:
  `kamal-ftd app exec --reuse "python manage.py update --products"`, and so on.
  `reset_db --server` does a `git pull`, which means nothing in a container;
  deploy instead, then run its other steps by hand.
