import { defineCloudflareConfig } from '@opennextjs/cloudflare';
import r2IncrementalCache from '@opennextjs/cloudflare/overrides/incremental-cache/r2-incremental-cache';
import doQueue from '@opennextjs/cloudflare/overrides/queue/do-queue';

/**
 * The Cloudflare Worker build (../_docs/deployment.md). The catalogue pages revalidate on a timer (ISR,
 * lib/catalogue), so the cache must take writes: R2 holds it, and the Durable Object queue regenerates a stale page in
 * the background, as Vercel did. Nothing calls revalidateTag or revalidatePath, so there is no tag cache.
 */
export default defineCloudflareConfig({ incrementalCache: r2IncrementalCache, queue: doQueue });
