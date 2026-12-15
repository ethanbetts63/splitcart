"""``GET /api/health/``: the uptime monitor's address. 200 while the database answers, 503 when it doesn't."""

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from config.middleware import database_is_up


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    if not database_is_up():
        return Response({"status": "error", "service": "splitcart-api", "database": "unreachable"}, status=503)
    return Response({"status": "ok", "service": "splitcart-api"})


# Deliberately unlimited (ftp_security.E006 accepts this marker). An uptime monitor calls it on a schedule,
# forever; throttling it would report the API as down at exactly the moment it was fine. It runs one SELECT 1.
health_check.cls.ftp_throttle_exempt = True
