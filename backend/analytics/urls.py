from django.urls import path

from .views import (
    AcademicHistory,
    ClassAnalytics,
    OwnEnrollments,
    OwnProgress,
    PeriodAnalytics,
    TargetDetail,
    TargetList,
)

urlpatterns = [
    path("me/enrollments/", OwnEnrollments.as_view()),
    path("me/progress/", OwnProgress.as_view()),
    path("me/academic-history/", AcademicHistory.as_view()),
    path("me/performance-targets/", TargetList.as_view()),
    path("me/performance-targets/<uuid:id>/", TargetDetail.as_view()),
    path("analytics/module-offerings/<uuid:id>/", ClassAnalytics.as_view()),
    path("analytics/academic-periods/<uuid:id>/", PeriodAnalytics.as_view()),
]
