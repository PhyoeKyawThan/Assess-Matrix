from django.urls import path

from accounts.models import User

from .views import OfferingResultSheet, ResultSheetAction, ResultSheetQueue

urlpatterns = [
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
