"""Deployment checks for settings only this site has. Registered by ``users.apps.UsersConfig.ready``."""

from django.conf import settings
from django.core.checks import Warning, register

CLOUDFLARE_MIDDLEWARE = "config.middleware.CloudflareClientMiddleware"
FORWARDED_MIDDLEWARE = "freetheplatform.security.proxy.ForwardedClientMiddleware"


@register(deploy=True)
def check_cloudflare_client(app_configs, **kwargs):
    """``TRUST_CF_CONNECTING_IP`` does nothing unless its middleware runs, and runs before the forwarded one.

    Missing, every visitor behind Cloudflare Tunnel shares the tunnel's address, so one client spends a per-IP
    allowance for everybody. After ``ForwardedClientMiddleware``, it would overwrite a Server Action's verified
    visitor address with the Worker's.
    """
    if not getattr(settings, "TRUST_CF_CONNECTING_IP", False):
        return []
    middleware = list(getattr(settings, "MIDDLEWARE", []))
    if CLOUDFLARE_MIDDLEWARE not in middleware:
        return [
            Warning(
                f"TRUST_CF_CONNECTING_IP is on but {CLOUDFLARE_MIDDLEWARE} is not in MIDDLEWARE.",
                hint="The setting does nothing until the middleware reads it.",
                id="splitcart.W001",
            )
        ]
    if FORWARDED_MIDDLEWARE in middleware and middleware.index(FORWARDED_MIDDLEWARE) < middleware.index(
        CLOUDFLARE_MIDDLEWARE
    ):
        return [
            Warning(
                f"{CLOUDFLARE_MIDDLEWARE} runs after {FORWARDED_MIDDLEWARE}.",
                hint="Put it first, so a verified X-FTP-Client-IP from a Server Action still wins.",
                id="splitcart.W002",
            )
        ]
    return []
