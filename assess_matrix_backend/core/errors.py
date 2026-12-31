from collections.abc import Mapping

from django.http import JsonResponse
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"
    default_detail = "The requested change conflicts with the current resource state."

    def __init__(self, code=None, detail=None):
        self.default_code = code or "conflict"
        super().__init__(detail or self.default_detail, code=self.default_code)


class ServiceUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "service_unavailable"
    default_detail = "A required service is unavailable."

    def __init__(self, code=None, detail=None):
        self.default_code = code or "service_unavailable"
        super().__init__(detail or self.default_detail, code=self.default_code)


def _field_errors(detail, codes, prefix=""):
    fields = []
    if isinstance(detail, Mapping):
        for name, value in detail.items():
            code_value = codes.get(name, "invalid") if isinstance(codes, Mapping) else "invalid"
            fields.extend(_field_errors(value, code_value, f"{prefix}.{name}" if prefix else str(name)))
    elif isinstance(detail, (list, tuple)):
        for index, value in enumerate(detail):
            code_value = codes[index] if isinstance(codes, (list, tuple)) and index < len(codes) else "invalid"
            fields.extend(_field_errors(value, code_value, f"{prefix}.{index}" if prefix else str(index)))
    else:
        fields.append({"field": prefix, "message": str(detail), "code": str(codes or "invalid")})
    return fields


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        response = Response(status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        detail = "An unexpected server error occurred."
        code = "internal_error"
        fields: list[dict] = []
    else:
        detail_value = getattr(exc, "detail", "Request failed.")
        detail = str(detail_value) if not isinstance(detail_value, (Mapping, list, tuple)) else "The request could not be processed."
        code = str(getattr(exc, "default_code", "request_error"))
        fields = _field_errors(detail_value, exc.get_codes()) if isinstance(exc, ValidationError) else []
        if response.status_code == status.HTTP_401_UNAUTHORIZED:
            code = "authentication_required"
        elif response.status_code == status.HTTP_403_FORBIDDEN:
            code = str(getattr(exc, "default_code", "permission_denied"))
        elif response.status_code == status.HTTP_404_NOT_FOUND:
            code = "not_found"
        elif response.status_code == status.HTTP_409_CONFLICT:
            code = str(getattr(exc, "default_code", "conflict"))
        elif response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            code = "throttled"
        elif response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE:
            code = str(getattr(exc, "default_code", "service_unavailable"))
        elif isinstance(exc, ValidationError):
            code = "validation_error"
    request = context.get("request")
    response.data = {
        "error": {
            "code": code,
            "detail": detail,
            "fields": fields,
            "request_id": getattr(request, "request_id", ""),
        }
    }
    return response


def page_not_found(request, exception):
    return JsonResponse(
        {
            "error": {
                "code": "not_found",
                "detail": "The requested resource was not found.",
                "fields": [],
                "request_id": getattr(request, "request_id", ""),
            }
        },
        status=status.HTTP_404_NOT_FOUND,
    )
