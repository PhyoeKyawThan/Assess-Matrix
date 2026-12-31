from django.urls import path

from insights import api

urlpatterns = [
    path("me/progress", api.progress),
    path("me/history", api.history),
    path("me/targets", api.targets),
    path("me/targets/<target_id>", api.update_target),
    path("module-offerings/<offering_id>/analytics", api.analytics),
]
