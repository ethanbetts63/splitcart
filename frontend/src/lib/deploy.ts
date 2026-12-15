/**
 * Which host is serving this deployment, from a setting the host itself carries, never from a request header: a
 * visitor can send any header to either host (a `cf-connecting-ip` to Vercel, say), but cannot set a deployment's
 * environment.
 *
 * Read per call rather than at module load: on the Cloudflare Worker the variables are copied into `process.env` per
 * request, so a value captured while the module first loaded could be read before they are there.
 *
 * Cloudflare: the Worker's `DEPLOY_HOST=cloudflare`, in `wrangler.jsonc` and in the environment of the build
 * `npm run deploy` runs. Vercel leaves it unset.
 */
export function onCloudflare(): boolean {
  return process.env.DEPLOY_HOST === 'cloudflare';
}
