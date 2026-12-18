from django.urls import path

from accounts.models import User

from .publication_views import (
    AnnouncementDetail,
    AnnouncementExport,
    AnnouncementList,
    AnnouncementPublish,
    OwnOfficialResults,
)
from .views import OfferingResultSheet, ResultSheetAction, ResultSheetQueue

urlpatterns = [
    path("announcements/", AnnouncementList.as_view()),
    path("announcements/<uuid:id>/", AnnouncementDetail.as_view()),
    path("announcements/<uuid:id>/publish/", AnnouncementPublish.as_view()),
    path("announcements/<uuid:id>/export/", AnnouncementExport.as_view()),
    path("me/results/", OwnOfficialResults.as_view()),
    path("module-offerings/<uuid:id>/result-sheet/", OfferingResultSheet.as_view()),
    path("result-sheets/", ResultSheetQueue.as_view()),
    path(
        "result-sheets/<uuid:id>/submit/",
        ResultSheetAction.as_view(
            action="submit",
            write_roles=(User.Role.LECTURER,),
        ),
    ),
    path("result-sheets/<uuid:id>/return/", ResultSheetAction.as_view(action="return")),
    path("result-sheets/<uuid:id>/verify/", ResultSheetAction.as_view()),
    path("result-sheets/<uuid:id>/lock/", ResultSheetAction.as_view(action="lock")),
]
