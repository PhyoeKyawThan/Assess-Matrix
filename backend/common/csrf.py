from django.http import HttpRequest, JsonResponse


def csrf_failure(request: HttpRequest, reason: str = "") -> JsonResponse:
    return JsonResponse(
        {
            "code": "permission_denied",
            "detail": "CSRF validation failed.",
            "fields": {},
            "request_id": getattr(request, "request_id", "unknown"),
        },
        status=403,
    )
