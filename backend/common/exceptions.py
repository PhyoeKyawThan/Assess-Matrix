from typing import Any

from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


def exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    response = drf_exception_handler(exc, context)
    if response is None:
        return None
    request = context["request"]
    data = response.data
    fields = data if isinstance(data, dict) and "detail" not in data else {}
    detail = (
        data.get("detail", "Request validation failed.") if isinstance(data, dict) else str(data)
    )
    codes = {
        400: "validation_error",
        401: "unauthenticated",
        403: "permission_denied",
        404: "not_found",
        409: "state_conflict",
        413: "upload_too_large",
        415: "unsupported_media_type",
        429: "rate_limited",
        503: "service_unavailable",
    }
    response.data = {
        "code": codes.get(response.status_code, "request_error"),
        "detail": str(detail),
        "fields": fields,
        "request_id": getattr(request, "request_id", "unknown"),
    }
    return response
