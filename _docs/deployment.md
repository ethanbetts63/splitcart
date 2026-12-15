# Deployment

The backend (Django, `api.splitcart.com.au`) runs on PythonAnywhere; see the
README's Deployment section. The frontend runs on Cloudflare Workers since
2026-12-15; before that it was on Vercel.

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
  same value as the PythonAnywhere web app's. Never put it in `wrangler.jsonc`;
  the dashboard's "update your configuration" note about it is expected, and a
  deploy keeps it. On Cloudflare the visitor's address comes from
  `cf-connecting-ip` (`frontend/src/lib/serverApi.ts`, `visitorAddressFrom`).
- **Domains**: `www.splitcart.com.au` and `splitcart.com.au` are the Worker's
  Custom Domains. The apex goes to `www` by the zone's Redirect Rule "apex to
  www" (307, as Vercel did, query kept); "Always Use HTTPS" sends `http` to
  `https`. `api.splitcart.com.au` is unchanged: a DNS-only CNAME to
  `webapp-2801016.pythonanywhere.com`.
- **DNS** is on Cloudflare (Free plan) since 2026-12-15; the domain is still
  registered at Crazy Domains, with nameservers `gina.ns.cloudflare.com` and
  `hans.ns.cloudflare.com`.
- **Placement**: `aws:us-east-1`, beside PythonAnywhere, since pages and the
  `/api/*` rewrite call Django.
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
then applies again. Retiring Vercel is in `to_do.md`.
