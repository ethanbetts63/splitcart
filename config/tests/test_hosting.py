"""The OVH server's pieces: the deploy health check, the uptime check, Cloudflare's client address, and the
settings the container sets from its environment. On PythonAnywhere every one of them is inert or unchanged."""

import importlib
from unittest import mock

import pytest
from django.http import HttpResponse
from django.test import RequestFactory, override_settings
from django.urls import reverse
from freetheplatform.security import client_ip

from config.checks import check_cloudflare_client
from config.middleware import CloudflareClientMiddleware, UpCheckMiddleware

CLOUDFLARE = "config.middleware.CloudflareClientMiddleware"
FORWARDED = "freetheplatform.security.proxy.ForwardedClientMiddleware"
NO_DATABASE = mock.patch("config.middleware.connection.cursor", side_effect=RuntimeError("no database"))


def _up(request):
    return UpCheckMiddleware(lambda request: HttpResponse("from the view", status=404))(request)


# --- /up ---------------------------------------------------------------------


@pytest.mark.django_db
def test_up_answers_ok_whatever_the_host():
    """kamal-proxy calls the container by its address, over plain HTTP, with a Host ALLOWED_HOSTS never names."""
    response = _up(RequestFactory().get("/up", HTTP_HOST="172.18.0.5:8000"))
    assert response.status_code == 200
    assert response.content == b"ok\n"


@pytest.mark.django_db
def test_up_is_first_so_no_host_check_or_ssl_redirect_reaches_it(client):
    """Through the whole stack, as kamal-proxy calls it: neither a 400 for the host nor a 301 to https."""
    with override_settings(SECURE_SSL_REDIRECT=True):
        response = client.get("/up", HTTP_HOST="172.18.0.5:8000")
    assert response.status_code == 200


def test_up_answers_503_when_the_database_is_unreachable():
    with NO_DATABASE:
        response = _up(RequestFactory().get("/up"))
    assert response.status_code == 503


def test_up_through_cloudflare_is_left_to_the_urlconf():
    """The public never reaches it: Cloudflare always adds CF-Connecting-IP."""
    response = _up(RequestFactory().get("/up", HTTP_CF_CONNECTING_IP="203.0.113.9"))
    assert response.content == b"from the view"


def test_other_paths_and_methods_pass_through():
    assert _up(RequestFactory().get("/up/")).content == b"from the view"
    assert _up(RequestFactory().post("/up")).content == b"from the view"


# --- /api/health/ --------------------------------------------------------------


@pytest.mark.django_db
def test_health_is_ok_while_the_database_answers(api_client):
    response = api_client.get(reverse("health-check"), secure=True)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "splitcart-api"}


@pytest.mark.django_db
def test_health_is_503_when_the_database_is_down(api_client):
    with NO_DATABASE:
        response = api_client.get(reverse("health-check"), secure=True)
    assert response.status_code == 503
    assert response.json()["status"] == "error"


@pytest.mark.django_db
def test_health_is_never_throttled(api_client):
    """An uptime monitor that gets a 429 reports the API down."""
    statuses = {api_client.get(reverse("health-check"), secure=True).status_code for _ in range(30)}
    assert statuses == {200}


# --- CF-Connecting-IP -----------------------------------------------------------


def _address_after(**headers):
    seen = {}

    def view(request):
        seen["ip"] = client_ip(request)
        seen["meta"] = request.META
        return HttpResponse()

    request = RequestFactory().get("/api/products/", REMOTE_ADDR="172.18.0.3", **headers)
    CloudflareClientMiddleware(view)(request)
    return seen["ip"], seen["meta"]


@override_settings(TRUST_CF_CONNECTING_IP=True)
def test_trusted_header_becomes_the_address_everyone_reads():
    ip, meta = _address_after(
        HTTP_CF_CONNECTING_IP="203.0.113.9",
        HTTP_X_FORWARDED_FOR="1.2.3.4, 203.0.113.9, 172.18.0.4",
    )
    assert ip == "203.0.113.9"
    assert meta["REMOTE_ADDR"] == meta["HTTP_X_FORWARDED_FOR"] == meta["HTTP_X_REAL_IP"] == "203.0.113.9"
    assert meta["SPLITCART_CF_REMOTE_ADDR"] == "172.18.0.3"


