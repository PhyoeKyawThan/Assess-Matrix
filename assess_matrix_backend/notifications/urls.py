from django.urls import path

from notifications import api

urlpatterns = [
    path("me/notifications", api.inbox),
    path("notifications/<notification_id>/read", api.read),
    path("me/notifications/read-all", api.read),
    path("me/devices", api.register),
    path("me/devices/<device_id>", api.revoke),
]
