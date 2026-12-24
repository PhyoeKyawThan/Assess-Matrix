from uuid import uuid4


class RequestIdMiddleware:
    """Attach a server-generated request ID to each response and error body."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = uuid4().hex
        response = self.get_response(request)
        response["X-Request-ID"] = request.request_id
        return response
