"""Versioned URL configuration for the approved clean-room API contract."""

from django.urls import include, path

urlpatterns = [
    path("api/v2/", include(f"{app}.urls"))
    for app in ("core", "accounts", "academics", "assessments", "submissions",
                "marking", "results", "insights", "notifications")
]

handler404 = "core.errors.page_not_found"
