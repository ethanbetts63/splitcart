import ipaddress
import logging
import uuid

from django.conf import settings
from django.db import connection
from django.http import HttpResponse

logger = logging.getLogger(__name__)

class AnonymousUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # The frontend sends the ID in a header for its API calls.
        # For subsequent page loads or server-rendered pages, we rely on the cookie.
        anonymous_id = request.headers.get('X-Anonymous-ID') or request.COOKIES.get('anonymousId')

        new_id_generated = False
        if not anonymous_id:
            anonymous_id = str(uuid.uuid4())
            new_id_generated = True

        # Attach the determined ID to the request for use in views.
        request.anonymous_id = anonymous_id

        response = self.get_response(request)

        # If a new ID was created during this request, set it in the user's browser.
        if new_id_generated:
            max_age = 365 * 24 * 60 * 60  # One year
            response.set_cookie(
                'anonymousId',
                anonymous_id,
                max_age=max_age,
                # httponly=False allows JS to read it, but our new flow won't need this.
                # It's safer to keep it True if JS doesn't need to read it.
                # For now, let's assume the frontend might still benefit from reading it.
                httponly=False,
                samesite='Lax'
            )

        return response

class NoCacheApiMiddleware:
    """Gives an `/api/` response `no-store` unless it already decided otherwise.

    Section 7 of ../../freetheplatform/_docs/security-standard.md puts this in
    middleware rather than per view for one reason: per-view, the view somebody
    forgets is the one that leaks, and nothing about a missing header looks
    wrong.

    Unlike the same middleware in allbikes and bloomprint, this one defers to a
    response that already carries a `Cache-Control`. splitcart's API is mostly a
    public price catalogue, and six views carry `@cache_page` for two to
    twenty-four hours precisely because their answer does not depend on who is
    asking -- see config/tests/test_caching.py. An unconditional overwrite would
    delete that deliberate cache. The per-caller views -- auth, the cart
    viewset, the internal file exports -- carry `never_cache`, which emits
    `no-store` itself, so they are unaffected either way.

    What is left is the case the standard is actually about: a view that decided
    nothing. That one now says `no-store` instead of being cached by whatever
    sits in front of it while nobody is told.

    `private` as well as `no-store`, so a shared cache in front of the API
    cannot hold a response either.

    Scoped to `/api/` rather than every path, because the non-API surface here
    has nothing to protect and something to lose. The only production route
    outside `/api/` is the `/pillar-pages/` permanent redirect, which carries no
    caller's data and is deliberately cacheable forever; `/admin/` and
    `/static/` exist only under DEBUG, and the admin already wraps every view in
    `never_cache` of its own. A site-wide rule would buy nothing and make a 301
    uncacheable.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith("/api/") and not response.has_header("Cache-Control"):
            response["Cache-Control"] = "no-store, private"
        return response


#: ``request.META`` key Cloudflare sets on every request it proxies.
CF_CONNECTING_IP = "HTTP_CF_CONNECTING_IP"
#: Where the replaced values are kept, for a log line that wants the hop too.
CF_REMOTE_ADDR = "SPLITCART_CF_REMOTE_ADDR"
CF_FORWARDED_FOR = "SPLITCART_CF_FORWARDED_FOR"


def database_is_up():
    """``SELECT 1`` on the default database: True if it answers, False on any error at all."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as exc:  # Anything at all means "not ready".
        # A warning, not a traceback: kamal-proxy asks every two seconds while a container starts.
        logger.warning("database unreachable: %s", exc.__class__.__name__)
        return False
    return True


class UpCheckMiddleware:
    """``GET /up``: the deploy tool's health check on the OVH server. First in ``MIDDLEWARE``.

    kamal-proxy calls each new container on its own address, over plain HTTP, before switching traffic to it. The
    ``Host`` it sends is not one ``ALLOWED_HOSTS`` names, and the request is not HTTPS, so Django's host check would
    answer 400 and ``SECURE_SSL_REDIRECT`` a 301, failing every deploy. Answering here, before
    ``SecurityMiddleware`` and before anything calls ``request.get_host()``, avoids both. The answer runs
    ``SELECT 1``: a container with wrong database settings answers 503 and never goes live, and the old one keeps
    serving.

    Not for the public. A request through Cloudflare always carries ``CF-Connecting-IP``, which a visitor cannot
    remove, so such a request falls through to the URLconf and gets its 404. ``/api/health/`` is the uptime
    monitor's address. See ``_docs/deployment.md``.
    """

    PATH = "/up"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info == self.PATH and request.method in ("GET", "HEAD") and CF_CONNECTING_IP not in request.META:
            if database_is_up():
                return HttpResponse("ok\n", content_type="text/plain")
            return HttpResponse("database unreachable\n", status=503, content_type="text/plain")
        return self.get_response(request)


def apply_cloudflare_client(request):
    """Make Cloudflare's ``CF-Connecting-IP`` the request's address. Returns it, or ``None``.

    Cloudflare sets the header to the address that connected to it, overwriting anything the visitor sent. On the
    OVH server only Cloudflare can reach Django at all (the tunnel opens no port), so the header is the visitor's
    address; ``X-Forwarded-For`` there is the visitor's own header with two hops appended, of a length the visitor
    chooses. Rewriting ``REMOTE_ADDR``, ``X-Forwarded-For`` and ``X-Real-IP`` to the one address makes DRF's
    throttle key and freetheplatform's ``client_ip`` agree on it at ``NUM_PROXIES = 1``, the way
    ``ForwardedClientMiddleware`` does for a verified forwarded address.
    """
    meta = request.META
    claimed = meta.get(CF_CONNECTING_IP)
    if not claimed:
        return None
    try:
        address = str(ipaddress.ip_address(claimed.strip()))
    except ValueError:
        logger.warning("Ignored CF-Connecting-IP %r: not an IP address.", claimed[:64])
        return None
    meta[CF_REMOTE_ADDR] = meta.get("REMOTE_ADDR", "")
    meta[CF_FORWARDED_FOR] = meta.get("HTTP_X_FORWARDED_FOR", "")
    meta["REMOTE_ADDR"] = address
    meta["HTTP_X_FORWARDED_FOR"] = address
    meta["HTTP_X_REAL_IP"] = address
    return address


class CloudflareClientMiddleware:
    """Trust ``CF-Connecting-IP`` when ``TRUST_CF_CONNECTING_IP`` is on; do nothing otherwise.

    On only behind Cloudflare Tunnel (the OVH server sets ``TRUST_CF_CONNECTING_IP=true``). On PythonAnywhere,
    where ``api.`` is DNS-only and anybody can send the header, it stays off. Placed before
    ``ForwardedClientMiddleware``, so a Server Action's verified ``X-FTP-Client-IP`` still wins: the Worker's own
    calls reach Cloudflare from the Worker, and their ``CF-Connecting-IP`` is not the visitor's.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, "TRUST_CF_CONNECTING_IP", False):
            apply_cloudflare_client(request)
        return self.get_response(request)
