/**
 * The two cookies that are the session, named once (FORMS-11). The Server
 * Action fetch reads this; the edge proxy names no cookies here.
 */
export const ACCESS_COOKIE = 'splitcart_access';
export const REFRESH_COOKIE = 'splitcart_refresh';

/**
 * Django's session cookies, and nothing else. `csrftoken` is always forwarded
 * by the shared helper. Without the list the whole jar would go, the
 * `anonymousId` cart identifier included, and Django reads none of it here.
 */
export const SESSION_COOKIES: readonly string[] = [ACCESS_COOKIE, REFRESH_COOKIE];
