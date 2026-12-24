from django.db import DatabaseError, connection
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from core.errors import ServiceUnavailable


@api_view(["GET"])
@permission_classes([AllowAny])
def live(request):
    return Response({"data": {"id": "health-live", "state": "ok", "created_at": timezone.now().isoformat()}})


@api_view(["GET"])
@permission_classes([AllowAny])
def ready(request):
    try:
        check_database()
    except DatabaseError as exc:
        raise ServiceUnavailable() from exc
    return Response({"data": {"status": "ready", "dependencies": {"database": "ready"}}})


def check_database():
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()
