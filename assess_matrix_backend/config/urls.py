"""Versioned URL configuration for the approved clean-room API contract."""

from django.urls import include, path

urlpatterns = [path("api/v2/", include("core.urls")), path("api/v2/", include("accounts.urls")), path("api/v2/", include("academics.urls")), path("api/v2/", include("assessments.urls")), path("api/v2/", include("submissions.urls"))]

urlpatterns.append(path("api/v2/", include("marking.urls")))

urlpatterns.append(path("api/v2/", include("results.urls")))

urlpatterns.append(path("api/v2/", include("insights.urls")))

urlpatterns.append(path("api/v2/", include("notifications.urls")))

handler404 = "core.errors.page_not_found"
