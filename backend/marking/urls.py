from django.urls import path

from .views import BulkMarks, MarkAction, Markbook, MarkDetail, MarkFeedback

urlpatterns = [
    path("assessment-items/<uuid:id>/markbook/", Markbook.as_view()),
    path("assessment-items/<uuid:id>/marks/bulk/", BulkMarks.as_view()),
    path("assessment-items/<uuid:id>/complete/", MarkAction.as_view()),
    path("assessment-items/<uuid:id>/release-marks/", MarkAction.as_view(action="release")),
    path("assessment-marks/<uuid:id>/", MarkDetail.as_view()),
    path("assessment-marks/<uuid:id>/feedback/", MarkFeedback.as_view()),
]
