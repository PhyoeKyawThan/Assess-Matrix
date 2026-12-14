from django.urls import path

from .views import (
    Download,
    ExtensionDetail,
    ExtensionList,
    ItemAttachments,
    ItemSubmissions,
    StudentItems,
    SubmissionDetail,
    SubmissionVersions,
)

urlpatterns = [
    path("me/assessments/", StudentItems.as_view()),
    path("assessment-extensions/", ExtensionList.as_view()),
    path("assessment-extensions/<uuid:id>/", ExtensionDetail.as_view()),
    path("assessment-items/<uuid:id>/attachments/", ItemAttachments.as_view()),
    path("assessment-items/<uuid:id>/submissions/", ItemSubmissions.as_view()),
    path("submissions/<uuid:id>/", SubmissionDetail.as_view()),
    path("submissions/<uuid:id>/versions/", SubmissionVersions.as_view()),
    path("files/<uuid:id>/download/", Download.as_view()),
]
