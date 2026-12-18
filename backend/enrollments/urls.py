from django.urls import path

from .term_preparation import TermPreparation
from .views import (
    ApplyDecision,
    BulkEnrollment,
    DecisionDetail,
    DecisionList,
    EnrollmentDetail,
    EnrollmentList,
    ExcelEnrollmentImport,
    HistoryStudentOptions,
    StudentHistory,
    StudentOptions,
)

urlpatterns = [
    path("term-preparation/", TermPreparation.as_view()),
    path("semester-enrollments/", EnrollmentList.as_view()),
    path("semester-enrollments/bulk/", BulkEnrollment.as_view()),
    path("semester-enrollments/import/", ExcelEnrollmentImport.as_view()),
    path("semester-enrollments/student-options/", StudentOptions.as_view()),
    path("semester-enrollments/<uuid:pk>/", EnrollmentDetail.as_view()),
    path("students/history-options/", HistoryStudentOptions.as_view()),
    path("students/<uuid:pk>/academic-history/", StudentHistory.as_view()),
    path("progression-decisions/", DecisionList.as_view()),
    path("progression-decisions/<uuid:pk>/", DecisionDetail.as_view()),
    path("progression-decisions/<uuid:pk>/apply/", ApplyDecision.as_view()),
]
