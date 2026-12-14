from django.urls import include, path

from common.health import health

urlpatterns = [
    path("healthz", health),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/", include("academics.urls")),
    path("api/v1/", include("curriculum.urls")),
    path("api/v1/", include("enrollments.urls")),
    path("api/v1/", include("teaching.urls")),
    path("api/v1/", include("assessments.urls")),
    path("api/v1/", include("submissions.urls")),
    path("api/v1/", include("marking.urls")),
    path("api/v1/", include("results.urls")),
    path("api/v1/", include("analytics.urls")),
    path("api/v1/", include("notifications.urls")),
]
