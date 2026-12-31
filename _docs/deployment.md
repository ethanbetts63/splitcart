# Deployment

How every site is deployed, checked, rolled back and logged is in
[`../../freetheplatform/_docs/deployment-standard.md`](../../freetheplatform/_docs/deployment-standard.md).
Values are in `config/deploy.yml` and `frontend/wrangler.jsonc`. Only what is
SplitCart's own is here.

## Frontend

- **Addresses:** `www.splitcart.com.au` and `splitcart.com.au` are the Worker's
  Custom Domains. The apex goes to `www` by the Cloudflare zone's Redirect Rule
  "apex to www" (a 307, query kept), not by code; "Always Use HTTPS" sends `http`
  to `https`.
- **Registrar:** the domain is registered at Crazy Domains; its DNS is on
  Cloudflare.
- **`FTP_PROXY_SECRET`** matters more here than on the other sites: the browser's
  `/api/*` calls carry it too (`frontend/src/proxy.ts`), because the cart and
  optimiser limits are per address. Without it every shopper shares one limit.
  Cloudflare's dashboard suggests adding it to the Wrangler configuration: don't.

## Backend

- **Two volumes hold what the pipeline writes on the server:** `splitcart_inboxes`
  (uploads waiting for `manage.py update`) and `splitcart_tables` (the two
  translation tables `update` writes, linked into `pipeline/data/` by the
  `Dockerfile`). The tracked files under `pipeline/data/` are in the image, so a
  changed seed or archive needs a commit and a deploy.
- **Never run `reset_db --server` in the container.** It starts with `git pull`,
  and the image has no git. Deploy instead, then run its other steps by hand
  (`pipeline/management/commands/reset_db.py`). Which commands belong on the
  server is in [`pipeline.md`](pipeline.md).
