from django.urls import path

from .views import (
    AssignmentDetail,
    AssignmentList,
    OfferingDetail,
    OfferingList,
    RosterDetail,
    RosterList,
)
from .yearly import AcademicYearModuleLecturers

urlpatterns = [
    path("academic-years/<uuid:pk>/module-lecturers/", AcademicYearModuleLecturers.as_view()),
    path("module-offerings/", OfferingList.as_view()),
    path("module-offerings/<uuid:pk>/", OfferingDetail.as_view()),
    path("teaching-assignments/", AssignmentList.as_view()),
    path("teaching-assignments/<uuid:pk>/", AssignmentDetail.as_view()),
    path("module-enrollments/", RosterList.as_view()),
    path("module-enrollments/<uuid:pk>/", RosterDetail.as_view()),
]
