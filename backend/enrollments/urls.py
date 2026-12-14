from django.urls import path

from .views import (
    ApplyDecision,
    BulkEnrollment,
    DecisionDetail,
    DecisionList,
    EnrollmentDetail,
    EnrollmentList,
    StudentOptions,
)

urlpatterns = [
    path("semester-enrollments/", EnrollmentList.as_view()),
    path("semester-enrollments/bulk/", BulkEnrollment.as_view()),
    path("semester-enrollments/student-options/", StudentOptions.as_view()),
    path("semester-enrollments/<uuid:pk>/", EnrollmentDetail.as_view()),
    path("progression-decisions/", DecisionList.as_view()),
    path("progression-decisions/<uuid:pk>/", DecisionDetail.as_view()),
    path("progression-decisions/<uuid:pk>/apply/", ApplyDecision.as_view()),
]