@override_settings(TRUST_CF_CONNECTING_IP=True)
def test_padding_x_forwarded_for_cannot_mint_a_new_bucket():
    first, _ = _address_after(HTTP_CF_CONNECTING_IP="203.0.113.9", HTTP_X_FORWARDED_FOR="9.9.9.9")
    second, _ = _address_after(HTTP_CF_CONNECTING_IP="203.0.113.9", HTTP_X_FORWARDED_FOR="8.8.8.8, 7.7.7.7")
    assert first == second == "203.0.113.9"


@override_settings(TRUST_CF_CONNECTING_IP=True)
def test_an_unparseable_header_is_ignored():
    ip, _ = _address_after(HTTP_CF_CONNECTING_IP="not-an-address")
    assert ip == "172.18.0.3"


@override_settings(TRUST_CF_CONNECTING_IP=False)
def test_untrusted_the_header_changes_nothing():
    """PythonAnywhere: anybody can send CF-Connecting-IP there."""
    ip, meta = _address_after(HTTP_CF_CONNECTING_IP="203.0.113.9")
    assert ip == "172.18.0.3"
    assert "SPLITCART_CF_REMOTE_ADDR" not in meta


# --- the deploy check ----------------------------------------------------------


@override_settings(TRUST_CF_CONNECTING_IP=True)
def test_settings_as_shipped_pass_the_check():
    assert check_cloudflare_client(None) == []


@override_settings(TRUST_CF_CONNECTING_IP=True, MIDDLEWARE=[FORWARDED])
def test_trust_without_the_middleware_warns():
    assert [w.id for w in check_cloudflare_client(None)] == ["splitcart.W001"]


@override_settings(TRUST_CF_CONNECTING_IP=True, MIDDLEWARE=[FORWARDED, CLOUDFLARE])
def test_the_middleware_after_the_forwarded_one_warns():
    assert [w.id for w in check_cloudflare_client(None)] == ["splitcart.W002"]


@override_settings(TRUST_CF_CONNECTING_IP=False, MIDDLEWARE=[])
def test_off_means_no_check():
    assert check_cloudflare_client(None) == []


# --- settings from the environment ---------------------------------------------


def _settings(monkeypatch, **env):
    for name in ("ALLOWED_HOSTS", "CSRF_TRUSTED_ORIGINS", "EMAIL_BACKEND", "TRUST_CF_CONNECTING_IP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DEBUG", "False")
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    import config.settings as module

    return importlib.reload(module)


@pytest.fixture
def restore_settings_module():
    yield
    import config.settings as module

    importlib.reload(module)


def test_pythonanywhere_defaults_are_unchanged(monkeypatch, restore_settings_module):
    module = _settings(monkeypatch)
    assert module.ALLOWED_HOSTS == [
        "localhost",
        "127.0.0.1",
        "ethanbetts.pythonanywhere.com",
        "splitcart.com.au",
        "www.splitcart.com.au",
        "api.splitcart.com.au",
    ]
    assert module.CSRF_TRUSTED_ORIGINS == [
        "https://www.splitcart.com.au",
        "https://splitcart.com.au",
        "https://api.splitcart.com.au",
    ]
    assert module.EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend"
    assert module.TRUST_CF_CONNECTING_IP is False


def test_the_container_sets_them_from_its_environment(monkeypatch, restore_settings_module):
    module = _settings(
        monkeypatch,
        ALLOWED_HOSTS="api-next.splitcart.com.au",
        CSRF_TRUSTED_ORIGINS="https://www.splitcart.com.au, https://api-next.splitcart.com.au",
        EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
        TRUST_CF_CONNECTING_IP="true",
    )
    assert module.ALLOWED_HOSTS == ["api-next.splitcart.com.au"]
    assert module.CSRF_TRUSTED_ORIGINS == ["https://www.splitcart.com.au", "https://api-next.splitcart.com.au"]
    assert module.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend"
    assert module.TRUST_CF_CONNECTING_IP is True
