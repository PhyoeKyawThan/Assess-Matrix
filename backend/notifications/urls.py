from django.urls import path

from .views import (
    Dashboard,
    InboxList,
    NotificationPreferences,
    ReadAll,
    ReadOne,
    RegisterDevice,
    RemoveDevice,
)

urlpatterns = [
    path("dashboard/", Dashboard.as_view()),
    path("notifications/", InboxList.as_view()),
    path("notifications/read-all/", ReadAll.as_view()),
    path("notifications/<uuid:id>/read/", ReadOne.as_view()),
    path("me/notification-preferences/", NotificationPreferences.as_view()),
    path("me/devices/", RegisterDevice.as_view()),
    path("me/devices/<uuid:id>/", RemoveDevice.as_view()),
]
